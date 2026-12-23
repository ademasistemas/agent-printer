# Agent Printer — Guía Técnica (Agente Local + Backend Cloud)

Este documento define:
1. la funcionalidad del agente local `agent_printer`,
2. el contrato técnico que debe implementar el backend cloud para que el agente se conecte y opere correctamente.

La idea es que este README sea suficiente para implementar la integración end-to-end.

**Versión actual: 1.2.0** (Windows, Linux y macOS). Cambios por versión: [CHANGELOG.md](CHANGELOG.md).

## Mapa de documentación

- Resumen ejecutivo/corporativo: `README_CORPORATIVO_SISTEMA.md`
- Infraestructura y operación de plataforma: `README_INFRAESTRUCTURA.md`
- Documentación técnica y operativa: `README_DOCUMENTACION_TECNICA.md`
- Build y release: `README_BUILD_RELEASE_AGENT_PRINTER.md`
- Instalación paso a paso: `README_PASO_A_PASO_INSTALACION.md`
- Linux (instalación como servicio): `README_LINUX.md`
- macOS: `README_MAC.md`
- Windows: `README_WINDOWS.md`
- **Guía de instalación por sistema (empezar acá): `README_INSTALACION.md`**

---

## 1) Qué resuelve `agent_printer`

`agent_printer` corre en Windows, Linux o macOS dentro del local/sucursal y actúa como puente entre:
- **backend cloud** (cola de trabajos de impresión),
- **impresoras locales** (USB o LAN privada).

Esto evita que el servidor cloud tenga que acceder directamente a IPs privadas o dispositivos USB del cliente.

---

## 2) Arquitectura funcional

1. El backend cloud encola un `print_job` para una caja (`store_id + pos_id`).
2. El agente local hace polling periódico a `/jobs/next`.
3. Si hay trabajo:
   - hace ACK de inicio (`/jobs/{id}/start`),
   - imprime según `printer_target` (USB o LAN),
   - reporta resultado (`/jobs/{id}/result`).
4. El backend marca `SUCCESS` o `FAILED` y decide reintento.

---

## 3) Estructura del proyecto

```text
agent_printer/
  src/agent_printer/
    api_client.py
    cli.py
    config.py
    logging_setup.py
    models.py
    platforms/          # lo propio de cada sistema (windows.py, linux.py)
    printer_backends.py
    ui.py
    worker.py
  scripts/
    uninstall_agent_task.ps1
  config.example.yaml
  requirements.txt
  run.py
  agent_printer.spec
  agent_printer_installer.nsi
```

---

## 4) Configuración del agente

Archivo: `config.yaml`.

Ejemplo:
```yaml
cloud_base_url: "https://tu-dominio.com"
api_key: "TOKEN_DEL_AGENTE"
store_id: "store-001"
pos_id: "caja-01"
agent_name: "PC-CAJA-01"
poll_interval_ms: 2000
heartbeat_interval_sec: 15
request_timeout_sec: 15
max_payload_bytes: 262144
verify_ssl: true
log_level: "INFO"
```

Campos obligatorios:
- `cloud_base_url`
- `api_key`
- `store_id`
- `pos_id`
- `agent_name`

---

## 5) Contrato HTTP que espera el agente

## 5.1 Seguridad
- Header requerido en todas las llamadas:
  - `Authorization: Bearer <api_key>`
  - `Content-Type: application/json`
- TLS/HTTPS recomendado en producción.

## 5.2 Endpoints obligatorios

### A) Heartbeat
`POST /agents/heartbeat`

Request (exacto):
```json
{
  "store_id": "store-001",
  "pos_id": "caja-01",
  "agent_name": "PC-CAJA-01",
  "health": { "worker_ok": true }
}
```

Respuesta esperada:
- HTTP 2xx (cuerpo libre).

### B) Obtener siguiente trabajo
`POST /jobs/next`

Request:
```json
{
  "store_id": "store-001",
  "pos_id": "caja-01",
  "agent_name": "PC-CAJA-01"
}
```

Response sin trabajo:
```json
{ "job": null }
```

Response con trabajo:
```json
{
  "job": {
    "id": "job-uuid",
    "type": "TICKET_SALE",
    "payload_format": "ESCPOS_BASE64",
    "payload": "<base64-bytes-escpos>",
    "printer_target": {
      "mode": "USB",
      "windows_printer_name": "EPSON TM-T20III"
    },
    "lease_until": "2026-02-12T15:34:00Z",
    "idempotency_key": "sale-10293-print-1"
  }
}
```

