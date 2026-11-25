from __future__ import annotations

import argparse
import base64
import logging
from pathlib import Path

from . import __version__
from .config import DEFAULT_CONFIG_PATH, AgentConfig, default_log_dir, load_config, save_config
from .logging_setup import setup_logging
from .platforms import has_display
from .printer_backends import print_lan_raw, print_usb_raw
from .worker import AgentWorker

logger = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Agent Printer - Local Print Agent")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="Ruta de config.yaml")
    # Default "ui": abrir el exe sin argumentos debe mostrar ventana, no dejar un worker invisible.
    parser.add_argument("--mode", choices=["worker", "setup", "test-usb", "test-lan", "ui"], default="ui")
    parser.add_argument("--minimized", action="store_true", help="Inicia la UI oculta en la bandeja del sistema")
    parser.add_argument("--usb-printer", default="")
    parser.add_argument("--lan-ip", default="")
    parser.add_argument("--lan-port", type=int, default=9100)
    parser.add_argument("--message", default="TEST AGENT PRINTER")
    parser.add_argument("--version", action="version", version=f"Agent Printer {__version__}")
    return parser.parse_args()


def _setup_interactive(config_path: Path) -> None:
    print("=== Configuración inicial Agent Printer ===")
    cloud_base_url = input("Cloud Base URL (solo dominio, ej. https://dominio): ").strip()
    api_key = input("API key: ").strip()
    store_id = input("Store ID: ").strip()
    pos_id = input("POS ID: ").strip()
    agent_name = input("Agent Name (ej PC-CAJA-01): ").strip()

    cfg = AgentConfig(
        cloud_base_url=cloud_base_url,
        api_key=api_key,
        store_id=store_id,
        pos_id=pos_id,
        agent_name=agent_name,
    )
    save_config(config_path, cfg)
    print(f"Configuración guardada en: {config_path}")


def _build_test_payload(message: str) -> bytes:
    esc = b"\x1b"
    gs = b"\x1d"
    init = esc + b"@"
    center = esc + b"a\x01"
    left = esc + b"a\x00"
    bold_on = esc + b"E\x01"
    bold_off = esc + b"E\x00"
    cut = gs + b"V\x41\x00"
    ticket = b""
    ticket += init
    ticket += center + bold_on + b"AGENT PRINTER TEST\n" + bold_off
    ticket += left
    ticket += f"{message}\n".encode("cp437", errors="replace")
    ticket += b"\n\n\n"
    ticket += cut
    return ticket


def _run_test_usb(printer_name: str, message: str) -> None:
    payload = _build_test_payload(message)
    sent = print_usb_raw(printer_name, payload)
    print(f"OK USB bytes enviados: {sent}")


def _run_test_lan(ip: str, port: int, message: str) -> None:
    payload = _build_test_payload(message)
    sent = print_lan_raw(ip=ip, port=port, payload=payload)
    print(f"OK LAN bytes enviados: {sent}")


def main() -> None:
    args = _parse_args()
    config_path = Path(args.config)
    log_dir = default_log_dir()

    if args.mode == "ui":
        log_level = "INFO"
        try:
            cfg = load_config(config_path)
            log_level = cfg.log_level
        except Exception:
            logger.warning("UI iniciada sin config válida en %s; usando log level INFO", config_path)
        setup_logging(log_level, log_dir)
        from .ui import run_dashboard

        run_dashboard(config_path, start_minimized=args.minimized)
        return

    if args.mode == "setup":
        _setup_interactive(config_path)
        return

    if args.mode == "test-usb":
        if not args.usb_printer:
            raise SystemExit("Debe indicar --usb-printer")
        _run_test_usb(args.usb_printer, args.message)
        return

    if args.mode == "test-lan":
        if not args.lan_ip:
            raise SystemExit("Debe indicar --lan-ip")
        _run_test_lan(args.lan_ip, args.lan_port, args.message)
        return

    try:
        cfg = load_config(config_path)
    except Exception as exc:
        setup_logging("INFO", log_dir)
        if not has_display():
            logger.error("No se puede iniciar el worker: config inválida o ausente en %s (%s)", config_path, exc)
            raise SystemExit(1)
        logger.warning("No se pudo iniciar worker por config inválida o ausente (%s). Se abre UI para configurar.", exc)
        from .ui import run_dashboard

        run_dashboard(config_path)
        return

    setup_logging(cfg.log_level, log_dir)
    logger.info("Iniciando agente version=%s con config=%s", __version__, config_path)
    AgentWorker(cfg).run_forever()
