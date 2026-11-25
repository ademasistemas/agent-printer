from __future__ import annotations

import logging
import socket

from .platforms import list_usb_printers, print_usb_raw

logger = logging.getLogger(__name__)


def print_lan_raw(ip: str, port: int, payload: bytes, timeout_ms: int = 5000) -> int:
    if not ip:
        raise ValueError("ip vacía")

    timeout_sec = max(timeout_ms, 1000) / 1000
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout_sec)
    try:
        sock.connect((ip, int(port)))
        sock.sendall(payload)
        return len(payload)
    finally:
        try:
            sock.close()
        except Exception:
            pass
