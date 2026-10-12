from __future__ import annotations

from dataclasses import dataclass, asdict
import os
from pathlib import Path
import sys
from typing import Any, Dict

import yaml


DEFAULT_API_BASE_PATH = "/api/print/v1"


def _app_data_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "AgentPrinter"
    return Path.home() / ".agent_printer"


def _default_config_path() -> Path:
    if getattr(sys, "frozen", False):
        return _app_data_dir() / "config.yaml"
    return Path("config.yaml")


def default_log_dir() -> Path:
    if getattr(sys, "frozen", False):
        return _app_data_dir() / "logs"
    return Path("logs")


def default_log_file() -> Path:
    return default_log_dir() / "agent_printer.log"


DEFAULT_CONFIG_PATH = _default_config_path()


@dataclass
class AgentConfig:
    cloud_base_url: str
    api_key: str
    store_id: str
    pos_id: str
    agent_name: str
    poll_interval_ms: int = 2000
    heartbeat_interval_sec: int = 15
    request_timeout_sec: int = 15
    max_payload_bytes: int = 262_144
    verify_ssl: bool = True
    log_level: str = "INFO"
    auto_start_worker: bool = True


def normalize_cloud_base_url(value: str) -> str:
    normalized = value.strip().rstrip("/")
    if not normalized:
        return ""

    lower_value = normalized.lower()
    if lower_value.endswith(DEFAULT_API_BASE_PATH):
        return normalized
    if lower_value.endswith("/api/print"):
        return f"{normalized}/v1"
    if lower_value.endswith("/api"):
        return f"{normalized}/print/v1"
    return f"{normalized}{DEFAULT_API_BASE_PATH}"


def _validate_minimal(data: Dict[str, Any]) -> None:
    required = ["cloud_base_url", "api_key", "store_id", "pos_id", "agent_name"]
    missing = [key for key in required if not data.get(key)]
    if missing:
        raise ValueError(f"Faltan claves requeridas en config: {', '.join(missing)}")


def load_config(config_path: Path) -> AgentConfig:
    if not config_path.exists():
        raise FileNotFoundError(f"No existe archivo de configuración: {config_path}")

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if isinstance(raw.get("cloud_base_url"), str):
        raw["cloud_base_url"] = normalize_cloud_base_url(raw["cloud_base_url"])
    _validate_minimal(raw)
    return AgentConfig(**raw)


def save_config(config_path: Path, config: AgentConfig) -> None:
    config_path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(config)
    payload["cloud_base_url"] = normalize_cloud_base_url(str(payload.get("cloud_base_url", "")))
    config_path.write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")
