# Agent Printer — Guía de Infraestructura

## 1) Objetivo

Este documento define los lineamientos de infraestructura para desplegar y operar `Agent Printer` de forma segura, estable y escalable.

---

## 2) Arquitectura base

Componentes:
- **Backend Cloud**: expone endpoints de cola de impresión.
- **Agente Local Windows**: ejecuta polling, impresión y reporte de estado.
- **Impresora Local**: conectada por USB o LAN privada.

Canal de integración:
- Tráfico saliente desde la PC local hacia el backend cloud por HTTPS.
- No se requiere conexión entrante desde cloud hacia la sucursal.

---

## 3) Requisitos de red

### 3.1 Conectividad de salida (sucursal -> cloud)
- Permitir HTTPS (`443`) al dominio configurado en `cloud_base_url`.
- Si hay proxy corporativo, autorizar proceso y dominio del agente.

### 3.2 Conectividad local a impresora
- **USB**: impresora instalada y visible en Windows.
- **LAN**: ruta desde PC a IP de impresora y puerto (habitual `9100`).

### 3.3 DNS y certificados
- Resolución DNS estable del dominio cloud.
- Certificado TLS válido en producción.

---

## 4) Endpoints backend requeridos

El backend debe exponer:
- `POST /agents/heartbeat`
- `POST /jobs/next`
- `POST /jobs/{job_id}/start`
- `POST /jobs/{job_id}/result`

Autenticación:
- Header `Authorization: Bearer <api_key>`.

---

## 5) Diseño de despliegue en Windows

Instalación estándar:
- Binarios en `C:\Program Files\AgentPrinter\`.
- Configuración en `%APPDATA%\AgentPrinter\config.yaml`.
- Logs en `%APPDATA%\AgentPrinter\logs\`.
- Ejecución continua vía inicio automático por usuario (clave `Run` de `HKCU`, agente minimizado en bandeja del sistema).

Buenas prácticas:
- Ejecutar con cuenta de servicio o usuario restringido cuando aplique.
- Evitar privilegios administrativos permanentes para runtime.
- Mantener antivirus/EDR con exclusiones mínimas y justificadas.

---

## 6) Configuración mínima por sucursal/caja

Campos críticos de `config.yaml`:
- `cloud_base_url` (dominio base; el agente normaliza la ruta API internamente).
- `api_key`
- `store_id`
- `pos_id`
- `agent_name`

Parámetros operativos recomendados:
- `poll_interval_ms`: 2000
- `heartbeat_interval_sec`: 15
- `request_timeout_sec`: 15
- `verify_ssl`: `true`

---

## 7) Seguridad

- Usar `api_key` única por entorno (idealmente por grupo de agentes).
- Rotar claves periódicamente y ante incidentes.
- No exponer claves en repositorios o scripts compartidos.
- Forzar HTTPS y validar certificados (`verify_ssl=true`).
- Monitorear intentos fallidos de autenticación (401/403).

---

## 8) Observabilidad y soporte

### 8.1 Señales mínimas
- Heartbeats por agente.
- Jobs por estado (`QUEUED`, `PRINTING`, `SUCCESS`, `FAILED`).
- Tasa de errores por sucursal/caja/impresora.

### 8.2 Logs a revisar
- Local: `%APPDATA%\AgentPrinter\logs\agent_printer.log`.
- Cloud: logs de endpoints de print queue.

### 8.3 Alertas sugeridas
- Agente sin heartbeat > 2 ciclos esperados.
- Incremento de `FAILED` sobre umbral definido.
- Cola creciente sin consumo en una sucursal.

---

## 9) Capacidad y escalamiento

- Modelo horizontal por agente: 1 agente por caja o por estación de impresión.
- El backend debe filtrar jobs por `store_id + pos_id`.
- Usar lease (`lease_until`) para evitar colisiones y reencolar jobs vencidos.
- Garantizar idempotencia con `idempotency_key`.

---

## 10) Runbook de incidentes

1. Verificar que el agente esté corriendo (ícono en bandeja del sistema) y el inicio automático registrado (`HKCU:\...\Run\AgentPrinter`).
2. Confirmar conectividad cloud (`443`) y DNS.
3. Revisar autenticación (`api_key`).
4. Validar conectividad/estado de impresora (USB/LAN).
5. Confirmar transición de estado del job en backend.

---

## 11) Gestión de releases

Proceso recomendado:
- Generar instalador versionado y hash SHA-256.
- Publicar artefactos en carpeta de release por versión.
- Despliegue gradual (piloto -> lotes -> masivo).
- Mantener plan de rollback a versión previa estable.

Scripts disponibles:
- `scripts/build_release.ps1`
- `scripts/release_patch.ps1`
- `scripts/release_minor.ps1`
- `scripts/release_major.ps1`

---

## 12) Documentos relacionados

- Resumen corporativo: `README_CORPORATIVO_SISTEMA.md`
- Documentación técnica operativa: `README_DOCUMENTACION_TECNICA.md`
- Build/release: `README_BUILD_RELEASE_AGENT_PRINTER.md`
- Instalación paso a paso: `README_PASO_A_PASO_INSTALACION.md`
