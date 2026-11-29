# Integración de los componentes GuardDNS

## Flujo de resolución

1. El cliente envía una consulta al DNS Gateway, que es el servicio principal.
2. El gateway comprueba la lista local de amenazas disponible.
3. Si no hay coincidencia, consulta al asistente IA FastAPI para obtener una segunda evaluación.
4. FastAPI aplica listas de reputación y el modelo de aprendizaje automático. RDAP puede aportar contexto adicional en consultas DNS ordinarias.
5. El gateway aplica la acción obtenida y reenvía los dominios permitidos al resolutor upstream.
6. Si FastAPI no responde, el DNS continúa resolviendo y registra el resultado como `fallback` / «Sin análisis».
7. Las decisiones DNS se envían a `api/log_dns.php` y se guardan en MySQL.
8. Las pruebas manuales se guardan por separado mediante `api/test_domain.php`; las correcciones se guardan en `domain_feedback`.

## Componentes

- `dns-gateway/dns_gateway.py`: DNS Gateway principal.
- `ml-service/api_server.py`: asistente de análisis IA independiente.
- `ml-service/rdap_lookup.py`: enriquecimiento RDAP opcional.
- `api/log_dns.php`: endpoint autenticado para la bitácora DNS.
- `api/test_domain.php`: ejecuta y guarda pruebas manuales.
- `api/feedback.php`: guarda correcciones de los resultados.
- `api/health.php`: comprobación de PHP PDO MySQL y conexión a la base.
- `blocked.php`: pantalla de alerta HTTP.

## Orden de instalación

Inicia primero el DNS Gateway en el puerto de laboratorio 5353. Después inicia FastAPI en `127.0.0.1:8000`. No es necesario reiniciar el gateway cuando FastAPI comienza a funcionar; el asistente queda disponible para las siguientes consultas. Revisa la guía principal para los comandos exactos.

## Configuración de claves

- FastAPI lee `GUARDDNS_API_KEY`.
- El gateway envía esa clave en `X-API-Key`.
- PHP lee `GUARDDNS_LOG_API_KEY` desde la configuración de Apache.
- El gateway envía la clave de bitácora en `X-API-Key`.

No reutilices claves personales ni las almacenes en repositorios públicos.

## Puertos

- Dashboard: `http://localhost/guarddns-xampp/`.
- Puerto 5353: pruebas manuales del gateway; no se convierte automáticamente en el DNS de Brave o Windows.
- Puerto 8000: API IA local.
- Puerto 80: Apache/XAMPP.
- Puerto 53: DNS estándar para una prueba controlada opcional.

## Límites

El DNS no se detiene si FastAPI falla, pero las consultas que no coincidan con la lista local quedarán sin análisis IA. La retroalimentación de los usuarios requiere revisión antes de incorporarse al siguiente entrenamiento. HTTPS no es interceptado ni se falsifican certificados. Las métricas del entrenamiento no equivalen a validación con tráfico real de Bolivia.
