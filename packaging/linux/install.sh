#!/usr/bin/env bash
# Instala o actualiza Agent Printer como servicio de systemd (Ubuntu/Debian).
#
#   sudo ./packaging/linux/install.sh
#
# La configuración se pide solo la primera vez. Para instalar sin preguntas, definir
# AP_CLOUD_URL, AP_API_KEY, AP_STORE_ID, AP_POS_ID y (opcional) AP_AGENT_NAME,
# y ejecutar con `sudo -E`.
set -euo pipefail

APP_DIR=/opt/agent-printer
CONF_DIR=/etc/agent-printer
CONF="$CONF_DIR/config.yaml"
SERVICE=agent-printer
RUN_USER=agentprinter
SRC_ROOT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"

[ "$(id -u)" = 0 ] || { echo "Ejecutá este instalador con sudo."; exit 1; }
[ -f "$SRC_ROOT/run.py" ] || { echo "No encuentro run.py en $SRC_ROOT"; exit 1; }

echo "[1/5] Instalando dependencias del sistema..."
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-tk cups cups-client >/dev/null

echo "[2/5] Copiando la aplicación a $APP_DIR..."
id "$RUN_USER" >/dev/null 2>&1 || \
    useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$RUN_USER"
usermod -aG lp "$RUN_USER"

install -d -m 755 "$APP_DIR"
rm -rf "$APP_DIR/src"
cp -r "$SRC_ROOT/src" "$APP_DIR/src"
find "$APP_DIR/src" -name '__pycache__' -type d -prune -exec rm -rf {} +
install -m 644 "$SRC_ROOT/run.py" "$SRC_ROOT/requirements.txt" "$APP_DIR/"
chmod -R u=rwX,go=rX "$APP_DIR/src"

echo "[3/5] Preparando el entorno de Python..."
[ -x "$APP_DIR/venv/bin/python" ] || python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"

echo "[4/5] Configuración..."
install -d -m 750 -o root -g "$RUN_USER" "$CONF_DIR"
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
    ask AP_CLOUD_URL "Dirección del servidor (ej. https://dominio o http://192.168.1.10)" ""
    if [ -z "${AP_API_KEY:-}" ]; then
        read -r -s -p "      API Key (no se muestra al escribir): " AP_API_KEY; echo
    fi
    export AP_API_KEY
    ask AP_STORE_ID "Store ID" ""
    ask AP_POS_ID "POS ID" ""
    ask AP_AGENT_NAME "Nombre del agente" "$(hostname)"

    # Los valores viajan por variables de entorno (no por argumentos, que se ven con `ps`)
    # y los escribe la misma función que usa la app, que escapa bien el YAML.
    (umask 027; PYTHONPATH="$APP_DIR/src" "$APP_DIR/venv/bin/python" -B - "$CONF" <<'PY'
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
chown root:"$RUN_USER" "$CONF"
chmod 640 "$CONF"

echo "[5/5] Activando el servicio..."
install -m 644 "$SRC_ROOT/packaging/linux/agent-printer.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable -q "$SERVICE"
systemctl restart "$SERVICE"
sleep 3

if systemctl is-active -q "$SERVICE"; then
    echo "LISTO: Agent Printer está corriendo."
else
    echo "El servicio no quedó activo. Revisá: journalctl -u $SERVICE -n 50"
    exit 1
fi
echo "Impresoras configuradas en CUPS:"
lpstat -e 2>/dev/null || echo "  (ninguna todavía: agregala en http://localhost:631 como cola Raw)"
echo "Ver registros: journalctl -u $SERVICE -f"
