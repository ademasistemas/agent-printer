# Agent Printer en Linux (Ubuntu / Xubuntu)

Disponible desde la versión **1.1.0** (ver [CHANGELOG.md](CHANGELOG.md)).

En Linux el agente corre sin ventana, como servicio del sistema: arranca solo al
encender la PC, sin que nadie inicie sesión. Usa la misma cola y el mismo protocolo
que en Windows.

## 1. Agregar la impresora en CUPS

Conectá la impresora y agregala en `http://localhost:631` como cola **Raw**, con un
nombre sin espacios (por ejemplo `TICKET`). Para ver las colas:

```bash
lpstat -e
```

En una impresora de red (puerto 9100) este paso no hace falta.

## 2. Tener a mano los datos de la caja

En el POS: **Configuración → Impresora de tickets → Agente de impresión de esta caja**.
Se necesitan la dirección del servidor, la clave, el Store ID y el POS ID.

## 3. Instalar

Desde la carpeta del proyecto:

```bash
sudo ./packaging/linux/install.sh
```

## 4. Configurar la impresora en el POS

Tipo **USB** y, como nombre, el de la cola de CUPS (`TICKET`). Tocá **Probar**.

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
