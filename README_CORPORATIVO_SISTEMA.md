# Agent Printer — Resumen Corporativo del Sistema

## 1) ¿Qué es Agent Printer?

`Agent Printer` es un agente local para Windows que conecta las aplicaciones de negocio en la nube (por ejemplo, Adestock) con impresoras físicas instaladas en sucursales o cajas.

Su objetivo es garantizar impresión de tickets desde la nube hacia entornos locales sin exponer impresoras privadas directamente a Internet.

---

## 2) Problema que resuelve

En operación retail, los sistemas cloud no tienen acceso directo a:
- impresoras USB locales,
- redes privadas de sucursal,
- equipos de punto de venta detrás de firewall.

`Agent Printer` resuelve esa brecha actuando como puente seguro entre:
- **Nube:** donde se generan los tickets,
- **Local:** donde se ejecuta la impresión real.

---

## 3) Beneficios para el negocio

- **Continuidad operativa:** centraliza la generación de tickets desde la nube.
- **Escalabilidad por sucursal/caja:** cada agente se vincula por `store_id` y `pos_id`.
- **Trazabilidad:** cada impresión tiene estado (`QUEUED`, `PRINTING`, `SUCCESS`, `FAILED`).
- **Menor fricción de soporte:** instalación estandarizada mediante instalador Windows.
- **Seguridad operativa:** autenticación por `api_key` y comunicación HTTPS.

---

## 4) Flujo funcional de alto nivel

1. La aplicación cloud encola un ticket de impresión.
2. El agente local consulta periódicamente nuevos trabajos.
3. Si encuentra uno, lo procesa en impresora USB o LAN.
4. Reporta resultado al backend (`SUCCESS`/`FAILED`).
5. El backend decide reintentos o cierre del evento.

---

## 5) Alcance funcional

- Impresión de tickets en formato ESC/POS (base64).
- Soporte de impresoras:
  - USB por nombre de impresora Windows.
  - LAN por IP/puerto (ej. `9100`).
- Heartbeat de salud del agente.
- Integración multi-sucursal y multi-caja.

---

## 6) Modelo de adopción recomendado

- **Fase 1:** piloto en 1 sucursal y 1 caja.
- **Fase 2:** expansión controlada por región.
- **Fase 3:** estandarización corporativa y monitoreo.

Indicadores sugeridos:
- tasa de `SUCCESS` por sucursal,
- tiempo medio desde encolado a impresión,
- tasa de reintentos por impresora.

---

## 7) Gobierno y responsabilidades

- **Producto / Negocio:** define eventos que generan tickets.
- **Backend Cloud:** administra cola, autenticación y estados.
- **Infraestructura / Soporte:** despliegue, conectividad y continuidad.
- **Operación local:** validación de impresoras y pruebas de caja.

---

## 8) Riesgos operativos y mitigación

- **Conectividad intermitente:** reintentos y lease de jobs.
- **Configuración incorrecta de impresora:** pruebas de diagnóstico USB/LAN.
- **Errores de autenticación:** rotación y control de `api_key`.
- **Doble impresión:** uso de `idempotency_key` en backend.

---

## 9) Documentos relacionados

- Infraestructura y despliegue: `README_INFRAESTRUCTURA.md`
- Guía técnica y operativa: `README_DOCUMENTACION_TECNICA.md`
- Build y release: `README_BUILD_RELEASE_AGENT_PRINTER.md`
- Instalación paso a paso: `README_PASO_A_PASO_INSTALACION.md`
