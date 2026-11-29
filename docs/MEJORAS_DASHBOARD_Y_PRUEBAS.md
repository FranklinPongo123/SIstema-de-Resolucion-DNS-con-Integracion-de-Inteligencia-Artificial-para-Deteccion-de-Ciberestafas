# Dashboard, pruebas manuales y retroalimentación

- El Dashboard quedó separado del formulario de análisis y muestra solo contadores DNS y actividad reciente.
- `Analizar dominio` es una sección propia; las pruebas se guardan en `domain_tests`.
- `Bitácora DNS` conserva únicamente las decisiones recibidas desde el gateway.
- La Bitácora unificada muestra tanto pruebas manuales como consultas automáticas del DNS Gateway.
- Se incorporó retroalimentación «Es seguro» / «Es phishing» en `domain_feedback`.
- Las correcciones quedan pendientes de revisión. Solo un CSV de etiquetas verificadas puede incorporarse al siguiente entrenamiento.
- El DNS Gateway inicia de forma independiente y consulta al asistente IA externo cuando este está disponible. La caída de FastAPI no detiene la resolución DNS.
