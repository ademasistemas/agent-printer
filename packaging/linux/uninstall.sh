#!/usr/bin/env bash
# Quita el servicio y la aplicación. Con --purge borra también la configuración y los registros.
#
#   sudo ./packaging/linux/uninstall.sh [--purge]
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "Ejecutá este script con sudo."; exit 1; }

systemctl disable --now agent-printer 2>/dev/null || true
rm -f /etc/systemd/system/agent-printer.service
systemctl daemon-reload
rm -rf /opt/agent-printer

if [ "${1:-}" = "--purge" ]; then
    rm -rf /etc/agent-printer /var/lib/agent-printer
    userdel agentprinter 2>/dev/null || true
    echo "Agent Printer desinstalado, con su configuración."
else
    echo "Agent Printer desinstalado. La configuración quedó en /etc/agent-printer."
fi
