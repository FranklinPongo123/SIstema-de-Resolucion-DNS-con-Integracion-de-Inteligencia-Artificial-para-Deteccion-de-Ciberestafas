# GuardDNS: cómo funciona la IA y cómo entrenarla

## 1. Qué tipo de inteligencia artificial utiliza GuardDNS

GuardDNS utiliza **aprendizaje automático supervisado (Machine Learning)**. No utiliza ChatGPT ni un modelo de lenguaje generativo. Su función es estimar si un nombre de dominio presenta características parecidas a dominios legítimos o a dominios asociados con phishing.

La IA ya está integrada en el proyecto mediante el archivo `ml-service/models/guarddns_model.joblib`. Por eso, **no es necesario entrenarla para hacer funcionar la aplicación**. El archivo contiene dos modelos que ya fueron ajustados y que el servicio Python carga al iniciarse. El paquete incluye también `models/metrics.json`, que contiene métricas registradas para ese entrenamiento.

Importante: el ZIP no incluye las listas originales completas ni el CSV de entrenamiento (`ml-service/data/raw/` y `ml-service/data/dataset.csv`). Por tanto, se puede ejecutar la IA incluida, pero para repetir el entrenamiento desde cero hay que descargar de nuevo las fuentes y generar el conjunto de datos siguiendo este documento. Las métricas incluidas no deben presentarse como una validación independiente con tráfico real de una red boliviana.

## 2. Los dos modelos que forman la IA

El sistema combina dos clasificadores y promedia sus probabilidades:

1. **Modelo de texto del dominio:** convierte el nombre del dominio en secuencias de caracteres (n-gramas de 2 a 4 caracteres) mediante TF-IDF y utiliza Regresión Logística. Aprende patrones de escritura, combinaciones de letras, números, guiones y semejanzas entre nombres.
2. **Modelo de características:** calcula atributos del dominio mediante `features.py` y utiliza `HistGradientBoostingClassifier`. Entre las señales se consideran longitud, estructura, etiquetas, TLD, entropía y patrones asociados con suplantación o typosquatting.

La probabilidad final es el promedio de las probabilidades de ambos modelos. Después se compara con dos umbrales aprendidos durante la validación:

- Por debajo del umbral de aviso: `trusted` (confiable).
- Por encima del umbral de aviso: `suspicious` (sospechoso).
- Por encima del umbral de bloqueo: `malicious` (malicioso).

El resultado se presenta como un puntaje de riesgo de 0 a 100. **No significa que exista una certeza matemática de que el dominio sea fraudulento**; es una estimación del modelo y debe evaluarse con pruebas.

## 3. De dónde aprende: conjunto de datos

El entrenamiento supervisado necesita ejemplos con una etiqueta conocida. En este proyecto, `label=0` representa un dominio legítimo y `label=1` representa un dominio malicioso.

El script `download_data.py` intenta obtener estas fuentes:

- **Tranco:** lista de dominios populares que se usa como aproximación de dominios legítimos.
- **Phishing.Database:** recopilación de dominios reportados como phishing.
- **OpenPhish:** feed de dominios asociados con phishing.
- **URLhaus:** fuente adicional de dominios asociados con malware; su descarga en el script requiere configurar una clave de acceso.

Además, `build_dataset.py` incorpora dominios oficiales y ejemplos legítimos definidos en `bolivia_data.py`, y genera ejemplos sintéticos de suplantación inspirados en marcas y términos locales. Estos ejemplos sintéticos sirven para ampliar escenarios de prueba; **no son incidentes reales observados en Bolivia**.

Las listas pueden cambiar con el tiempo y pueden contener errores, duplicados o dominios que ya no estén activos. Es importante registrar la fecha de descarga, conservar la procedencia de cada fuente y revisar las etiquetas antes de presentar resultados académicos.

## 4. Cómo se entrena desde cero en Windows

