# GuardDNS ML Service 2.0

FastAPI que clasifica dominios, prioriza una lista blanca explícita y combina modelos con reputación externa opcional.

## Modelo

El archivo `.joblib` original sigue siendo compatible. Al reentrenar, `train.py` crea un ensamble de:

1. TF-IDF de caracteres + Regresión Logística.
2. HistGradientBoostingClassifier.
3. ExtraTreesClassifier.

## Política equilibrada

- `trusted_domains.txt`: allowlist explícita administrada. No usar Tranco como allowlist.
- OpenPhish, PhishTank (verificados/en línea) y URLhaus: feeds de mayor confianza, coincidencia exacta de host.
- Phishing.Database: señal de apoyo; no bloquea por sí sola.
- Google Safe Browsing: consulta opcional; un match confirmado puede bloquear.
- VirusTotal: requiere al menos cinco motores marcando malicioso.
- El puntaje ML sin corroboración externa no bloquea; genera `suspicious`/`model_review`.

## Variables de entorno

- `GUARDDNS_API_KEY` (obligatoria para API protegida)
- `GUARDDNS_GOOGLE_SAFE_BROWSING_KEY` (opcional)
- `GUARDDNS_VIRUSTOTAL_KEY` (opcional)
- `GUARDDNS_PHISHTANK_KEY` (opcional; feed y consulta)
- `GUARDDNS_REPUTATION_TIMEOUT` (default 1.8)
- `GUARDDNS_REPUTATION_TTL` (default 21600)
- `GUARDDNS_REPUTATION_MIN_SCORE` (default 0.40)
- `GUARDDNS_MODEL_BLOCK_MIN` (default 0.97; umbral de revisión, no bloqueo ML directo)

## Entrenamiento

```powershell
.\.venv\Scripts\python.exe download_data.py
.\.venv\Scripts\python.exe build_dataset.py
.\.venv\Scripts\python.exe train.py
```

El ZIP de origen no incluye `data/raw` ni `dataset.csv`, por lo que el entrenamiento debe ejecutarse localmente tras descargar las fuentes.

## Endpoints

- `GET /health`: estado y versión del modelo.
- `GET /sources`: estado de feeds/proveedores (requiere `X-API-Key`).
- `GET /predict?domain=...`: predicción con reputación en vivo cuando corresponde.
- `POST /predict`: igual mediante JSON.
- `POST /test`: prueba local sin consultas externas ni RDAP.

## Limitaciones

Google Safe Browsing API es para uso no comercial; revisar Web Risk para uso comercial. VirusTotal Community API tiene restricciones y cuotas; no usar comercialmente sin autorización. Las consultas DNS no ven rutas ni contenido HTTPS.
