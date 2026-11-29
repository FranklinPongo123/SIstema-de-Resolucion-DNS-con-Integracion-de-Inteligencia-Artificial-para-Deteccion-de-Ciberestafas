# GuardDNS

Sistema de laboratorio con un **DNS Gateway principal** y un **asistente IA externo**.

## Arquitectura

- `dns-gateway/`: recibe consultas DNS, aplica la lista local de amenazas y reenvía las solicitudes a resolutores upstream.
- `ml-service/`: servicio FastAPI independiente que analiza dominios y aporta una clasificación de riesgo al gateway.
- `database/` y `api/`: registran consultas DNS, pruebas manuales y correcciones para revisión.
- `assets/` e `index.php`: panel con Dashboard, Analizar dominio y Bitácora unificada (consultas DNS automáticas y pruebas manuales).

El DNS se inicia primero y no depende de que la IA esté activa. Cuando el asistente IA está disponible, el DNS lo consulta como una segunda evaluación. Si la IA falla, la resolución continúa y la consulta se identifica como no analizada.

## Inicio

1. Lee `INSTALACION PROYECTO DNS.md`.
2. Prepara XAMPP y la base de datos.
3. Instala y ejecuta primero `dns-gateway` en el puerto de prueba 5353.
4. Instala e inicia después `ml-service` en `127.0.0.1:8000`.
5. Abre `http://localhost/guarddns-xampp/`.

## Datos y aprendizaje supervisado

Las pruebas introducidas desde el panel se guardan en `domain_tests`. El usuario puede marcar una clasificación como segura o phishing; esas correcciones se almacenan en `domain_feedback` como pendientes de revisión. Solo las etiquetas verificadas y exportadas a `ml-service/data/raw/feedback_verified.csv` se incorporan al siguiente entrenamiento.

El modelo no se modifica instantáneamente con cada clic: la revisión humana evita envenenamiento de datos y cambios no comprobados.


- `docs/USO_IA_Y_ENTRENAMIENTO.md`: explicación del modelo ML incluido, fuentes de datos y pasos para reentrenarlo.

## GuardDNS 2.0 (política equilibrada)

La actualización añade una allowlist explícita (`ml-service/trusted_domains.txt`), feeds OpenPhish/PhishTank/URLhaus con comparación exacta de host, enriquecimiento opcional con Google Safe Browsing y VirusTotal, y un modelo de tres clasificadores al reentrenar (TF-IDF+LogReg, HistGradientBoosting y ExtraTrees). El puntaje ML alto sin corroboración pasa a revisión y no bloquea por sí solo.

- Guía detallada: `docs/INSTALACION_Y_PRUEBAS_GUARDDNS_2_0.md`
- Cambios y política: `docs/GUARDDNS_2_0_CAMBIOS.md`
- Variables de ejemplo: `.env.guarddns.example`
- Actualizar datos y reentrenar: `scripts/actualizar_inteligencia.ps1`
- Estado de proveedores (con API key interna): `GET /sources`

**Nota:** el ZIP de origen no traía los datos crudos de entrenamiento. El nuevo modelo ExtraTrees se genera ejecutando descarga, construcción de dataset y entrenamiento en la computadora. Hasta completar ese proceso, el modelo binario original se mantiene y el nuevo cargador es compatible con él.
