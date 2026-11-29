# GuardDNS 2.0 — cambios y política equilibrada

## Qué se cambió

- La lista Top de Tranco dejó de ser una lista blanca dura. Es una referencia de popularidad; la popularidad no prueba legitimidad.
- Se incorporó `ml-service/trusted_domains.txt` para dominios de confianza mantenidos explícitamente. La lista debe verificarse y revisarse antes de añadir entradas.
- Los feeds OpenPhish, PhishTank y URLhaus se tratan como feeds de mayor confianza; Phishing.Database queda como señal de revisión y no bloquea por sí sola.
- Se añadieron consultas opcionales a Google Safe Browsing v4, VirusTotal API v3 y PhishTank checkurl. Los fallos, límites o ausencia de claves no se interpretan como amenaza.
- El bloqueo por reputación requiere Google Safe Browsing positivo, PhishTank verificado, dos fuentes positivas o VirusTotal con al menos cinco motores marcando malicioso.
- El modelo ML por sí solo ya no bloquea: un puntaje alto genera revisión/sospechoso. Esto prioriza reducir falsos positivos.
- El DNS Gateway consulta FastAPI antes de aplicar su feed local, para que la allowlist verificada tenga precedencia. Si FastAPI no responde, URLhaus local continúa como respaldo.
- Se agregó ExtraTrees al entrenamiento. El cargador conserva compatibilidad con el modelo anterior que solo contiene TF-IDF y HistGradientBoosting.
- Se redujo una señal heurística excesivamente amplia: el nombre de marca ya no se detecta por una subcadena arbitraria dentro del dominio; se buscan tokens completos.

## Archivos nuevos

- `ml-service/reputation.py`
- `ml-service/trusted_domains.txt`
- `.env.guarddns.example`
- `docs/GUARDDNS_2_0_CAMBIOS.md`
- `docs/INSTALACION_Y_PRUEBAS_GUARDDNS_2_0.md`
- `scripts/actualizar_inteligencia.ps1`

## Archivos modificados

- `ml-service/api_server.py`
- `ml-service/scorer.py`
- `ml-service/train.py`
- `ml-service/build_dataset.py`
- `ml-service/download_data.py`
- `ml-service/features.py`
- `ml-service/requirements.txt`
- `dns-gateway/dns_gateway.py`

## Política de decisión equilibrada

1. Dominio registrable verificado en la allowlist: permitir.
2. Coincidencia en OpenPhish, PhishTank verificado o URLhaus: bloquear.
3. Google Safe Browsing positivo: bloquear.
4. Dos proveedores externos positivos: bloquear.
5. VirusTotal: bloquear solo si cinco o más motores reportan malicioso.
6. Phishing.Database o puntaje ML elevado sin corroboración: marcar sospechoso y permitir; no bloquear automáticamente.
7. Proveedor no disponible, sin clave o con límite excedido: ignorar su ausencia como evidencia.

Los umbrales son reglas operativas conservadoras, no una garantía matemática de ausencia de falsos positivos. Deben evaluarse con tráfico y conjuntos de prueba independientes.

## Limitaciones deliberadas

- Google Safe Browsing API está sujeto a uso no comercial; para detección comercial Google indica usar Web Risk.
- VirusTotal Community API tiene límites y restricciones de uso; no integrarla en un producto comercial sin autorización/licencia adecuada.
- Las consultas en vivo solo se hacen cuando el modelo alcanza `GUARDDNS_REPUTATION_MIN_SCORE` o existe coincidencia en Phishing.Database, para evitar agotar cuotas.
- PhishTank checkurl consulta `http://dominio/`; no equivale a revisar todas las rutas de un sitio. Para detección de URL completa hace falta integrar el URL exacto en un módulo web separado.
- El DNS ve nombres de host, no rutas HTTP ni contenido HTTPS.
- El modelo binario incluido en el ZIP original no se ha reentrenado en este paquete: el ZIP original no incluye `data/raw/` ni `dataset.csv`. El nuevo `train.py` incorpora ExtraTrees, pero para generar un modelo nuevo se deben descargar las fuentes y ejecutar el entrenamiento localmente.

## Documentación de proveedores

- Google Safe Browsing: https://developers.google.com/safe-browsing/reference/rest/v4/threatMatches/find
- VirusTotal domain report: https://docs.virustotal.com/reference/domain-info
- PhishTank API: https://data.dev.phishtank.com/api_info.php
- PhishTank feeds: https://www.phishtank.org/developer_info.php
- OpenPhish feeds: https://openphish.com/phishing_feeds.html
- URLhaus API: https://urlhaus.abuse.ch/api/
