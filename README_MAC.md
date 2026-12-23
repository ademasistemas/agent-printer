# Agent Printer en macOS

Disponible desde la versión **1.2.0** (ver [CHANGELOG.md](CHANGELOG.md)). Corre en segundo
plano, sin ventana: arranca solo al iniciar sesión.

Datos que hay que tener a mano: [README_INSTALACION.md](README_INSTALACION.md).

## 1. Instalar Python (una sola vez)

Hace falta Python 3.9 o más nuevo. Bajar de
[python.org](https://www.python.org/downloads/macos/) el **macOS 64-bit universal2
installer** de Python 3.13 e instalarlo.

## 2. Bajar el agente

Descargar <https://github.com/ademasistemas/agent-printer/archive/refs/heads/main.zip> y
descomprimirlo (queda en Descargas, carpeta `agent-printer-main`).

> Mientras la 1.2.0 no esté en `main`, usar
> <https://github.com/ademasistemas/agent-printer/archive/refs/heads/mac.zip>
> (carpeta `agent-printer-mac`).

## 3. Impresora (solo USB)

**Si la impresora ya imprime desde la Mac, no hay que agregarla.** Ver su nombre y usar
ese mismo en el POS (saltear el resto de este paso):

```bash
lpstat -e
```

Si no aparece en esa lista, agregarla. Abrir **Terminal** y ver cómo la detecta la Mac:

```bash
sudo lpinfo -v | grep usb
```

Crear la cola en modo **raw**, pegando la dirección `usb://…` que mostró el comando:

```bash
sudo lpadmin -p TICKET -E -v "usb://..." -m raw
```

El aviso de que las colas raw están obsoletas se puede ignorar.

## 4. Instalar

En la Terminal, **sin sudo**:

```bash
cd ~/Downloads/agent-printer-main
bash packaging/macos/install.sh
```

Pide los datos de la caja (la clave no se ve al escribirla). Al final tiene que decir
**LISTO: Agent Printer está corriendo**.

## 5. Probar

En el POS: tipo **USB**, como nombre el que muestra `lpstat -e` (por ejemplo `TICKET`), y **Probar**.

## 6. Dejarlo fijo

- Activar el inicio de sesión automático (**Usuarios y grupos → Opciones de inicio**). Con
  FileVault activado esa opción no está disponible.
- Dejar la Mac con cargador y la tapa abierta: cerrada se suspende y no imprime.
- Reiniciar y volver a probar.

## Operación

La carpeta de instalación es `~/Library/Application Support/AgentPrinter`.

| Tarea | Comando |
|---|---|
| Estado | `launchctl print gui/$(id -u)/com.ademasistemas.agentprinter \| grep state` |
| Últimos registros | `tail -n 40 ~/Library/Application\ Support/AgentPrinter/logs/agent_printer.log` |
| Cambiar la configuración | editar `config.yaml` y `launchctl kickstart -k gui/$(id -u)/com.ademasistemas.agentprinter` |
| Probar la impresora sin el servidor | en la carpeta de instalación: `venv/bin/python run.py --mode test-usb --usb-printer TICKET` |
| Actualizar | ejecutar `install.sh` de la versión nueva (conserva la configuración) |
| Desinstalar | `bash packaging/macos/uninstall.sh` (`--purge` borra también la configuración) |

## Limitaciones

- No hay ventana ni ícono en la barra de menú.
- El agente arranca al iniciar sesión, no antes.
- Mientras corre, la Mac no entra en reposo por inactividad.
- «Impresión correcta» significa que CUPS aceptó el trabajo.

## Generar el paquete para distribuir

```bash
git archive --format=tar.gz --prefix=agent-printer/ -o agent-printer-mac.tar.gz HEAD run.py requirements.txt src packaging/macos README_MAC.md CHANGELOG.md
```
