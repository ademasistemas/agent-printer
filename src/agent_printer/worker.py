from __future__ import annotations

import base64
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from .api_client import CloudApiClient
from .config import AgentConfig
from .models import JobResult, PrintJob
from .printer_backends import list_windows_printers, print_lan_raw, print_usb_raw

logger = logging.getLogger(__name__)

_MAX_ERROR_BACKOFF_SEC = 30.0


class AgentWorker:
    def __init__(
        self,
        config: AgentConfig,
        status_callback: Optional[Callable[[str, dict[str, Any]], None]] = None,
    ) -> None:
        self.config = config
        self.client = CloudApiClient(config)
        self._next_heartbeat_at = datetime.min
        self._next_inventory_refresh_at = datetime.min
        self._inventory_lock = threading.Lock()
        self._cached_inventory: dict[str, list] = {
            "usb_printers": [],
            "lan_printers": [],
        }
        self._inventory_refresh_interval_sec = max(10, int(config.heartbeat_interval_sec))
        self._status_callback = status_callback

    def _emit(self, event: str, **data: Any) -> None:
        if not self._status_callback:
            return
        try:
            self._status_callback(event, data)
        except Exception:
            logger.exception("Error notificando estado event=%s", event)

    def _normalize_usb_printers(self, printer_names: list[str]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for name in printer_names:
            if not isinstance(name, str):
                continue
            cleaned = name.strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(cleaned)
        return unique

    def _refresh_inventory_if_needed(self, force: bool = False, external_usb_printers: Optional[list[str]] = None) -> None:
        now = datetime.now()
        if not force and now < self._next_inventory_refresh_at:
            return

        try:
            if external_usb_printers is not None:
                usb_printers = self._normalize_usb_printers(external_usb_printers)
                source = "ui"
            else:
                usb_printers = self._normalize_usb_printers(list_windows_printers())
                source = "worker"

            with self._inventory_lock:
                self._cached_inventory = {
                    "usb_printers": usb_printers,
                    "lan_printers": [],
                }

            self._next_inventory_refresh_at = now + timedelta(seconds=self._inventory_refresh_interval_sec)
            self._emit(
                "inventory_updated",
                source=source,
                usb_printers=usb_printers,
                usb_count=len(usb_printers),
                at=now.isoformat(),
            )
        except Exception as exc:
            logger.exception("Error actualizando inventario de impresoras")
            self._emit("inventory_error", error=str(exc), at=now.isoformat())

    def request_inventory_refresh(self, usb_printers: Optional[list[str]] = None) -> None:
        self._refresh_inventory_if_needed(force=True, external_usb_printers=usb_printers)
        self._next_heartbeat_at = datetime.min

    def _maybe_heartbeat(self) -> bool:
        now = datetime.now()
        if now >= self._next_heartbeat_at:
            self._refresh_inventory_if_needed(force=False)
            with self._inventory_lock:
                inventory = {
                    "usb_printers": list(self._cached_inventory.get("usb_printers") or []),
                    "lan_printers": list(self._cached_inventory.get("lan_printers") or []),
                }

            self.client.heartbeat(printers=inventory)
            self._next_heartbeat_at = now + timedelta(seconds=self.config.heartbeat_interval_sec)
            self._emit(
                "heartbeat_ok",
                at=now.isoformat(),
                usb_count=len(inventory.get("usb_printers") or []),
                lan_count=len(inventory.get("lan_printers") or []),
            )
            return True
        return False

    def _decode_payload(self, payload_base64: str) -> bytes:
        raw = base64.b64decode(payload_base64)
        if len(raw) > self.config.max_payload_bytes:
            raise ValueError(f"Payload supera máximo permitido ({self.config.max_payload_bytes} bytes)")
        return raw

    def _print_job(self, job: PrintJob) -> JobResult:
        payload = self._decode_payload(job.payload)
        target = job.printer_target

        if target.mode == "USB":
            bytes_sent = print_usb_raw(target.windows_printer_name or "", payload)
            return JobResult(status="SUCCESS", bytes_sent=bytes_sent)

        if target.mode == "LAN":
            bytes_sent = print_lan_raw(
                ip=target.ip or "",
                port=target.port or 9100,
                payload=payload,
                timeout_ms=target.connect_timeout_ms or 5000,
            )
            return JobResult(status="SUCCESS", bytes_sent=bytes_sent)

        return JobResult(
            status="FAILED",
            error_code="UNSUPPORTED_TARGET",
            error_message=f"Modo no soportado: {target.mode}",
            retryable=False,
        )

    def run_forever(self, stop_event: Optional[threading.Event] = None) -> None:
        poll_seconds = max(0.2, self.config.poll_interval_ms / 1000)
        logger.info("AgentWorker iniciado para store=%s pos=%s", self.config.store_id, self.config.pos_id)
        self._emit("worker_started", at=datetime.now().isoformat())

        if stop_event is None:
            stop_event = threading.Event()

        consecutive_errors = 0

        while not stop_event.is_set():
            try:
                heartbeat_sent = self._maybe_heartbeat()
                if heartbeat_sent:
                    self._emit("cloud_ok", endpoint="/agents/heartbeat")

                job = self.client.next_job()
                self._emit("cloud_ok", endpoint="/jobs/next")
                consecutive_errors = 0

                if not job:
                    self._emit("poll_no_job", at=datetime.now().isoformat())
                    time.sleep(poll_seconds)
                    continue

                logger.info("Job recibido id=%s type=%s", job.id, job.type)
                self._emit("job_received", job_id=job.id, job_type=job.type)
                self.client.ack_start(job.id)
                self._emit("cloud_ok", endpoint=f"/jobs/{job.id}/start")

                try:
                    result = self._print_job(job)
                except Exception as exc:
                    logger.exception("Error imprimiendo job id=%s", job.id)
                    result = JobResult(
                        status="FAILED",
                        error_code="PRINT_EXCEPTION",
                        error_message=str(exc),
                        retryable=True,
                    )
                    self._emit("job_failed", job_id=job.id, error=str(exc))

                self.client.report_result(job.id, result)
                self._emit("cloud_ok", endpoint=f"/jobs/{job.id}/result")
                logger.info("Resultado job id=%s status=%s", job.id, result.status)
                if result.status == "SUCCESS":
                    self._emit("job_success", job_id=job.id, bytes_sent=result.bytes_sent)
                else:
                    self._emit(
                        "job_failed",
                        job_id=job.id,
                        error=result.error_message or result.error_code,
                    )

            except Exception as exc:
                consecutive_errors += 1
                # El traceback completo solo la primera vez de la racha: con el cloud caído
                # este bloque se repetía cada 2 s y hacía crecer el log sin control.
                if consecutive_errors == 1:
                    logger.exception("Error en loop principal del agente")
                else:
                    logger.error("Error en loop principal del agente (fallo consecutivo %s): %s", consecutive_errors, exc)

                self._emit("cloud_error", error=str(exc), at=datetime.now().isoformat())
                backoff = min(poll_seconds * consecutive_errors, _MAX_ERROR_BACKOFF_SEC)
                stop_event.wait(backoff)

        self._emit("worker_stopped", at=datetime.now().isoformat())