`printer_target` soportado:

USB:
```json
{
  "mode": "USB",
  "windows_printer_name": "EPSON TM-T20III"
}
```

LAN:
```json
{
  "mode": "LAN",
  "ip": "192.168.1.120",
  "port": 9100,
  "connect_timeout_ms": 5000
}
```

### C) ACK inicio
`POST /jobs/{job_id}/start`

Request:
```json
{
  "agent_name": "PC-CAJA-01",
  "started_at": "2026-02-12T15:33:45.000000+00:00"
}
```

Respuesta esperada: HTTP 2xx.

### D) Resultado
`POST /jobs/{job_id}/result`

SUCCESS:
```json
{
  "agent_name": "PC-CAJA-01",
  "status": "SUCCESS",
  "error_code": null,
  "error_message": null,
  "retryable": null,
  "meta": { "bytes_sent": 1842 },
  "finished_at": "2026-02-12T15:33:46.000000+00:00"
}
```

FAILED:
```json
{
  "agent_name": "PC-CAJA-01",
  "status": "FAILED",
  "error_code": "PRINT_EXCEPTION",
  "error_message": "Timeout al conectar 192.168.1.120:9100",
  "retryable": true,
  "meta": { "bytes_sent": null },
  "finished_at": "2026-02-12T15:33:50.000000+00:00"
}
```

---

## 6) Cómo debe preparar el backend cloud

## 6.1 Modelo mínimo recomendado

Tabla `print_jobs`:
- `id` (uuid/string)
- `store_id` (string)
- `pos_id` (string)
- `type` (string)
- `payload_format` (`ESCPOS_BASE64`)
- `payload` (text)
- `printer_target` (json)
- `status` (`QUEUED|LEASED|PRINTING|SUCCESS|FAILED|DEAD_LETTER`)
- `attempts` (int)
- `max_attempts` (int)
- `lease_until` (timestamp nullable)
- `idempotency_key` (unique)
- `last_error` (text)
- timestamps

Tabla `agents`:
- `agent_name`
- `store_id`
- `pos_id`
- `last_seen_at`
- `status`

## 6.2 Lógica de cola recomendada
1. Al crear trabajo: `status=QUEUED`, `attempts=0`.
2. En `/jobs/next`:
   - filtrar por `store_id + pos_id`,
   - tomar primer `QUEUED` elegible,
   - marcar `LEASED` + set `lease_until` (ej. `now + 30s`),
   - devolver job.
3. En `/jobs/{id}/start`: marcar `PRINTING`.
4. En `/jobs/{id}/result`:
   - `SUCCESS` -> terminal,
   - `FAILED` -> incrementar intentos y:
     - si `attempts < max_attempts` => volver a `QUEUED`,
     - si no => `DEAD_LETTER`.
5. Job `LEASED` vencido (`lease_until < now`) puede reencolarse.

## 6.3 Validaciones backend críticas
- Rechazar payload > límite permitido (alinear con `max_payload_bytes`).
- Validar schema de `printer_target` según `mode`.
- Verificar autenticación y autorización por agente/caja.
- Garantizar idempotencia por `idempotency_key` para evitar doble impresión.

---

## 7) Formato del payload de impresión

- `payload_format` soportado actualmente: `ESCPOS_BASE64`.
- `payload` debe ser bytes ESC/POS serializados en base64.
- El agente no “renderiza” ticket HTML/PDF; sólo envía bytes crudos al dispositivo.

---

## 8) Ejecución local (desarrollo)

```powershell
cd agent_printer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item config.example.yaml config.yaml
python run.py --config config.yaml --mode worker
```

`--mode` por defecto es `ui`: abrir el ejecutable sin argumentos muestra la ventana. Para el worker sin interfaz hay que pasar `--mode worker` explícitamente.

Modos útiles:
- setup interactivo:
```powershell
python run.py --mode setup --config config.yaml
```
- dashboard UI (estado del agente, impresoras, nube):
```powershell
python run.py --mode ui --config config.yaml
```
- la UI incluye panel de configuración editable (API key, cloud URL, store/pos, timeouts, SSL, etc.)
- test USB:
```powershell
python run.py --mode test-usb --usb-printer "EPSON TM-T20III"
```
- test LAN:
```powershell
python run.py --mode test-lan --lan-ip 192.168.1.120 --lan-port 9100
```

