from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import requests

from .config import AgentConfig, normalize_cloud_base_url
from .models import JobResult, NextJobResponse, PrintJob

logger = logging.getLogger(__name__)


class CloudApiClient:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.base_url = normalize_cloud_base_url(config.cloud_base_url)
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
            }
        )

    def _post(self, path: str, payload: dict) -> requests.Response:
        url = f"{self.base_url}{path}"
        return self.session.post(
            url,
            json=payload,
            timeout=self.config.request_timeout_sec,
            verify=self.config.verify_ssl,
        )

    def heartbeat(self, printers: Optional[dict] = None) -> None:
        payload = {
            "store_id": self.config.store_id,
            "pos_id": self.config.pos_id,
            "agent_name": self.config.agent_name,
            "health": {"worker_ok": True},
        }
        if isinstance(printers, dict):
            payload["printers"] = printers
        response = self._post("/agents/heartbeat", payload)
        response.raise_for_status()

    def next_job(self) -> Optional[PrintJob]:
        payload = {
            "store_id": self.config.store_id,
            "pos_id": self.config.pos_id,
            "agent_name": self.config.agent_name,
        }
        response = self._post("/jobs/next", payload)
        response.raise_for_status()
        parsed = NextJobResponse.model_validate(response.json())
        return parsed.job

    def ack_start(self, job_id: str) -> None:
        payload = {
            "agent_name": self.config.agent_name,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        response = self._post(f"/jobs/{job_id}/start", payload)
        response.raise_for_status()

    def report_result(self, job_id: str, result: JobResult) -> None:
        payload = {
            "agent_name": self.config.agent_name,
            "status": result.status,
            "error_code": result.error_code,
            "error_message": result.error_message,
            "retryable": result.retryable,
            "meta": {"bytes_sent": result.bytes_sent},
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }
        response = self._post(f"/jobs/{job_id}/result", payload)
        response.raise_for_status()
