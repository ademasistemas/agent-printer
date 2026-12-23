"""Código que depende del sistema operativo.

Cada módulo expone las mismas funciones; el resto del agente importa desde acá y no
necesita saber en qué sistema corre.
"""

from __future__ import annotations

import sys

if sys.platform == "win32":
    from . import windows as _impl
elif sys.platform == "darwin":
    from . import macos as _impl
else:
    from . import linux as _impl

list_usb_printers = _impl.list_usb_printers
print_usb_raw = _impl.print_usb_raw
is_autostart_enabled = _impl.is_autostart_enabled
enable_autostart = _impl.enable_autostart
disable_autostart = _impl.disable_autostart
sync_autostart_command = _impl.sync_autostart_command
acquire_single_instance_lock = _impl.acquire_single_instance_lock
open_file = _impl.open_file
has_display = _impl.has_display
