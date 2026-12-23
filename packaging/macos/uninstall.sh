#!/usr/bin/env bash
# Quita Agent Printer. Con --purge borra también la configuración y los registros.
#
#   bash packaging/macos/uninstall.sh [--purge]
set -euo pipefail

LABEL=com.ademasistemas.agentprinter
APP_DIR="$HOME/Library/Application Support/AgentPrinter"

[ "$(id -u)" != 0 ] || { echo "Ejecutalo SIN sudo."; exit 1; }

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"

if [ "${1:-}" = "--purge" ]; then
    rm -rf "$APP_DIR"
    echo "Agent Printer desinstalado, con su configuración."
else
    rm -rf "$APP_DIR/src" "$APP_DIR/venv" "$APP_DIR/run.py" "$APP_DIR/requirements.txt"
    echo "Agent Printer desinstalado. La configuración quedó en $APP_DIR."
fi
