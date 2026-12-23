# Agent Printer en macOS

Disponible desde la versión **1.2.0** (ver [CHANGELOG.md](CHANGELOG.md)).

En Mac el agente corre sin ventana: arranca solo al iniciar sesión y usa la misma cola
y el mismo protocolo que en Windows y Linux. Requiere Python 3.9 o más nuevo.

## 1. Agregar la impresora (solo USB)

Conectar la impresora y, en la Terminal, ver cómo la detecta la Mac:

```bash
lpinfo -v | grep usb
```

Crear la cola en modo **raw**, con nombre sin espacios, pegando la dirección `usb://…`
que mostró el comando anterior:

```bash
sudo lpadmin -p TICKET -E -v "usb://..." -m raw
```

El aviso de que las colas raw están obsoletas se puede ignorar. Una impresora de red
(puerto 9100) no necesita este paso.

## 2. Datos de la caja

En el POS: **Configuración → Impresora de tickets → Agente de impresión de esta caja**.
Se necesitan la dirección del servidor, la clave, el Store ID y el POS ID.

## 3. Instalar

Descomprimir el paquete, abrir la Terminal en la carpeta y ejecutar **sin sudo**:

```bash
bash packaging/macos/install.sh
```

## 4. Configurar la impresora en el POS

Tipo **USB** y, como nombre, el de la cola (`TICKET`). Tocar **Probar**.

## Operación

La carpeta de instalación es `~/Library/Application Support/AgentPrinter`.

| Tarea | Comando |
|---|---|
| Estado | `launchctl print gui/$(id -u)/com.ademasistemas.agentprinter \| grep state` |
| Registros en vivo | `tail -f ~/Library/Application\ Support/AgentPrinter/logs/agent_printer.log` |
| Cambiar la configuración | editar `config.yaml` y `launchctl kickstart -k gui/$(id -u)/com.ademasistemas.agentprinter` |
| Probar la impresora sin el servidor | en la carpeta de instalación: `venv/bin/python run.py --mode test-usb --usb-printer TICKET` |
| Actualizar | ejecutar `install.sh` de la versión nueva (conserva la configuración) |
| Desinstalar | `bash packaging/macos/uninstall.sh` (`--purge` borra también la configuración) |

## Generar el paquete para distribuir

```bash
git archive --format=tar.gz --prefix=agent-printer/ -o agent-printer-mac.tar.gz HEAD run.py requirements.txt src packaging/macos README_MAC.md CHANGELOG.md
```

## Limitaciones

- No hay ventana ni ícono en la barra de menú.
- El agente arranca al iniciar sesión, no antes: en una PC de caja conviene activar el
  inicio de sesión automático.
- Mientras corre, la Mac no entra en reposo por inactividad. Cerrar la tapa de una
  notebook sí la suspende.
- «Impresión correcta» significa que CUPS aceptó el trabajo.
