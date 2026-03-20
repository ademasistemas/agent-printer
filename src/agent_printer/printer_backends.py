from __future__ import annotations

import logging
import socket

logger = logging.getLogger(__name__)


def list_windows_printers() -> list[str]:
    import win32print

    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    printers = win32print.EnumPrinters(flags)
    names: list[str] = []
    for item in printers:
        if len(item) >= 3 and item[2]:
            names.append(str(item[2]))
    return sorted(set(names), key=str.lower)


def print_usb_raw(windows_printer_name: str, payload: bytes) -> int:
    import win32print

    if not windows_printer_name:
        raise ValueError("windows_printer_name vacío")

    handle = win32print.OpenPrinter(windows_printer_name)
    try:
        job = win32print.StartDocPrinter(handle, 1, ("AgentPrinterJob", None, "RAW"))
        try:
            win32print.StartPagePrinter(handle)
            written = win32print.WritePrinter(handle, payload)
            win32print.EndPagePrinter(handle)
            return written
        finally:
            win32print.EndDocPrinter(handle)
    finally:
        win32print.ClosePrinter(handle)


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
