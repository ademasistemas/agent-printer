# Agent Printer — Documentación Técnica y Operativa

## 1) Propósito

Esta guía concentra la documentación técnica para desarrollo, integración y soporte de `Agent Printer`.

Para información ejecutiva usar `README_CORPORATIVO_SISTEMA.md`.
Para lineamientos de plataforma usar `README_INFRAESTRUCTURA.md`.

---

## 2) Descripción funcional

El agente local ejecuta un ciclo continuo:
1. envía heartbeat,
2. pide el siguiente job,
3. realiza ACK de inicio,
4. imprime en backend USB o LAN,
5. reporta resultado final.

---

## 3) Estructura del código

Directorio principal:
- `src/agent_printer/`

Módulos:
- `api_client.py`: cliente HTTP para backend cloud.
- `config.py`: carga y validación de configuración.
- `models.py`: modelos/contratos del dominio.
- `printer_backends.py`: impresión USB/LAN.
- `worker.py`: loop principal de consumo y ejecución.
- `cli.py`: modos de ejecución (worker/tests/ui).
- `ui.py`: interfaz local para captura de configuración.
- `logging_setup.py`: configuración de logs.

Entrypoint:
- `run.py`

---

## 4) Configuración del agente

Archivo:
- `config.yaml` (ejemplo en `config.example.yaml`)

Campos clave:
- `cloud_base_url`
- `api_key`
- `store_id`
- `pos_id`
- `agent_name`
- `poll_interval_ms`
- `heartbeat_interval_sec`
- `request_timeout_sec`
- `verify_ssl`
- `log_level`

Nota:
- `cloud_base_url` admite dominio base; el agente normaliza internamente la ruta API requerida.

---

## 5) Contrato de integración backend

Headers requeridos:
- `Authorization: Bearer <api_key>`
- `Content-Type: application/json`

Endpoints:
- `POST /agents/heartbeat`
- `POST /jobs/next`
- `POST /jobs/{job_id}/start`
- `POST /jobs/{job_id}/result`

Estados recomendados de jobs:
- `QUEUED`, `LEASED`, `PRINTING`, `SUCCESS`, `FAILED`, `DEAD_LETTER`

Reglas importantes:
- Filtrado por `store_id + pos_id`.
- Reintentos controlados por `attempts/max_attempts`.
- Idempotencia por `idempotency_key`.

---

## 6) Ejecución en desarrollo

Preparación:
1. crear entorno virtual,
2. instalar dependencias,
3. configurar `config.yaml`.

Ejemplo en PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py --mode worker --config config.yaml
```

---

## 7) Instalación y operación en Windows

Artefacto de instalación:
- `AgentPrinter_Setup_vX.Y.Z.exe`

Post instalación:
- Inicio automático (opcional, por defecto activo): clave `Run` en `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\AgentPrinter` que lanza `agent_printer.exe --config "<ruta absoluta>" --mode ui --minimized`
- Config: `%APPDATA%\AgentPrinter\config.yaml`
- Logs: `%APPDATA%\AgentPrinter\logs\agent_printer.log` (rotativo: 2 MB × 4 archivos)

El inicio automático se administra desde la UI (`src/agent_printer/autostart.py`, pestaña Configuración) o desde el checkbox final del instalador. El tilde de la UI se aplica al instante, sin depender de "Guardar configuración".

Detalles de implementación relevantes:
- `build_autostart_command()` resuelve rutas absolutas: Windows ejecuta las entradas de `Run` con el directorio actual en `C:\Windows\system32`.
- `sync_autostart_command()` reescribe la entrada al abrir la UI si quedó desactualizada (por ejemplo tras cambiar de versión o de directorio de instalación). Solo actúa sobre el ejecutable empaquetado.
- La app se lanza siempre sin elevación. El instalador (que corre elevado) abre la app vía `explorer.exe` para no heredar el token de administrador; correrla elevada no es necesario y produce un entorno distinto al del inicio automático.
- Instancia única: mutex `Local\AgentPrinterUI` creado con `ctypes.WinDLL(..., use_last_error=True)`. Es obligatorio leer el error con `ctypes.get_last_error()`; `kernel32.GetLastError()` devuelve el valor restaurado por ctypes y nunca detecta la segunda instancia.

Scripts operativos:
- `scripts/uninstall_agent_task.ps1` (limpieza de la tarea programada usada en versiones ≤ 1.0.5)

---

## 8) Build y release

Script principal:
- `scripts/build_release.ps1 -Version X.Y.Z`

Bumps automáticos:
- `scripts/release_patch.ps1`
- `scripts/release_minor.ps1`
- `scripts/release_major.ps1`

Salida esperada:
- instalador versionado,
- hash `.sha256`,
- carpeta `exe/X.Y.Z/` con artefactos.

---

## 9) Diagnóstico y troubleshooting

### 9.1 No consume jobs
- Verificar `store_id` y `pos_id`.
- Confirmar heartbeat y autenticación API.
- Revisar conectividad al dominio cloud.

### 9.2 Job falla en impresión
- Validar `printer_target`.
- USB: nombre exacto de impresora en Windows.
- LAN: IP/puerto alcanzables desde la PC local.

### 9.3 Errores 401/403
- Revisar `api_key` en agente y backend.

### 9.4 Doble impresión
- Confirmar manejo de `idempotency_key` en backend.

---

## 10) Prueba técnica mínima (end-to-end)

1. Crear job `QUEUED` en backend.
2. Confirmar transición a `PRINTING` y luego `SUCCESS`.
3. Validar ticket físico emitido.
4. Revisar logs local/cloud sin errores críticos.

---

## 11) Referencias del proyecto

- Documento técnico principal: `README.md`
- Guía de build/release: `README_BUILD_RELEASE_AGENT_PRINTER.md`
- Guía paso a paso de instalación: `README_PASO_A_PASO_INSTALACION.md`
- Visión corporativa: `README_CORPORATIVO_SISTEMA.md`
- Infraestructura: `README_INFRAESTRUCTURA.md`