---

## 9) Empaquetado y distribución

## 9.1 Build release (recomendado)
```powershell
cd agent_printer
.\.venv\Scripts\Activate.ps1
.\scripts\build_release.ps1 -Bump 3
```

Salida:
- `dist\agent_printer\agent_printer.exe`
- `AgentPrinter_Setup_<nueva_version>.exe`

Opciones de versionado:
- `-Bump 1` (major)
- `-Bump 2` (minor)
- `-Bump 3` (patch)
- También soporta `--1`, `--2`, `--3` como atajos.

Atajos directos:
- `./scripts/release_patch.ps1`
- `./scripts/release_minor.ps1`
- `./scripts/release_major.ps1`

## 9.2 Build manual (PyInstaller + NSIS)
Si necesitás ejecutar pasos por separado:

```powershell
pyinstaller --clean --noconfirm agent_printer.spec
makensis agent_printer_installer.nsi
```

Salida:
- `AgentPrinter_Setup_<version>.exe`

El instalador:
- copia binarios,
- pide URL/API key/store/pos/agent,
- guarda config en `%APPDATA%\AgentPrinter\config.yaml`,
- ofrece registrar el inicio automático con Windows (clave `Run` de `HKCU`, marcado por defecto),
- elimina la tarea programada `AgentPrinter` de versiones anteriores.

El inicio automático se puede activar/desactivar luego desde la UI (pestaña Configuración → "Iniciar con Windows"). El tilde se aplica al instante, sin necesidad de presionar "Guardar configuración". Al activarlo también se activa `auto_start_worker`, porque de lo contrario al encender la PC solo se abriría el ícono en la bandeja sin conectar con el cloud.

Al iniciar sesión, el agente arranca minimizado en la bandeja del sistema (`--mode ui --minimized`) y el worker se inicia solo si la config está completa (`auto_start_worker: true`).

Notas del inicio automático:
- La entrada de registro guarda rutas absolutas de ejecutable y de `--config`: Windows ejecuta las entradas de `Run` con el directorio actual en `C:\Windows\system32`.
- El instalador escribe la entrada en el `HKCU` del usuario que aceptó el UAC. Si se instala con una cuenta de administrador distinta a la que opera la caja, activar el inicio automático desde la UI con el usuario correcto.
- La app se lanza sin elevación (también desde el instalador). No hace falta "ejecutar como administrador".

---

## 10) Logs y observabilidad

Archivo de log:
- `%APPDATA%\AgentPrinter\logs\agent_printer.log` (rota a los 2 MB, conserva 3 archivos previos)

En modo `--mode ui`, también se registran eventos de interfaz, incluyendo:
- inicio/cierre de dashboard,
- iniciar/detener worker,
- click en **Actualizar impresoras** con detalle de impresoras detectadas o error.

Recomendado en backend:
- log por `job_id`, `idempotency_key`, `store_id`, `pos_id`, `agent_name`,
- métrica de éxito/error y latencia,
- dashboard de jobs `DEAD_LETTER`.

---

## 11) Troubleshooting rápido

1. **401/403 en API**
   - validar `api_key`, formato `Bearer`, permisos.

2. **No llegan trabajos**
   - revisar filtro `store_id + pos_id` en backend,
   - verificar estado del job (`QUEUED` vs `LEASED/DEAD_LETTER`).

3. **USB no imprime**
   - confirmar nombre exacto de impresora en Windows,
   - probar `--mode test-usb`.

4. **LAN no imprime**
   - probar conectividad IP/puerto 9100,
   - verificar firewall local.

5. **Doble impresión**
   - implementar y respetar `idempotency_key` en backend,
   - controlar lease expirado correctamente.

---

## 12) Checklist de backend “listo para conectar”

- [ ] Implementados endpoints `heartbeat`, `next`, `start`, `result`.
- [ ] Auth Bearer funcional.
- [ ] Cola de jobs con estados y lease.
- [ ] Payload ESC/POS base64 generado desde POS.
- [ ] Filtro estricto por `store_id + pos_id`.
- [ ] Reintentos y dead-letter definidos.
- [ ] Logging trazable por `job_id`.

Con esto, `agent_printer` queda operativo contra cloud en producción.
