# Historial de versiones — Agent Printer

La versión del proyecto está en `src/agent_printer/__init__.py` (`__version__`) y es la
misma para Windows y Linux. Para ver la que tiene una instalación:

- **Windows:** menú del ícono junto al reloj («Versión x.y.z»).
- **Linux:** `/opt/agent-printer/venv/bin/python /opt/agent-printer/run.py --version`
  (también queda en el registro al arrancar el servicio).

## 1.2.0 — 2026-12-23

- Soporte para macOS: impresión por CUPS y arranque automático con LaunchAgent.
  Instalación con `bash packaging/macos/install.sh` (ver `README_MAC.md`).
- En Windows y Linux no cambia el funcionamiento.

## 1.1.0 — 2026-11-25

- Soporte para Linux (Ubuntu / Xubuntu): impresión por CUPS y servicio de systemd.
  Instalación con `sudo ./packaging/linux/install.sh` (ver `README_LINUX.md`).
- El código que depende del sistema operativo está en `src/agent_printer/platforms/`.
- Nuevo parámetro `--version`; el agente anota su versión en el registro al arrancar.
- En Windows no cambia el funcionamiento ni el protocolo con el servidor.

## 1.0.8 — 2026-10-30

- Los botones «Guardar configuración» y «Recargar desde archivo» pasaron arriba, para que
  se vean en pantallas chicas o con escalado alto.

## 1.0.7 — 2026-10-12

- Inicio automático al encender la PC.

## 1.0.5 — 2026-03-20

- Primera versión publicada en este repositorio.

> **Nota sobre los tags viejos:** los tags `1.0.5`, `1.0.7` y `1.0.8` apuntan a un commit
> anterior al de su versión (por ejemplo, el tag `1.0.8` está sobre el commit
> «version 1.0.7»). Los instaladores adjuntos a cada release son la referencia. Desde la
> 1.1.0, el tag se crea sobre el commit de la versión.

## Cómo publicar una versión

1. Anotar los cambios en este archivo.
2. `.\scripts\build_release.ps1 -Bump 3` (parche; `-Bump 2` para funciones nuevas). Actualiza
   la versión y genera el instalador de Windows con su `.sha256`.
3. Commit y push a `main`.
4. Generar el paquete de Linux (comando en `README_LINUX.md`).
5. Crear el tag `x.y.z` sobre ese commit y la release en GitHub con el `.exe`, su
   `.sha256` y el paquete de Linux.
