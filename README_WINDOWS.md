# Agent Printer en Windows

Datos que hay que tener a mano: [README_INSTALACION.md](README_INSTALACION.md).

## 1. Instalar la impresora (solo USB)

Instalar el driver y confirmar que aparece en **Configuración → Bluetooth y dispositivos →
Impresoras y escáneres**. Anotar el nombre exacto.

## 2. Bajar el instalador

Descargar `AgentPrinter_Setup_vX.Y.Z.exe` de
[Releases](https://github.com/ademasistemas/agent-printer/releases) (la versión más nueva
que tenga instalador de Windows).

## 3. Instalar

1. Iniciar sesión con el usuario que va a usar la caja.
2. Ejecutar el instalador como administrador. Si Windows muestra «Windows protegió su PC»,
   tocar **Más información → Ejecutar de todas formas**.
3. Completar dirección del servidor, API Key, Store ID, POS ID y nombre del agente.
4. Dejar marcado **Iniciar Agent Printer automáticamente al encender la PC**.

## 4. Probar

1. En la app, pestaña **Dashboard**: tiene que decir **CLOUD OK** y listar la impresora.
2. En el POS: tipo **USB** con el nombre exacto de la impresora, y **Probar**.
3. Reiniciar la PC y volver a probar.

## Operación

| Tarea | Cómo |
|---|---|
| Abrir la app | ícono junto al reloj → **Abrir** |
| Cambiar la configuración | pestaña **Configuración** (detener el agente antes de guardar) |
| Registros | `%APPDATA%\AgentPrinter\logs\agent_printer.log` |
| Actualizar | ejecutar el instalador nuevo (conserva la configuración) |
| Desinstalar | **Configuración → Aplicaciones → Agent Printer** |
