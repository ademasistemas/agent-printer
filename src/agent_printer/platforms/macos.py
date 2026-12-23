"""Implementación para macOS: impresión por CUPS y LaunchAgent."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .cups import acquire_single_instance_lock, list_usb_printers, print_usb_raw  # noqa: F401


def is_autostart_enabled() -> bool:
    return False


def enable_autostart(config_path: Path) -> None:
    raise RuntimeError("En macOS el inicio automático lo instala packaging/macos/install.sh.")


def disable_autostart() -> None:
    return None


def sync_autostart_command(config_path: Path) -> None:
    return None


def open_file(path: Path) -> None:
    subprocess.Popen(["open", str(path)])


def has_display() -> bool:
    # El agente corre en segundo plano: si la configuración falta, no hay que abrir una ventana.
    return False
