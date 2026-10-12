# Guía Paso a Paso — Instalar Agent Printer, vincular con nube y probar

Este documento explica, de forma operativa, cómo:
1. preparar el backend cloud,
2. generar release de Windows,
3. instalar el agente local,
4. validar impresión end-to-end.

---

## 0) Requisitos previos

### En servidor cloud (backend)
- Proyecto Django corriendo con módulo `print_queue` integrado.
- Acceso para ejecutar `migrate` y editar variables de entorno.
- HTTPS disponible (recomendado en producción).

### En PC del local (donde imprime)
- Windows 10/11.
- Impresora instalada:
  - USB (nombre visible en Windows), o
  - LAN (IP y puerto, normalmente `9100`).
- Permiso para instalar software como administrador.

---

## 1) Preparar backend cloud

### 1.1 Aplicar migraciones

```powershell
python manage.py migrate
```

### 1.2 Configurar API key de agentes

```env
PRINT_QUEUE_API_KEY=TU_CLAVE_SEGURA_SUPER_LARGA
PRINT_QUEUE_LEASE_SECONDS=30
```

Luego reiniciar la aplicación web.

### 1.3 Confirmar endpoints activos
Base esperada:

`https://TU_DOMINIO`

Endpoints:
- `POST /agents/heartbeat`
- `POST /jobs/next`
- `POST /jobs/{job_id}/start`
- `POST /jobs/{job_id}/result`

---

## 2) Generar release de Windows (EXE + installer + hash)

Desde este repo:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2.1 Release inicial 1.0.0

```powershell
.\scripts\build_release.ps1 -Version 1.0.0
```

### 2.2 Siguientes releases

```powershell
.\scripts\release_patch.ps1   # x.y.z -> x.y.(z+1)
.\scripts\release_minor.ps1   # x.y.z -> x.(y+1).0
.\scripts\release_major.ps1   # x.y.z -> (x+1).0.0
```

También podés usar:

```powershell
.\scripts\build_release.ps1 -Bump 1|2|3
```

### 2.3 Artefactos generados
- `dist\agent_printer\agent_printer.exe` (sin consola visible)
- `AgentPrinter_Setup_vX.Y.Z.exe`
- `AgentPrinter_Setup_vX.Y.Z.exe.sha256`
- `exe\X.Y.Z\` con instalador + hash

---

## 3) Instalar agente en PC del local

1. Copiar o descargar `AgentPrinter_Setup_vX.Y.Z.exe`.
2. Ejecutar como administrador.
3. Completar formulario del instalador:
  - **Cloud URL**: `https://TU_DOMINIO`
   - **API Key**: `PRINT_QUEUE_API_KEY`
   - **Store ID**: ej. `store-001`
   - **POS ID**: ej. `caja-01`
   - **Agent Name**: ej. `PC-CAJA-01`

El instalador:
- copia binarios en `C:\Program Files\AgentPrinter\`
- guarda config en `%APPDATA%\AgentPrinter\config.yaml`
- crea logs en `%APPDATA%\AgentPrinter\logs\`
- al final ofrece **"Iniciar Agent Printer automáticamente al encender la PC"** (marcado por defecto): registra el agente en el inicio de Windows del usuario (clave `Run` de `HKCU`) y elimina la tarea programada de versiones anteriores.

El inicio automático también puede activarse o desactivarse en cualquier momento desde la app: pestaña **Configuración → "Iniciar con Windows (al encender la PC)"** y luego **Guardar configuración**.

Al encender la PC, el agente arranca minimizado en la bandeja del sistema (ícono junto al reloj) y comienza a procesar trabajos automáticamente.

---

## 4) Verificar agente activo

### 4.1 Revisar inicio automático

```powershell
Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name AgentPrinter
```

### 4.2 Revisar logs locales

`%APPDATA%\AgentPrinter\logs\agent_printer.log`

Buscar mensajes de:
- inicio del worker,
- heartbeat,
- polling de jobs.

---

## 5) Probar conectividad API desde la PC local

Validar que `cloud_base_url` responde y que la API key es válida.

Si falla (401/403/timeout), corregir:
- URL
- token
- firewall/proxy corporativo

---

## 6) Crear job de prueba en backend cloud

```powershell
python manage.py shell
```

```python
from print_queue.models import PrintJob
import base64

payload = base64.b64encode(b"\x1b@\x1ba\x01TEST PRINT QUEUE\n\n\n\x1dV\x41\x00").decode("ascii")

PrintJob.objects.create(
    store_id="store-001",
    pos_id="caja-01",
    type="TICKET_SALE",
    payload_format="ESCPOS_BASE64",
    payload=payload,
    printer_target={
        "mode": "LAN",  # o "USB"
        "ip": "192.168.1.120",
        "port": 9100,
        # para USB usar: {"mode":"USB","windows_printer_name":"EPSON TM-T20III"}
    },
    idempotency_key="manual-test-001"
)
```

---

## 7) Verificar flujo completo

Esperado en pocos segundos:
1. `QUEUED` -> `LEASED` -> `PRINTING` -> `SUCCESS`
2. ticket impreso en la impresora del local

```powershell
python manage.py shell
```

```python
from print_queue.models import PrintJob
PrintJob.objects.filter(idempotency_key="manual-test-001").values("status","attempts","last_error","printed_at").first()
```

---

## 8) Pruebas directas del agente (diagnóstico local)

### USB
```powershell
cd "C:\Program Files\AgentPrinter"
.\agent_printer.exe --mode test-usb --usb-printer "EPSON TM-T20III"
```

### LAN
```powershell
cd "C:\Program Files\AgentPrinter"
.\agent_printer.exe --mode test-lan --lan-ip 192.168.1.120 --lan-port 9100
```

### UI local (opcional)
```powershell
cd "C:\Program Files\AgentPrinter"
.\agent_printer.exe --mode ui --config "$env:APPDATA\AgentPrinter\config.yaml"
```

---

## 9) Problemas comunes

### 9.1 No imprime y job queda en `FAILED`
- Revisar `last_error` en `PrintJob`.
- Validar IP/puerto o nombre exacto de impresora USB.

### 9.2 Job no se consume (queda `QUEUED`)
- `store_id` o `pos_id` no coincide con el agente.
- Agente no está corriendo.
- API key inválida.

### 9.3 Error 401/403
- `PRINT_QUEUE_API_KEY` cloud no coincide con `api_key` del agente.

### 9.4 Doble impresión
- Usar `idempotency_key` único por evento de negocio.

---

## 10) Checklist final de producción

- [ ] Backend con `migrate` aplicado.
- [ ] `PRINT_QUEUE_API_KEY` segura y no default.
- [ ] Endpoints `/api/print/v1/*` accesibles por HTTPS.
- [ ] Agente instalado y tarea `AgentPrinter` activa.
- [ ] `store_id` y `pos_id` correctos por sucursal/caja.
- [ ] Job de prueba imprime y termina en `SUCCESS`.
- [ ] Hash `.sha256` publicado junto al instalador.

Con esto queda operativa la integración local de impresión con backend cloud.
