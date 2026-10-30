from __future__ import annotations

import logging
import os
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__
from .autostart import disable_autostart, enable_autostart, is_autostart_enabled, sync_autostart_command
from .config import DEFAULT_API_BASE_PATH, AgentConfig, default_log_file, load_config, normalize_cloud_base_url, save_config
from .printer_backends import list_windows_printers
from .worker import AgentWorker

try:
    import pystray
    from PIL import Image, ImageDraw
except Exception:
    pystray = None
    Image = None
    ImageDraw = None

logger = logging.getLogger(__name__)


@dataclass
class DashboardState:
    is_running: bool = False
    started_at: str = "-"
    stopped_at: str = "-"
    cloud_status: str = "SIN DATOS"
    cloud_last_ok_at: str = "-"
    cloud_last_error_at: str = "-"
    cloud_last_error: str = "-"
    last_cloud_endpoint: str = "-"
    last_poll_at: str = "-"
    printers: list[str] = field(default_factory=list)
    last_job_id: str = "-"
    last_job_type: str = "-"
    last_job_status: str = "-"
    success_jobs: int = 0
    failed_jobs: int = 0


class AgentDashboard:
    def __init__(self, config_path: Path, start_minimized: bool = False) -> None:
        # Se resuelve a ruta absoluta: al arrancar con Windows el directorio actual es C:\Windows\system32
        # y una ruta relativa dejaría a la UI sin encontrar el config.
        self.config_path = Path(config_path).expanduser().resolve()
        config_path = self.config_path
        self.start_minimized = start_minimized
        self.config = self._load_config_or_defaults(config_path)
        sync_autostart_command(config_path)
        logger.info("UI iniciada con config_path=%s store=%s pos=%s agent=%s", config_path, self.config.store_id, self.config.pos_id, self.config.agent_name)

        self._state = DashboardState()
        self._lock = threading.Lock()

        self._worker_thread: threading.Thread | None = None
        self._worker_stop_event: threading.Event | None = None
        self._worker: AgentWorker | None = None
        self._log_file = default_log_file()
        self._close_hint_shown = False
        self._tray_icon: Any = None
        self._tray_thread: threading.Thread | None = None
        self._is_hidden_to_tray = False

        self.root = tk.Tk()
        self.root.title("Agent Printer")
        self.root.geometry("980x700")
        self.root.minsize(720, 560)
        self._logo_image: tk.PhotoImage | None = None

        self._set_window_icon()
        self._setup_styles()

        self._build_ui()
        self._setup_tray_icon()
        self._refresh_printers()
        self._schedule_ui_refresh()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if self._is_config_complete() and self.config.auto_start_worker:
            logger.info("Auto-inicio del worker habilitado en config; iniciando agente")
            self._start_worker(silent=True)

        # El ocultado no depende de que el worker haya arrancado: si se pidió --minimized,
        # la ventana nunca debe aparecer en pantalla al encender la PC.
        if self.start_minimized:
            if self._tray_icon:
                logger.info("Inicio minimizado: UI oculta en bandeja del sistema")
                self.root.after(300, self._hide_to_tray)
            else:
                logger.warning("Inicio minimizado sin bandeja disponible; se minimiza la ventana a la barra de tareas")
                self.root.after(300, self.root.iconify)

    def _is_config_complete(self) -> bool:
        return bool(
            self.config.cloud_base_url.strip()
            and self.config.api_key.strip()
            and self.config.store_id.strip()
            and self.config.pos_id.strip()
            and self.config.agent_name.strip()
        )

    def _load_config_or_defaults(self, config_path: Path) -> AgentConfig:
        try:
            return load_config(config_path)
        except FileNotFoundError:
            logger.warning("No existe config en %s; UI iniciará con valores vacíos.", config_path)
            return AgentConfig(
                cloud_base_url="",
                api_key="",
                store_id="",
                pos_id="",
                agent_name="",
            )
        except Exception:
            logger.exception("No se pudo cargar config en %s; UI iniciará con valores vacíos.", config_path)
            return AgentConfig(
                cloud_base_url="",
                api_key="",
                store_id="",
                pos_id="",
                agent_name="",
            )

    def _set_window_icon(self) -> None:
        try:
            icon_path = self._resource_path("favicon.ico")
            if icon_path.exists():
                self.root.iconbitmap(default=str(icon_path))
        except Exception:
            logger.exception("No se pudo aplicar favicon.ico a la ventana")

    def _setup_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            logger.debug("No fue posible cambiar tema ttk a clam")

        bg = "#EFF2F6"
        card_bg = "#FFFFFF"
        accent = "#11B8C5"
        accent_dark = "#0C9EAA"
        text_dark = "#1E293B"
        text_muted = "#64748B"

        self.root.configure(bg=bg)
        style.configure("App.TFrame", background=bg)
        style.configure("Card.TFrame", background=card_bg)
        style.configure("Header.TLabel", background=bg, foreground=text_dark, font=("Segoe UI", 20, "bold"))
        style.configure("SubHeader.TLabel", background=bg, foreground=text_muted, font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background=card_bg, foreground=text_dark, font=("Segoe UI", 11, "bold"))
        style.configure("CardValue.TLabel", background=card_bg, foreground="#0F172A", font=("Segoe UI", 10))
        style.configure("CardMetric.TLabel", background=card_bg, foreground=text_dark, font=("Segoe UI", 18, "bold"))
        style.configure("CardMetricCaption.TLabel", background=card_bg, foreground=text_muted, font=("Segoe UI", 9))
        style.configure("TopBar.TFrame", background=accent)
        style.configure("TopBarTitle.TLabel", background=accent, foreground="#FFFFFF", font=("Segoe UI", 16, "bold"))
        style.configure("TopBarSub.TLabel", background=accent, foreground="#E6FFFA", font=("Segoe UI", 10))

        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(10, 6), background=accent, foreground="#FFFFFF", borderwidth=0)
        style.map("Primary.TButton", background=[("active", accent_dark), ("pressed", accent_dark)])
        style.configure("Secondary.TButton", font=("Segoe UI", 10), padding=(10, 6), background="#E2E8F0", foreground=text_dark, borderwidth=0)
        style.map("Secondary.TButton", background=[("active", "#CBD5E1"), ("pressed", "#CBD5E1")])

        style.configure("TNotebook", background=bg, borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=(14, 8), background="#D9E2EC", foreground="#334155")
        style.map("TNotebook.Tab", background=[("selected", accent)], foreground=[("selected", "#FFFFFF")])

        style.configure("TLabelframe", background=card_bg, bordercolor="#D5DDE7", borderwidth=1)
        style.configure("TLabelframe.Label", background=card_bg, foreground=text_dark, font=("Segoe UI", 10, "bold"))
        style.configure("TCheckbutton", background=card_bg, foreground=text_dark)
        style.configure("TLabel", background=card_bg, foreground=text_dark)
        style.configure("TEntry", fieldbackground="#FFFFFF")

        style.configure("StatusOK.TLabel", background="#ECFDF3", foreground="#166534", font=("Segoe UI", 9, "bold"), padding=6)
        style.configure("StatusERROR.TLabel", background="#FEE2E2", foreground="#991B1B", font=("Segoe UI", 9, "bold"), padding=6)
        style.configure("StatusINFO.TLabel", background="#E0F2FE", foreground="#0C4A6E", font=("Segoe UI", 9, "bold"), padding=6)

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, style="App.TFrame", padding=14)
        container.pack(fill=tk.BOTH, expand=True)

        topbar = ttk.Frame(container, style="TopBar.TFrame", padding=(14, 10))
        topbar.pack(fill=tk.X, pady=(0, 10))

        brand = ttk.Frame(topbar, style="TopBar.TFrame")
        brand.pack(side=tk.LEFT, fill=tk.X, expand=True)

        title = ttk.Label(brand, text="Agent Printer", style="TopBarTitle.TLabel")
        title.pack(anchor="w")

        self.lbl_subtitle = ttk.Label(
            brand,
            text=f"Store: {self.config.store_id} · POS: {self.config.pos_id} · Agent: {self.config.agent_name}",
            style="TopBarSub.TLabel",
        )
        self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        logo_hint = ttk.Label(
            topbar,
            text="ADEMA SISTEMAS",
            style="TopBarSub.TLabel",
        )
        logo_hint.pack(side=tk.RIGHT, padx=(8, 0))

        controls_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        controls_card.pack(fill=tk.X, pady=(0, 10))

        controls = ttk.Frame(controls_card, style="Card.TFrame")
        controls.pack(fill=tk.X)

        self.btn_start = ttk.Button(controls, text="Iniciar agente", style="Primary.TButton", command=self._start_worker)
        self.btn_start.pack(side=tk.LEFT)

        self.btn_stop = ttk.Button(controls, text="Detener agente", style="Secondary.TButton", command=self._stop_worker)
        self.btn_stop.pack(side=tk.LEFT, padx=(8, 0))

        self.btn_refresh_printers = ttk.Button(controls, text="Actualizar impresoras", style="Secondary.TButton", command=self._refresh_printers)
        self.btn_refresh_printers.pack(side=tk.LEFT, padx=(8, 0))

        self.btn_open_log = ttk.Button(controls, text="Abrir log", style="Secondary.TButton", command=self._open_log_file)
        self.btn_open_log.pack(side=tk.LEFT, padx=(8, 0))

        self.lbl_status_badge = ttk.Label(controls, text="SIN DATOS", style="StatusINFO.TLabel")
        self.lbl_status_badge.pack(side=tk.RIGHT)

        notebook = ttk.Notebook(container)
        notebook.pack(fill=tk.BOTH, expand=True)

        dashboard_tab = ttk.Frame(notebook, style="App.TFrame", padding=8)
        config_tab = ttk.Frame(notebook, style="App.TFrame", padding=8)
        notebook.add(dashboard_tab, text="Dashboard")
        notebook.add(config_tab, text="Configuración")

        metrics = ttk.Frame(dashboard_tab, style="App.TFrame")
        metrics.pack(fill=tk.X, pady=(0, 10))

        self.lbl_metric_agent = self._metric_card(metrics, "Agente", "DETENIDO")
        self.lbl_metric_cloud = self._metric_card(metrics, "Cloud", "SIN DATOS")
        self.lbl_metric_ok = self._metric_card(metrics, "Jobs OK", "0")
        self.lbl_metric_fail = self._metric_card(metrics, "Jobs FAIL", "0")

        status_frame = ttk.LabelFrame(dashboard_tab, text="Estado")
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.var_running = tk.StringVar(value="No")
        self.var_started_at = tk.StringVar(value="-")
        self.var_stopped_at = tk.StringVar(value="-")
        self.var_cloud_status = tk.StringVar(value="SIN DATOS")
        self.var_cloud_ok_at = tk.StringVar(value="-")
        self.var_cloud_error_at = tk.StringVar(value="-")
        self.var_cloud_endpoint = tk.StringVar(value="-")

        self._row(status_frame, 0, "Agente corriendo:", self.var_running)
        self._row(status_frame, 1, "Iniciado:", self.var_started_at)
        self._row(status_frame, 2, "Detenido:", self.var_stopped_at)
        self._row(status_frame, 3, "Cloud:", self.var_cloud_status)
        self._row(status_frame, 4, "Último cloud OK:", self.var_cloud_ok_at)
        self._row(status_frame, 5, "Último cloud error:", self.var_cloud_error_at)
        self._row(status_frame, 6, "Último endpoint cloud:", self.var_cloud_endpoint)

        jobs_frame = ttk.LabelFrame(dashboard_tab, text="Trabajos")
        jobs_frame.pack(fill=tk.X, pady=(0, 10))

        self.var_last_job_id = tk.StringVar(value="-")
        self.var_last_job_type = tk.StringVar(value="-")
        self.var_last_job_status = tk.StringVar(value="-")
        self.var_success_jobs = tk.StringVar(value="0")
        self.var_failed_jobs = tk.StringVar(value="0")
        self.var_last_poll_at = tk.StringVar(value="-")

        self._row(jobs_frame, 0, "Último job id:", self.var_last_job_id)
        self._row(jobs_frame, 1, "Último job tipo:", self.var_last_job_type)
        self._row(jobs_frame, 2, "Último job estado:", self.var_last_job_status)
        self._row(jobs_frame, 3, "Jobs OK:", self.var_success_jobs)
        self._row(jobs_frame, 4, "Jobs FAIL:", self.var_failed_jobs)
        self._row(jobs_frame, 5, "Último poll:", self.var_last_poll_at)

        cloud_error_frame = ttk.LabelFrame(dashboard_tab, text="Último error cloud")
        cloud_error_frame.pack(fill=tk.BOTH, expand=False, pady=(0, 10))
        self.txt_cloud_error = tk.Text(cloud_error_frame, height=4, wrap=tk.WORD)
        self.txt_cloud_error.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.txt_cloud_error.insert("1.0", "-")
        self.txt_cloud_error.configure(state=tk.DISABLED)

        printers_frame = ttk.LabelFrame(dashboard_tab, text="Impresoras detectadas")
        printers_frame.pack(fill=tk.BOTH, expand=True)

        self.list_printers = tk.Listbox(printers_frame, height=8)
        self.list_printers.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=8)

        scrollbar = ttk.Scrollbar(printers_frame, orient=tk.VERTICAL, command=self.list_printers.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=8, pady=8)
        self.list_printers.configure(yscrollcommand=scrollbar.set)

        self._build_config_tab(config_tab)

    def _metric_card(self, parent: ttk.Frame, title: str, value: str) -> ttk.Label:
        card = ttk.Frame(parent, style="Card.TFrame", padding=(12, 10))
        card.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        ttk.Label(card, text=title, style="CardMetricCaption.TLabel").pack(anchor="w")
        value_label = ttk.Label(card, text=value, style="CardMetric.TLabel")
        value_label.pack(anchor="w", pady=(2, 0))
        return value_label

    def _build_config_tab(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(fill=tk.BOTH, expand=True)

        # Las acciones van junto al título: al pie del formulario quedaban fuera de la ventana
        # en pantallas chicas o con escalado alto.
        header = ttk.Frame(card, style="Card.TFrame")
        header.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 12))

        ttk.Label(header, text="Configuración del agente", style="CardTitle.TLabel").pack(side=tk.LEFT)
        ttk.Button(header, text="Guardar configuración", command=self._save_config_form).pack(side=tk.RIGHT)
        ttk.Button(header, text="Recargar desde archivo", command=self._reload_config_form).pack(side=tk.RIGHT, padx=(0, 8))

        self.var_cfg_cloud_base_url = tk.StringVar()
        self.var_cfg_api_key = tk.StringVar()
        self.var_cfg_store_id = tk.StringVar()
        self.var_cfg_pos_id = tk.StringVar()
        self.var_cfg_agent_name = tk.StringVar()
        self.var_cfg_poll_interval_ms = tk.StringVar()
        self.var_cfg_heartbeat_interval_sec = tk.StringVar()
        self.var_cfg_request_timeout_sec = tk.StringVar()
        self.var_cfg_max_payload_bytes = tk.StringVar()
        self.var_cfg_verify_ssl = tk.BooleanVar(value=True)
        self.var_cfg_log_level = tk.StringVar()
        self.var_cfg_auto_start_worker = tk.BooleanVar(value=True)
        self.var_cfg_autostart_windows = tk.BooleanVar(value=self._read_autostart_state())

        self._cfg_row(card, 1, "Cloud Base URL (solo dominio)", self.var_cfg_cloud_base_url)
        ttk.Label(card, text=f"Se completa automáticamente con {DEFAULT_API_BASE_PATH}", style="SubHeader.TLabel").grid(row=2, column=1, columnspan=3, sticky="w", pady=(0, 4))
        self._cfg_row(card, 3, "API Key", self.var_cfg_api_key, show="*")
        self._cfg_row(card, 4, "Store ID", self.var_cfg_store_id)
        self._cfg_row(card, 5, "POS ID", self.var_cfg_pos_id)
        self._cfg_row(card, 6, "Agent Name", self.var_cfg_agent_name)
        self._cfg_row(card, 7, "poll_interval_ms", self.var_cfg_poll_interval_ms)
        self._cfg_row(card, 8, "heartbeat_interval_sec", self.var_cfg_heartbeat_interval_sec)
        self._cfg_row(card, 9, "request_timeout_sec", self.var_cfg_request_timeout_sec)
        self._cfg_row(card, 10, "max_payload_bytes", self.var_cfg_max_payload_bytes)
        self._cfg_row(card, 11, "log_level", self.var_cfg_log_level)

        ttk.Label(card, text="verify_ssl", style="CardValue.TLabel").grid(row=12, column=0, sticky="w", pady=4)
        ttk.Checkbutton(card, variable=self.var_cfg_verify_ssl).grid(row=12, column=1, sticky="w", pady=4)

        ttk.Label(card, text="Iniciar agente al abrir la app", style="CardValue.TLabel").grid(row=13, column=0, sticky="w", pady=4)
        ttk.Checkbutton(card, variable=self.var_cfg_auto_start_worker).grid(row=13, column=1, sticky="w", pady=4)

        ttk.Label(card, text="Iniciar con Windows (al encender la PC)", style="CardValue.TLabel").grid(row=14, column=0, sticky="w", pady=4)
        # Se aplica al instante: "Guardar configuración" se bloquea con el agente corriendo
        # y el tilde quedaría sin efecto.
        ttk.Checkbutton(card, variable=self.var_cfg_autostart_windows, command=self._apply_autostart_setting).grid(row=14, column=1, sticky="w", pady=4)

        info = ttk.Label(
            card,
            text=f"Archivo: {self.config_path}",
            style="SubHeader.TLabel",
        )
        info.grid(row=15, column=0, columnspan=4, sticky="w", pady=(12, 0))

        for column in range(4):
            card.columnconfigure(column, weight=1)

        self._load_config_to_form(self.config)

    def _cfg_row(self, frame: ttk.Frame, row: int, label: str, var: tk.StringVar, show: str | None = None) -> None:
        ttk.Label(frame, text=label, style="CardValue.TLabel").grid(row=row, column=0, sticky="w", pady=4, padx=(0, 8))
        entry = ttk.Entry(frame, textvariable=var, width=56, show=show or "")
        entry.grid(row=row, column=1, columnspan=3, sticky="ew", pady=4)

    def _load_config_to_form(self, config: AgentConfig) -> None:
        self.var_cfg_cloud_base_url.set(self._cloud_base_url_for_display(config.cloud_base_url))
        self.var_cfg_api_key.set(config.api_key)
        self.var_cfg_store_id.set(config.store_id)
        self.var_cfg_pos_id.set(config.pos_id)
        self.var_cfg_agent_name.set(config.agent_name)
        self.var_cfg_poll_interval_ms.set(str(config.poll_interval_ms))
        self.var_cfg_heartbeat_interval_sec.set(str(config.heartbeat_interval_sec))
        self.var_cfg_request_timeout_sec.set(str(config.request_timeout_sec))
        self.var_cfg_max_payload_bytes.set(str(config.max_payload_bytes))
        self.var_cfg_verify_ssl.set(bool(config.verify_ssl))
        self.var_cfg_log_level.set(config.log_level)
        self.var_cfg_auto_start_worker.set(bool(config.auto_start_worker))
        self.var_cfg_autostart_windows.set(self._read_autostart_state())

    def _reload_config_form(self) -> None:
        try:
            self.config = load_config(self.config_path)
            self._load_config_to_form(self.config)
            self._update_subtitle()
            messagebox.showinfo("Configuración", "Configuración recargada correctamente.")
        except Exception as exc:
            logger.exception("Error recargando configuración")
            messagebox.showerror("Configuración", f"No se pudo recargar config:\n{exc}")

    def _save_config_form(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            messagebox.showwarning("Configuración", "Detén el agente antes de guardar cambios de configuración.")
            return

        try:
            new_config = AgentConfig(
                cloud_base_url=normalize_cloud_base_url(self.var_cfg_cloud_base_url.get()),
                api_key=self.var_cfg_api_key.get().strip(),
                store_id=self.var_cfg_store_id.get().strip(),
                pos_id=self.var_cfg_pos_id.get().strip(),
                agent_name=self.var_cfg_agent_name.get().strip(),
                poll_interval_ms=int(self.var_cfg_poll_interval_ms.get().strip()),
                heartbeat_interval_sec=int(self.var_cfg_heartbeat_interval_sec.get().strip()),
                request_timeout_sec=int(self.var_cfg_request_timeout_sec.get().strip()),
                max_payload_bytes=int(self.var_cfg_max_payload_bytes.get().strip()),
                verify_ssl=bool(self.var_cfg_verify_ssl.get()),
                log_level=self.var_cfg_log_level.get().strip() or "INFO",
                auto_start_worker=bool(self.var_cfg_auto_start_worker.get()),
            )
            save_config(self.config_path, new_config)
            self.config = new_config
            self._update_subtitle()
            self._apply_autostart_setting(ensure_worker_autostart=False)
            messagebox.showinfo("Configuración", "Cambios guardados correctamente.")
        except ValueError as exc:
            messagebox.showerror("Configuración", f"Valores inválidos:\n{exc}")
        except Exception as exc:
            logger.exception("Error guardando configuración")
            messagebox.showerror("Configuración", f"No se pudo guardar config:\n{exc}")

    def _read_autostart_state(self) -> bool:
        try:
            return is_autostart_enabled()
        except Exception:
            logger.exception("No se pudo leer estado de auto-inicio con Windows")
            return False

    def _apply_autostart_setting(self, ensure_worker_autostart: bool = True) -> None:
        enabled = bool(self.var_cfg_autostart_windows.get())
        try:
            if enabled:
                enable_autostart(self.config_path)
            else:
                disable_autostart()
        except Exception as exc:
            logger.exception("Error aplicando auto-inicio con Windows enabled=%s", enabled)
            messagebox.showerror(
                "Iniciar con Windows",
                f"No se pudo {'habilitar' if enabled else 'deshabilitar'} el inicio automático con Windows:\n{exc}",
            )
            self.var_cfg_autostart_windows.set(self._read_autostart_state())
            return

        if enabled and ensure_worker_autostart:
            self._ensure_worker_autostart_for_windows_start()

    def _ensure_worker_autostart_for_windows_start(self) -> None:
        # Iniciar con Windows solo abre la app: sin auto_start_worker quedaría en la bandeja
        # sin conectar con el cloud, que es justo lo que el usuario espera que pase solo.
        if not self._is_config_complete():
            logger.warning("Inicio con Windows activado con configuración incompleta en %s", self.config_path)
            messagebox.showwarning(
                "Iniciar con Windows",
                "Se activó el inicio con Windows, pero la configuración guardada está incompleta.\n"
                "Completá los datos y presioná «Guardar configuración» para que el agente conecte al encender la PC.",
            )
            return

        if self.config.auto_start_worker:
            return

        self.config.auto_start_worker = True
        self.var_cfg_auto_start_worker.set(True)
        try:
            save_config(self.config_path, self.config)
        except Exception:
            logger.exception("No se pudo persistir auto_start_worker al activar el inicio con Windows")
            return

        logger.info("auto_start_worker activado junto al inicio con Windows")
        messagebox.showinfo(
            "Iniciar con Windows",
            "También se activó «Iniciar agente al abrir la app».\n"
            "Sin esa opción, al encender la PC solo se abriría el ícono en la bandeja sin conectar con el cloud.",
        )

    def _cloud_base_url_for_display(self, value: str) -> str:
        normalized = normalize_cloud_base_url(value)
        if normalized.lower().endswith(DEFAULT_API_BASE_PATH):
            return normalized[: -len(DEFAULT_API_BASE_PATH)]
        return normalized

    def _update_subtitle(self) -> None:
        self.lbl_subtitle.configure(text=f"Store: {self.config.store_id} · POS: {self.config.pos_id} · Agent: {self.config.agent_name}")

    def _resource_path(self, filename: str) -> Path:
        candidates: list[Path] = []
        if getattr(sys, "frozen", False):
            candidates.append(Path(sys.executable).resolve().parent / filename)
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass:
                candidates.append(Path(meipass) / filename)

        current = Path(__file__).resolve()
        candidates.append(current.parents[3] / filename)
        candidates.append(current.parents[2] / filename)
        candidates.append(Path.cwd() / filename)

        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0]

    def _row(self, frame: ttk.LabelFrame, row: int, label: str, value_var: tk.StringVar) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=3)
        ttk.Label(frame, textvariable=value_var).grid(row=row, column=1, sticky="w", padx=8, pady=3)

    def _now(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _on_worker_event(self, event: str, data: dict[str, Any]) -> None:
        logger.info("Evento worker event=%s data=%s", event, data)
        with self._lock:
            if event == "worker_started":
                self._state.is_running = True
                self._state.started_at = self._now()
                self._state.last_job_status = "-"
            elif event == "worker_stopped":
                self._state.is_running = False
                self._state.stopped_at = self._now()
            elif event == "heartbeat_ok":
                self._state.cloud_status = "OK"
                self._state.cloud_last_ok_at = self._now()
            elif event == "inventory_updated":
                usb_printers = data.get("usb_printers") or []
                self._state.printers = [str(name) for name in usb_printers if isinstance(name, str) and name.strip()]
            elif event == "poll_no_job":
                self._state.last_poll_at = self._now()
            elif event == "job_received":
                self._state.last_job_id = str(data.get("job_id", "-"))
                self._state.last_job_type = str(data.get("job_type", "-"))
                self._state.last_job_status = "PROCESSING"
            elif event == "job_success":
                self._state.last_job_status = "SUCCESS"
                self._state.success_jobs += 1
            elif event == "job_failed":
                self._state.last_job_status = "FAILED"
                self._state.failed_jobs += 1
            elif event == "cloud_ok":
                self._state.cloud_status = "OK"
                self._state.cloud_last_ok_at = self._now()
                self._state.last_cloud_endpoint = str(data.get("endpoint", "-"))
            elif event == "cloud_error":
                self._state.cloud_status = "ERROR"
                self._state.cloud_last_error_at = self._now()
                self._state.cloud_last_error = str(data.get("error", "Sin detalle"))

    def _start_worker(self, silent: bool = False) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            logger.info("Solicitud iniciar agente ignorada: worker ya está corriendo")
            return

        missing_fields: list[str] = []
        if not self.config.cloud_base_url.strip():
            missing_fields.append("Cloud Base URL")
        if not self.config.api_key.strip():
            missing_fields.append("API Key")
        if not self.config.store_id.strip():
            missing_fields.append("Store ID")
        if not self.config.pos_id.strip():
            missing_fields.append("POS ID")
        if not self.config.agent_name.strip():
            missing_fields.append("Agent Name")

        if missing_fields:
            logger.warning("No se puede iniciar worker: faltan campos %s", missing_fields)
            if not silent:
                messagebox.showwarning(
                    "Configuración incompleta",
                    "Completa y guarda estos campos en la pestaña Configuración antes de iniciar el agente:\n- "
                    + "\n- ".join(missing_fields),
                )
            return

        logger.info("Iniciando worker desde UI")
        self._worker_stop_event = threading.Event()
        self._worker = AgentWorker(self.config, status_callback=self._on_worker_event)

        def runner() -> None:
            assert self._worker is not None
            self._worker.run_forever(stop_event=self._worker_stop_event)

        self._worker_thread = threading.Thread(target=runner, name="AgentWorkerThread", daemon=True)
        self._worker_thread.start()

    def _stop_worker(self) -> None:
        logger.info("Solicitud detener worker desde UI")
        if self._worker_stop_event:
            self._worker_stop_event.set()

    def _refresh_printers(self) -> None:
        logger.info("Actualizar impresoras: inicio de detección")
        detected: list[str] = []
        with self._lock:
            try:
                detected = list_windows_printers()
                self._state.printers = detected
                logger.info("Actualizar impresoras: detectadas=%s nombres=%s", len(detected), detected)
            except Exception as exc:
                self._state.printers = [f"Error detectando impresoras: {exc}"]
                logger.exception("Actualizar impresoras: error durante detección")
                return

        if self._worker and self._worker_thread and self._worker_thread.is_alive():
            try:
                self._worker.request_inventory_refresh(detected)
                logger.info("Actualizar impresoras: inventario solicitado a cloud usb_count=%s", len(detected))
            except Exception:
                logger.exception("Actualizar impresoras: error solicitando subida de inventario")

    def _open_log_file(self) -> None:
        logger.info("UI: abrir log solicitado path=%s", self._log_file)
        try:
            self._log_file.parent.mkdir(parents=True, exist_ok=True)
            if not self._log_file.exists():
                self._log_file.touch(exist_ok=True)
            os.startfile(self._log_file)
            logger.info("UI: log abierto correctamente path=%s", self._log_file)
        except Exception as exc:
            logger.exception("UI: error abriendo log path=%s", self._log_file)
            messagebox.showerror("Abrir log", f"No se pudo abrir el log:\n{exc}")

    def _setup_tray_icon(self) -> None:
        if pystray is None or Image is None:
            logger.warning("pystray/Pillow no disponibles; se desactiva icono en bandeja del sistema")
            return

        icon_image = self._build_tray_image()
        if icon_image is None:
            logger.warning("No se pudo crear icono para bandeja del sistema")
            return

        def on_open(_icon: Any, _item: Any) -> None:
            self.root.after(0, self._show_from_tray)

        def on_exit(_icon: Any, _item: Any) -> None:
            self.root.after(0, self._shutdown_app)

        menu = pystray.Menu(
            pystray.MenuItem("Abrir", on_open, default=True),
            pystray.MenuItem(f"Versión {__version__}", lambda *_: None, enabled=False),
            pystray.MenuItem("Salir", on_exit),
        )

        self._tray_icon = pystray.Icon("agent_printer", icon_image, "Agent Printer", menu)
        self._tray_thread = threading.Thread(target=self._run_tray_icon, name="AgentTrayIconThread", daemon=True)
        self._tray_thread.start()
        logger.info("Bandeja del sistema inicializada con menú contextual")

    def _build_tray_image(self) -> Any:
        if Image is None:
            return None

        try:
            icon_path = self._resource_path("favicon.ico")
            if icon_path.exists():
                return Image.open(icon_path)
        except Exception:
            logger.exception("No se pudo cargar favicon.ico para bandeja")

        try:
            image = Image.new("RGBA", (64, 64), (17, 184, 197, 255))
            draw = ImageDraw.Draw(image)
            draw.rectangle((18, 14, 46, 50), fill=(255, 255, 255, 255))
            draw.rectangle((22, 18, 42, 26), fill=(17, 184, 197, 255))
            draw.rectangle((22, 30, 42, 46), fill=(17, 184, 197, 255))
            return image
        except Exception:
            logger.exception("No se pudo crear icono de fallback para bandeja")
            return None

    def _run_tray_icon(self) -> None:
        if not self._tray_icon:
            return
        try:
            self._tray_icon.run()
        except Exception:
            logger.exception("Error ejecutando icono de bandeja")

    def _show_from_tray(self) -> None:
        self._is_hidden_to_tray = False
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _hide_to_tray(self) -> None:
        self._is_hidden_to_tray = True
        self.root.withdraw()

    def _stop_tray_icon(self) -> None:
        if self._tray_icon:
            try:
                self._tray_icon.stop()
            except Exception:
                logger.exception("Error al detener icono de bandeja")
        if self._tray_thread and self._tray_thread.is_alive():
            self._tray_thread.join(timeout=2)
        self._tray_icon = None
        self._tray_thread = None

    def _shutdown_app(self) -> None:
        logger.info("Cerrando UI desde bandeja/ventana")
        if self._worker_stop_event:
            self._worker_stop_event.set()
        self._stop_tray_icon()
        try:
            self.root.destroy()
        except Exception:
            logger.exception("Error al destruir ventana principal")

    def _schedule_ui_refresh(self) -> None:
        self._render_state()
        self.root.after(1000, self._schedule_ui_refresh)

    def _render_state(self) -> None:
        with self._lock:
            state = DashboardState(**self._state.__dict__)

        self.var_running.set("Sí" if state.is_running else "No")
        self.var_started_at.set(state.started_at)
        self.var_stopped_at.set(state.stopped_at)
        self.var_cloud_status.set(state.cloud_status)
        self.var_cloud_ok_at.set(state.cloud_last_ok_at)
        self.var_cloud_error_at.set(state.cloud_last_error_at)
        self.var_cloud_endpoint.set(state.last_cloud_endpoint)

        if state.cloud_status == "OK":
            self.lbl_status_badge.configure(text="CLOUD OK", style="StatusOK.TLabel")
        elif state.cloud_status == "ERROR":
            self.lbl_status_badge.configure(text="CLOUD ERROR", style="StatusERROR.TLabel")
        else:
            self.lbl_status_badge.configure(text="SIN DATOS", style="StatusINFO.TLabel")

        self.lbl_metric_agent.configure(text="ACTIVO" if state.is_running else "DETENIDO")
        self.lbl_metric_cloud.configure(text=state.cloud_status)
        self.lbl_metric_ok.configure(text=str(state.success_jobs))
        self.lbl_metric_fail.configure(text=str(state.failed_jobs))

        self.var_last_job_id.set(state.last_job_id)
        self.var_last_job_type.set(state.last_job_type)
        self.var_last_job_status.set(state.last_job_status)
        self.var_success_jobs.set(str(state.success_jobs))
        self.var_failed_jobs.set(str(state.failed_jobs))
        self.var_last_poll_at.set(state.last_poll_at)

        self.txt_cloud_error.configure(state=tk.NORMAL)
        self.txt_cloud_error.delete("1.0", tk.END)
        self.txt_cloud_error.insert("1.0", state.cloud_last_error)
        self.txt_cloud_error.configure(state=tk.DISABLED)

        self.list_printers.delete(0, tk.END)
        if state.printers:
            for printer_name in state.printers:
                self.list_printers.insert(tk.END, printer_name)
        else:
            self.list_printers.insert(tk.END, "No se detectaron impresoras")

    def _on_close(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            logger.info("UI cerrada por usuario: se oculta en bandeja y el agente sigue en segundo plano")
            if self._tray_icon:
                self._hide_to_tray()
            else:
                self.root.iconify()
            if not self._close_hint_shown:
                self._close_hint_shown = True
                messagebox.showinfo(
                    "Agent Printer",
                    "El agente sigue ejecutándose en segundo plano.\n"
                    "Usa el ícono junto al reloj (clic derecho) para Abrir o Salir.",
                )
            return

        self._shutdown_app()

    def run(self) -> None:
        self.root.mainloop()


_ERROR_ALREADY_EXISTS = 183
_instance_mutex_handle: int | None = None


def _acquire_single_instance_lock() -> bool:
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


def run_dashboard(config_path: Path, start_minimized: bool = False) -> None:
    if not _acquire_single_instance_lock():
        logger.warning("Agent Printer ya está en ejecución; se cierra esta instancia")
        if start_minimized:
            # Arranque con Windows: no molestar con diálogos si ya hay una instancia viva.
            return
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(
            "Agent Printer",
            "Agent Printer ya se está ejecutando.\nBusca el ícono junto al reloj (bandeja del sistema).",
        )
        root.destroy()
        return

    dashboard = AgentDashboard(config_path=config_path, start_minimized=start_minimized)
    dashboard.run()
