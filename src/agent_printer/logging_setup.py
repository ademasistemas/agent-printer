from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_MAX_LOG_BYTES = 2 * 1024 * 1024
_BACKUP_COUNT = 3


def setup_logging(log_level: str, log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "agent_printer.log"

    level = getattr(logging, log_level.upper(), logging.INFO)

    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            log_file,
            maxBytes=_MAX_LOG_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
    ]

    # En el build con ventana (console=False) sys.stderr es None y un StreamHandler
    # falla en cada registro escrito.
    # El LaunchAgent de macOS apaga la consola para que su archivo de errores no crezca sin límite.
    if sys.stderr is not None and os.environ.get("AGENT_PRINTER_LOG_CONSOLE") != "0":
        handlers.append(logging.StreamHandler())

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        handlers=handlers,
        force=True,
    )
