"""Implementación para Linux: impresión por CUPS y servicio de systemd."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .cups import acquire_single_instance_lock, list_usb_printers, print_usb_raw  # noqa: F401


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


def open_file(path: Path) -> None:
    subprocess.Popen(["xdg-open", str(path)])


def has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
