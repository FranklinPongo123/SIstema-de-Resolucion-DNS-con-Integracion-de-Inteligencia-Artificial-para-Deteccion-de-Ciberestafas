# GuardDNS DNS Gateway 2.0

El gateway DNS escucha en `127.0.0.1:5353` para pruebas o en `127.0.0.1:53` para conectarlo temporalmente al DNS de Windows.

## Flujo de decisión

1. Consulta FastAPI (`/predict`) para que la lista blanca explícita tenga precedencia.
2. FastAPI combina feeds de alta confianza, reputación externa opcional y ML.
3. Si FastAPI no responde, el gateway conserva el servicio DNS y aplica URLhaus local como respaldo.
4. Los dominios bloqueados se dirigen a `GUARDDNS_ALERT_IP` (por defecto `127.0.0.1`).

El feed local se compara por host exacto para evitar bloquear subdominios o dominios hermanos no incluidos.

## Variables principales

- `GUARDNS_DNS_HOST` (default `127.0.0.1`)
- `GUARDNS_DNS_PORT` (default `5353`)
- `GUARDDNS_UPSTREAM` (default `1.1.1.1:53,8.8.8.8:53`)
- `GUARDDNS_AI_URL` (default `http://127.0.0.1:8000`)
- `GUARDDNS_API_KEY` (debe coincidir con FastAPI)
- `GUARDNS_URLHAUS_AUTH_KEY` (opcional)
- `GUARDDNS_LOG_API_KEY` (opcional, clave de bitácora)
- `GUARDDNS_ALERT_IP` (default `127.0.0.1`)

Instalación y pruebas: `docs/INSTALACION_Y_PRUEBAS_GUARDDNS_2_0.md`.
