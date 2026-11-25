"""Implementación para Windows: impresión por el spooler y registro de inicio automático."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def list_usb_printers() -> list[str]:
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


_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE_NAME = "AgentPrinter"


def _winreg():
    import winreg

    return winreg


def build_autostart_command(config_path: Path) -> str:
    # Windows ejecuta las entradas de Run con el directorio actual en C:\Windows\system32,
    # así que tanto el ejecutable como el config deben quedar con ruta absoluta.
    resolved_config = Path(config_path).expanduser().resolve()
    executable = Path(sys.executable).resolve()

    if getattr(sys, "frozen", False):
        return f'"{executable}" --config "{resolved_config}" --mode ui --minimized'

    script = Path(sys.argv[0]).resolve()
    return f'"{executable}" "{script}" --config "{resolved_config}" --mode ui --minimized'


def read_autostart_command() -> str | None:
    winreg = _winreg()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, _RUN_VALUE_NAME)
        return str(value)
    except FileNotFoundError:
        return None
    except OSError:
        logger.exception("No se pudo leer clave de auto-inicio en el registro")
        return None


def is_autostart_enabled() -> bool:
    return read_autostart_command() is not None


def enable_autostart(config_path: Path) -> None:
    winreg = _winreg()
    command = build_autostart_command(config_path)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, _RUN_VALUE_NAME, 0, winreg.REG_SZ, command)
    logger.info("Auto-inicio con Windows habilitado: %s", command)


def disable_autostart() -> None:
    winreg = _winreg()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, _RUN_VALUE_NAME)
        logger.info("Auto-inicio con Windows deshabilitado")
    except FileNotFoundError:
        logger.info("Auto-inicio ya estaba deshabilitado")


def sync_autostart_command(config_path: Path) -> None:
    """Repara el comando de auto-inicio si quedó apuntando a otra instalación (cambio de versión o de carpeta)."""
    # Solo desde el ejecutable instalado: correr desde código no debe apuntar el registro a un entorno de desarrollo.
    if not getattr(sys, "frozen", False):
        return

    current = read_autostart_command()
    if current is None:
        return

    executable = str(Path(sys.executable).resolve())
    if executable.lower() in current.lower():
        # El ejecutable registrado es este mismo: no se pisa el --config que haya elegido el usuario.
        return

    try:
        enable_autostart(config_path)
        logger.info("Comando de auto-inicio reapuntado a esta instalación (anterior: %s)", current)
    except OSError:
        logger.exception("No se pudo actualizar el comando de auto-inicio")


_ERROR_ALREADY_EXISTS = 183
_instance_mutex_handle: int | None = None


def acquire_single_instance_lock() -> bool:
    global _instance_mutex_handle
    try:
        import ctypes
        from ctypes import wintypes

        # use_last_error es imprescindible: ctypes preserva y restaura el last-error en cada llamada,
        # así que kernel32.GetLastError() devolvía 0 y nunca se detectaba la segunda instancia.
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        kernel32.CreateMutexW.restype = wintypes.HANDLE

        handle = kernel32.CreateMutexW(None, False, r"Local\AgentPrinterUI")
        last_error = ctypes.get_last_error()

        if not handle:
            logger.warning("No se pudo crear el mutex de instancia única (error=%s); se continúa igualmente", last_error)
            return True

        # Se conserva el handle a nivel de módulo: el mutex debe vivir mientras viva el proceso.
        _instance_mutex_handle = handle
        return last_error != _ERROR_ALREADY_EXISTS
    except Exception:
        logger.exception("No se pudo verificar instancia única; se continúa igualmente")
        return True


def open_file(path: Path) -> None:
    os.startfile(path)


def has_display() -> bool:
    return True
