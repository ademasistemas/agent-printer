# Instalación de Agent Printer

| Sistema de la PC del local | Guía | Cómo corre |
|---|---|---|
| Windows 10 / 11 | [README_WINDOWS.md](README_WINDOWS.md) | ventana e ícono junto al reloj |
| Ubuntu / Xubuntu | [README_LINUX.md](README_LINUX.md) | servicio en segundo plano |
| macOS | [README_MAC.md](README_MAC.md) | en segundo plano, sin ventana |

## Antes de ir al local

Del POS, **Configuración → Impresora de tickets → Agente de impresión de esta caja**:

- Dirección del servidor
- Clave (API Key)
- Store ID
- POS ID

Además: la contraseña de administrador de la PC y la impresora conectada y encendida.

## Impresora en el POS

- **USB:** tipo USB y el nombre exacto de la impresora en esa PC.
- **Red:** tipo LAN, con la IP y el puerto (normalmente `9100`). No hace falta instalarla
  en la PC.

En los tres sistemas la prueba final es la misma: tocar **Probar** en el POS y confirmar
que sale el ticket. Reiniciar la PC y volver a probar.

La preparación del servidor y las pruebas de la cola están en
[README_PASO_A_PASO_INSTALACION.md](README_PASO_A_PASO_INSTALACION.md).
