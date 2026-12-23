# Agent Printer en Linux (Ubuntu / Xubuntu)

Disponible desde la versión **1.1.0** (ver [CHANGELOG.md](CHANGELOG.md)).

En Linux el agente corre sin ventana, como servicio del sistema: arranca solo al
encender la PC, sin que nadie inicie sesión. Usa la misma cola y el mismo protocolo
que en Windows.

Datos que hay que tener a mano: [README_INSTALACION.md](README_INSTALACION.md).

## 1. Bajar el agente

```bash
cd ~/Descargas
wget -O agent-printer.tar.gz https://github.com/ademasistemas/agent-printer/archive/refs/heads/main.tar.gz
tar -xzf agent-printer.tar.gz && cd agent-printer-main
```

## 2. Agregar la impresora (solo USB)

```bash
sudo apt install -y cups cups-client
sudo lpinfo -v | grep usb
sudo lpadmin -p TICKET -E -v "usb://..." -m raw
```

En el último comando, pegar la dirección `usb://…` que mostró el anterior. Una impresora
de red (puerto 9100) no necesita este paso.

## 3. Instalar

```bash
sudo ./packaging/linux/install.sh
```

Pide los datos de la caja solo la primera vez. Al final tiene que decir
**LISTO: Agent Printer está corriendo**.

## 4. Probar

En el POS: tipo **USB**, nombre `TICKET`, y **Probar**. Reiniciar la PC y volver a probar.

## Operación

| Tarea | Comando |
|---|---|
| Estado | `systemctl status agent-printer` |
| Registros en vivo | `journalctl -u agent-printer -f` |
| Cambiar la configuración | `sudo nano /etc/agent-printer/config.yaml` y `sudo systemctl restart agent-printer` |
| Probar la impresora sin el servidor | `/opt/agent-printer/venv/bin/python /opt/agent-printer/run.py --mode test-usb --usb-printer TICKET` |
| Actualizar | bajar la versión nueva y volver a ejecutar `install.sh` (conserva la configuración) |
| Desinstalar | `sudo ./packaging/linux/uninstall.sh` (`--purge` borra también la configuración) |

## Generar el paquete para distribuir

Desde el repositorio, con los cambios ya commiteados:

```bash
git archive --format=tar.gz --prefix=agent-printer/ -o agent-printer-linux.tar.gz HEAD run.py requirements.txt src packaging/linux README_LINUX.md CHANGELOG.md
```

En la PC de destino:

```bash
tar -xzf agent-printer-linux.tar.gz && cd agent-printer && sudo ./packaging/linux/install.sh
```

## Limitaciones

- La ventana (dashboard) y el ícono de la bandeja no están soportados en Linux todavía.
- «Impresión correcta» significa que CUPS aceptó el trabajo: si la impresora está apagada,
  queda en la cola de CUPS y sale al encenderla.
- No hay que abrir la ventana mientras corre el servicio: habría dos agentes en la misma caja.
