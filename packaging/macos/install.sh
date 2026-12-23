#!/usr/bin/env bash
# Instala o actualiza Agent Printer en macOS. Arranca solo al iniciar sesión.
#
#   bash packaging/macos/install.sh        (SIN sudo)
#
# La configuración se pide solo la primera vez. Para instalar sin preguntas, definir
# AP_CLOUD_URL, AP_API_KEY, AP_STORE_ID, AP_POS_ID y (opcional) AP_AGENT_NAME.
set -euo pipefail

LABEL=com.ademasistemas.agentprinter
APP_DIR="$HOME/Library/Application Support/AgentPrinter"
CONF="$APP_DIR/config.yaml"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SRC_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DOMAIN="gui/$(id -u)"

[ "$(uname)" = Darwin ] || { echo "Este instalador es para macOS."; exit 1; }
[ "$(id -u)" != 0 ] || { echo "Ejecutalo SIN sudo, con el usuario que va a usar la PC."; exit 1; }
[ -f "$SRC_ROOT/run.py" ] || { echo "No encuentro run.py en $SRC_ROOT"; exit 1; }

echo "[1/4] Buscando Python..."
if ! python3 -c 'import sys, venv; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
    echo "Falta Python 3.9 o más nuevo. Instalalo desde https://www.python.org/downloads/macos/"
    echo "(o con: xcode-select --install) y volvé a ejecutar este instalador."
    exit 1
fi

echo "[2/4] Copiando la aplicación a $APP_DIR..."
mkdir -p "$APP_DIR/logs" "$HOME/Library/LaunchAgents"
rm -rf "$APP_DIR/src"
cp -R "$SRC_ROOT/src" "$APP_DIR/src"
find "$APP_DIR/src" -name '__pycache__' -type d -prune -exec rm -rf {} +
cp "$SRC_ROOT/run.py" "$SRC_ROOT/requirements.txt" "$APP_DIR/"
[ -x "$APP_DIR/venv/bin/python" ] || python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/python" -m pip install -q -r "$APP_DIR/requirements.txt"

echo "[3/4] Configuración..."
if [ -f "$CONF" ]; then
    echo "      Se conserva la configuración existente: $CONF"
else
    ask() {  # variable, texto, valor por defecto
        local current="${!1:-}"
        if [ -z "$current" ]; then
            read -r -p "      $2${3:+ [$3]}: " current
            current="${current:-${3:-}}"
        fi
        export "$1=$current"
    }
    ask AP_CLOUD_URL "Dirección del servidor (ej. https://dominio)" ""
    if [ -z "${AP_API_KEY:-}" ]; then
        read -r -s -p "      API Key (no se muestra al escribir): " AP_API_KEY; echo
    fi
    export AP_API_KEY
    ask AP_STORE_ID "Store ID" ""
    ask AP_POS_ID "POS ID" ""
    ask AP_AGENT_NAME "Nombre del agente" "$(hostname -s)"

    # Los valores viajan por variables de entorno (no por argumentos, que se ven con `ps`).
    (umask 077; PYTHONPATH="$APP_DIR/src" "$APP_DIR/venv/bin/python" -B - "$CONF" <<'PY'
import os
import sys
from pathlib import Path

from agent_printer.config import AgentConfig, save_config

keys = {"cloud_base_url": "AP_CLOUD_URL", "api_key": "AP_API_KEY", "store_id": "AP_STORE_ID",
        "pos_id": "AP_POS_ID", "agent_name": "AP_AGENT_NAME"}
values = {field: os.environ.get(env, "").strip() for field, env in keys.items()}
missing = [keys[field] for field, value in values.items() if not value]
if missing:
    sys.exit("Faltan datos: " + ", ".join(missing))
save_config(Path(sys.argv[1]), AgentConfig(**values))
PY
    )
fi
chmod 600 "$CONF"

echo "[4/4] Activando el inicio automático..."
"$APP_DIR/venv/bin/python" -B - "$PLIST" "$LABEL" "$APP_DIR" <<'PY'
import plistlib
import sys

plist_path, label, app_dir = sys.argv[1:]
data = {
    "Label": label,
    # caffeinate evita que la Mac entre en reposo (y deje de imprimir) mientras corre el agente.
    "ProgramArguments": ["/usr/bin/caffeinate", "-i", f"{app_dir}/venv/bin/python", f"{app_dir}/run.py",
                         "--config", f"{app_dir}/config.yaml", "--mode", "worker"],
    "WorkingDirectory": app_dir,
    "RunAtLoad": True,
    "KeepAlive": True,
    "ThrottleInterval": 10,
    # El registro normal va a logs/agent_printer.log (rotativo); acá solo quedan las caídas.
    "EnvironmentVariables": {"AGENT_PRINTER_LOG_CONSOLE": "0", "PYTHONDONTWRITEBYTECODE": "1"},
    "StandardErrorPath": f"{app_dir}/logs/launchd-error.log",
}
with open(plist_path, "wb") as handle:
    plistlib.dump(data, handle)
PY

launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
# bootout tarda un momento en liberar el nombre.
for _ in 1 2 3 4 5; do
    launchctl bootstrap "$DOMAIN" "$PLIST" 2>/dev/null && break
    sleep 1
done
sleep 3

if launchctl print "$DOMAIN/$LABEL" 2>/dev/null | grep -q 'state = running'; then
    echo "LISTO: Agent Printer está corriendo."
else
    echo "El agente no quedó activo. Revisá: $APP_DIR/logs/"
    exit 1
fi
echo "Impresoras configuradas en la Mac:"
lpstat -e 2>/dev/null || echo "  (ninguna todavía: ver README_MAC.md, paso 1)"
echo "Ver registros: tail -f \"$APP_DIR/logs/agent_printer.log\""
