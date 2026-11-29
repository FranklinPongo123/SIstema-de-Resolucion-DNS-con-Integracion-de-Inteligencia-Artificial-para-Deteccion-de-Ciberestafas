# Correcciones aplicadas a GuardDNS

## Errores corregidos y mejoras

- La pantalla `blocked.php` conserva la respuesta HTTP 403 y muestra la advertencia aunque PDO/MySQL no esté disponible. Si la bitácora existe, recupera puntaje, motivos y antigüedad RDAP.
- Se añadió `api/health.php` para identificar si PHP tiene `pdo_mysql` y si puede conectarse a `guarddns_demo`.
- `api/log_dns.php` ahora valida el método, el JSON, el dominio, los valores y una clave `X-API-Key`. Los errores internos se escriben en el log de PHP sin revelar credenciales al cliente.
- El gateway intenta guardar de inmediato una decisión bloqueada antes de responder DNS, para reducir la posibilidad de que la alerta se abra antes de que MySQL tenga el registro.
- Se guarda la fuente de cada decisión (`model`, `allowlist`, `blocklist`, `urlhaus` o `fallback`). Una caída del motor se presenta en el panel como “Sin análisis”, no como un dominio confirmado como confiable.
- El panel ahora muestra clasificación, puntaje de riesgo, antigüedad RDAP, fuente y motivos.
- Se añadió la consulta RDAP en segundo plano para no demorar la respuesta del DNS. La antigüedad no cambia por sí sola la clasificación del ML.
- Se fijó `scikit-learn==1.9.1`, que es la versión registrada en `models/metrics.json`, y se completaron las dependencias de FastAPI/Uvicorn/Pydantic.
- Se corrigieron los README y la guía de instalación para que describan la arquitectura actual.
- Se añadieron reglas `.htaccess` para proteger scripts, modelo, métricas, documentación y archivos de configuración frente a descargas web.

## Archivos importantes nuevos

- `api/health.php`
- `ml-service/rdap_lookup.py`
- `database/migrate_v2.sql`
- `docs/CHANGELOG_CORRECCIONES.md`

## Validación realizada en este entorno

- Sintaxis PHP: todos los archivos PHP pasan `php -l`.
- Sintaxis Python: todos los módulos compilan con `compileall`.
- JSON: `tasks.json` y `metrics.json` se pueden parsear.
- FastAPI: `/health`, `/predict` y `/test` responden; una clave incorrecta devuelve 401. `/test` no consulta RDAP ni cambia DNS.
- RDAP: el almacenamiento en caché asíncrono se probó con una respuesta RDAP simulada.
- PHP: `blocked.php` devuelve 403 y contiene la alerta roja incluso sin controlador MySQL instalado en este entorno.

## Pendientes que requieren tu equipo o datos externos

- Confirmar la alerta desde Brave con XAMPP y el gateway real. Para que Brave use el gateway, el DNS debe escuchar en puerto 53 y Windows debe apuntar temporalmente a `127.0.0.1`; el puerto 5353 solo sirve para pruebas manuales. Desactiva temporalmente DNS seguro/DoH durante esta prueba.
- Verificar la bitácora con MySQL en XAMPP y configurar las dos claves de API.
- Construir y evaluar un conjunto de dominios reales de Bolivia, con etiquetado verificable. No se inventaron datos ni métricas.
- Implementar DNS privado de Android mediante DNS-over-TLS, certificado válido y hosting accesible desde Internet.


Actualización: no se incluye agente LLM local. El dashboard incorpora `/api/test_domain.php` y FastAPI `/test` para evaluar dominios sin modificar DNS ni consultar RDAP. La IA generativa cloud queda como integración opcional futura.


## Actualización v3: DNS principal, IA auxiliar y datos persistentes

- Se separó el formulario «Analizar dominio» del Dashboard.
- El Dashboard ahora presenta solo contadores DNS y las consultas recientes.
- Las pruebas manuales se guardan en `domain_tests`, sin mezclarse con el tráfico DNS de `analyses`.
- Se añadió `domain_feedback` para guardar correcciones sobre predicciones como etiquetas pendientes de revisión.
- `build_dataset.py` puede incorporar `data/raw/feedback_verified.csv` para el siguiente entrenamiento supervisado.
- El gateway se enlaza al puerto DNS antes de consultar fuentes externas; la comprobación inicial de IA y la descarga de la lista se ejecutan en segundo plano.
- La IA permanece como servicio auxiliar: si no responde, el DNS continúa resolviendo y registra el estado sin análisis.
- Se añadió `database/migrate_v3.sql` para actualizar bases existentes.