Abre PowerShell y entra en la carpeta `ml-service` del proyecto. Por ejemplo, si XAMPP tiene el proyecto en `C:\xampp\htdocs\guarddns-xampp`:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service
```

### Paso 1. Crear el entorno e instalar dependencias

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si PowerShell impide activar el entorno, puedes ejecutar los comandos con la ruta completa `\.venv\Scripts\python.exe` sin activar el entorno.

### Paso 2. Descargar los datos

```powershell
python download_data.py
```

El script crea `data/raw/` y guarda los archivos de dominios que haya podido descargar. La descarga de URLhaus es opcional y requiere la variable `GUARDNS_URLHAUS_AUTH_KEY`. Si una fuente falla, el script muestra una advertencia y continúa con las demás.

### Paso 3. Construir el conjunto de entrenamiento

```powershell
python build_dataset.py
```

Se genera `data/dataset.csv` con las columnas `domain`, `label`, `source` y `group`. El campo `group` permite separar por dominio registrable para reducir el riesgo de que dominios relacionados aparezcan simultáneamente en entrenamiento y prueba.

Si el script indica que no existe una lista legítima, revisa la descarga de Tranco o su respaldo OpenDNS antes de continuar.

### Paso 4. Entrenar y evaluar

```powershell
python train.py
```

El entrenamiento genera o reemplaza:

- `models/guarddns_model.joblib`: los dos clasificadores entrenados y sus umbrales.
- `models/metrics.json`: versión, cantidades de datos, AUC, precisión, recall, F1, falsos positivos y otras métricas calculadas.

No reemplaces el modelo en producción sin revisar las métricas y probar dominios legítimos y maliciosos que no hayan participado en el entrenamiento. Conserva una copia del archivo anterior para poder volver atrás.

### Paso 5. Reiniciar el servicio de IA

Detén FastAPI con `Ctrl+C` y vuelve a iniciarlo con la misma clave configurada en PHP y en el DNS Gateway:

```powershell
$env:GUARDDNS_API_KEY = "TU_CLAVE_LARGA"
python -m uvicorn api_server:app --host 127.0.0.1 --port 8000
```

Al reiniciar, `scorer.py` carga el nuevo `guarddns_model.joblib`. Si el archivo no existe o no es compatible con las versiones de las bibliotecas, la API no podrá iniciar correctamente. La versión de scikit-learn debe coincidir con la registrada en `models/metrics.json` y con `requirements.txt`.

## 5. Cómo participa la IA en el funcionamiento diario

La arquitectura separa el DNS principal del asistente IA:

1. El equipo envía una consulta DNS al **DNS Gateway**.
2. El Gateway revisa primero su lista local de amenazas URLhaus, si está configurada.
3. Si no encuentra una coincidencia, envía el dominio al servicio IA por la API local FastAPI (`127.0.0.1:8000/predict`).
4. FastAPI consulta listas locales y ejecuta los modelos cargados desde `guarddns_model.joblib`.
5. Devuelve puntaje, clasificación, acción sugerida, motivos y latencia.
6. El DNS Gateway aplica el resultado según su configuración y registra la consulta en MySQL a través de `api/log_dns.php`.

La IA es auxiliar: el Gateway DNS inicia por separado. Si FastAPI no responde, el Gateway utiliza el comportamiento de contingencia configurado y registra la fuente `fallback` (sin análisis). Eso **no debe interpretarse como que el dominio fue confirmado como seguro**. La lista URLhaus puede bloquear una coincidencia incluso si el modelo IA no está disponible.

La sección **Analizar dominio** utiliza `/test`: evalúa un dominio de forma aislada, guarda el resultado en `domain_tests` y no cambia la configuración DNS del equipo. El historial unificado de **Bitácora** permite distinguir `Prueba manual` de `DNS automático`.

## 6. Cómo aprende de las correcciones del usuario

Cuando una persona marca una prueba manual como segura o phishing, el sistema guarda esa retroalimentación en `domain_feedback`. Esto permite reunir ejemplos nuevos y detectar desacuerdos entre el modelo y la revisión humana.

**La IA no aprende automáticamente con cada clic.** La etiqueta queda pendiente de revisión para evitar que una persona marque deliberadamente dominios incorrectos y contamine el entrenamiento.

El generador de datos (`build_dataset.py`) solo incorpora retroalimentación verificada si existe el archivo:

`ml-service/data/raw/feedback_verified.csv`

Debe ser un CSV UTF-8 con encabezados `domain,label`, por ejemplo:

```csv
domain,label
sitio-legitimo.example,trusted
enlace-falso.example,malicious
```

Valores admitidos para `label`:

- `trusted` o `0`: legítimo.
- `malicious`, `phishing` o `1`: malicioso.

Flujo recomendado:

1. Recopilar las correcciones registradas en MySQL.
2. Revisar manualmente cada dominio con evidencia suficiente; no asumir que una opinión aislada es verdad.
3. Exportar únicamente las filas revisadas a `feedback_verified.csv`.
4. Ejecutar `python build_dataset.py` y comprobar el resumen de ejemplos incorporados.
5. Ejecutar `python train.py`.
6. Comparar las métricas con la versión anterior y probar falsos positivos.
7. Sustituir el modelo solo si la nueva versión mejora o mantiene un rendimiento aceptable.

La tabla registra `reviewed` y `used_for_training`, pero el flujo actual de la aplicación no automatiza la exportación desde MySQL ni marca automáticamente esas filas como usadas. Esa exportación y trazabilidad deben realizarse de forma controlada antes de cada reentrenamiento.

## 7. Qué no hace esta IA

- No es un chatbot ni genera explicaciones mediante un LLM.
- No inspecciona el contenido de las páginas web ni inicia sesión en ellas.
- No garantiza detectar todos los ataques nuevos.
- No se reentrena sola durante la navegación.
- No convierte una puntuación de riesgo en una certeza absoluta.
- No necesita que se introduzca manualmente cada dominio que llega por DNS: las consultas automáticas también pasan por el motor IA cuando está disponible.

## 8. Pruebas recomendadas para el proyecto de grado

Prepara un conjunto independiente que no se use para entrenar y registra, al menos:

- dominios legítimos conocidos, incluidos dominios bolivianos oficiales;
- dominios de phishing de fuentes públicas, verificando que sigan siendo maliciosos;
- dominios con errores tipográficos y palabras como `banco`, `bono`, `gob`, `pago` o `login` usados en combinaciones engañosas;
- dominios nuevos legítimos para medir falsos positivos;
- pruebas con FastAPI detenido para comprobar el modo de contingencia del DNS.

Calcula matriz de confusión, precisión, recall, F1 y tasa de falsos positivos. Para una herramienta de protección DNS, los falsos positivos son especialmente importantes porque un bloqueo erróneo puede impedir el acceso a un sitio legítimo. Documenta fecha, fuente, etiqueta, versión del modelo y configuración de umbrales de cada prueba.

## 9. Archivos principales relacionados con la IA

| Archivo | Función |
|---|---|
| `ml-service/download_data.py` | Descarga listas de dominios de fuentes externas. |
| `ml-service/build_dataset.py` | Limpia, etiqueta, combina y prepara los datos. |
| `ml-service/features.py` | Normaliza dominios y extrae características. |
| `ml-service/train.py` | Entrena, valida, evalúa y guarda los modelos. |
| `ml-service/scorer.py` | Carga el modelo y calcula el riesgo de cada dominio. |
| `ml-service/api_server.py` | Expone el motor de IA mediante FastAPI. |
| `ml-service/models/guarddns_model.joblib` | Modelo entrenado que utiliza el sistema. |
| `ml-service/models/metrics.json` | Métricas del entrenamiento guardado. |
| `dns-gateway/dns_gateway.py` | Consulta al asistente IA y aplica la decisión DNS. |

---

**Resumen para la exposición:** GuardDNS utiliza un modelo de aprendizaje automático supervisado, previamente entrenado con dominios legítimos, fuentes públicas de amenazas y ejemplos sintéticos orientados a escenarios bolivianos. El modelo combina análisis de patrones de caracteres y características heurísticas del dominio para calcular un nivel de riesgo. El DNS Gateway consulta este motor como una segunda evaluación, pero puede seguir funcionando si la IA no está disponible. Las correcciones humanas se almacenan para revisión y pueden incorporarse a un reentrenamiento posterior; no modifican el modelo automáticamente.
