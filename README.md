# fuego-monitor — AshWatch Fuego

Monitor del volcán **Fuego (Guatemala)**. Cada 15 minutos (GitHub Actions) revisa por separado:

- **ASHTAM** vigentes en COCESNA (AISWEB, API pública `api/ashtam/getall`).
- **Advisory** del VAAC Washington para FUEGO.

Cuando cualquiera cambia (o el ASHTAM se cancela), avisa por **ntfy** (texto + mapa) y, si está
configurado, por **correo**. El estado solo se guarda si de verdad salió algún aviso.

El mapa y el texto evalúan: aerovías (ENR 3.1/3.2), CTR/ATZ (ENR 2.2 / AD 2.17), y los
procedimientos RNAV/RNP de MGGT (el mapa se enfoca en MGGT, el volcán y la ceniza) (15 SID, 12 STAR, 7 APP RNP AR). Comparación vertical aproximada
("vertical conflict: YES / NO / N/A"): es una alerta, no una decisión operacional.

Datos: eAIP Centroamérica NON AIRAC AMDT 61/26 (vigente 26 NOV 2026). Ver `VERIFICACION.md`.

Secretos: `NTFY_TOPIC` (obligatorio, tema propio de Fuego); `EMAIL_USER`, `EMAIL_PASSWORD`,
`EMAIL_TO` (opcionales, Gmail con contraseña de aplicación).

By Dispatch Standards - Avianca Group © 2026 — AshWatch Fuego — Version 1.1.0 (Beta)
