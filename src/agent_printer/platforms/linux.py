"""Implementación para Linux: impresión por CUPS (comandos `lp` y `lpstat`)."""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

_CUPS_TIMEOUT_SEC = 30
_instance_lock_file = None


def _run_cups(args: list[str], payload: bytes | None = None) -> subprocess.CompletedProcess:
    # LC_ALL=C: los mensajes de CUPS salen en inglés y se pueden reconocer.
    env = {**os.environ, "LC_ALL": "C"}
    try:
        return subprocess.run(args, input=payload, capture_output=True, timeout=_CUPS_TIMEOUT_SEC, env=env, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError(f"No se encontró el comando '{args[0]}'. Instalá el paquete cups-client.") from exc


def _stderr_text(result: subprocess.CompletedProcess) -> str:
    return result.stderr.decode("utf-8", errors="replace").strip()


def list_usb_printers() -> list[str]:
    """Colas de impresión configuradas en CUPS."""
    result = _run_cups(["lpstat", "-e"])
    if result.returncode != 0:
        error = _stderr_text(result)
        if "no destinations" in error.lower():
            return []
        raise RuntimeError(f"lpstat falló: {error or result.returncode}")

    names = [line.strip() for line in result.stdout.decode("utf-8", errors="replace").splitlines()]
    return sorted({name for name in names if name}, key=str.lower)


def print_usb_raw(printer_name: str, payload: bytes) -> int:
    """Envía los bytes ESC/POS sin filtrar a una cola de CUPS.

    El éxito significa que CUPS aceptó el trabajo, no que el papel ya salió
    (igual que con la cola de impresión de Windows).
    """
    if not printer_name:
        raise ValueError("nombre de impresora vacío")

    result = _run_cups(["lp", "-d", printer_name, "-o", "raw", "-t", "AgentPrinterJob"], payload=payload)
    if result.returncode != 0:
        raise RuntimeError(f"lp falló para '{printer_name}': {_stderr_text(result) or result.returncode}")
    return len(payload)


def is_autostart_enabled() -> bool:
    return False


def enable_autostart(config_path: Path) -> None:
    raise RuntimeError(
        "En Linux el inicio automático lo maneja el servicio del sistema (packaging/linux/install.sh)."
    )


def disable_autostart() -> None:
    return None


def sync_autostart_command(config_path: Path) -> None:
    return None


def acquire_single_instance_lock() -> bool:
    global _instance_lock_file
    try:
        import fcntl

        runtime_dir = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
        handle = open(Path(runtime_dir) / f"agent_printer_ui_{os.getuid()}.lock", "w")
    except Exception:
        logger.exception("No se pudo verificar instancia única; se continúa igualmente")
        return True

    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return False

    # El archivo queda abierto: el bloqueo vive mientras viva el proceso.
    _instance_lock_file = handle
    return True


def open_file(path: Path) -> None:
    subprocess.Popen(["xdg-open", str(path)])


def has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
