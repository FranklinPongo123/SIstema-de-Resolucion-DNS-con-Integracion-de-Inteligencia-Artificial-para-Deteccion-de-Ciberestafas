# Instalación, actualización y pruebas de GuardDNS 2.0 en Windows

**Versión:** GuardDNS 2.0 (actualización compatible con el ZIP original)  
**Sistema:** Windows 10/11, XAMPP, Python y Brave  
**Objetivo:** instalar los componentes, configurar fuentes de inteligencia, ejecutar el nuevo modelo y validar el bloqueo con pruebas controladas.

> Esta versión incorpora una política equilibrada para reducir falsos positivos. El modelo por sí solo no bloquea automáticamente: los puntajes elevados generan revisión. El bloqueo automático requiere evidencia externa corroborada o coincidencia en feeds seleccionados de mayor confianza.

---

## 1. Qué se conserva y qué cambia

Se conservan:

- El panel PHP existente.
- La base de datos MySQL/MariaDB.
- Los endpoints existentes `/health`, `/predict`, `/test`.
- El DNS Gateway.
- La página de bloqueo `blocked.php`.
- El modelo anterior, que sigue siendo compatible con el nuevo cargador.

Se añaden:

- Lista de dominios de confianza explícita: `ml-service/trusted_domains.txt`.
- Enriquecimiento opcional con Google Safe Browsing, VirusTotal y PhishTank.
- Ingesta del feed verificado de PhishTank.
- Clasificador adicional ExtraTrees en el próximo entrenamiento.
- Reglas para no bloquear por una sola señal débil.
- Endpoint de estado de fuentes `/sources`.
- Scripts para iniciar los servicios.

**Importante sobre el entrenamiento:** el ZIP original no incluye `ml-service/data/raw/` ni `dataset.csv`. Por eso, este paquete incluye el código actualizado de entrenamiento, pero no puede afirmar que el nuevo modelo ExtraTrees ya haya sido entrenado con datos reales. Primero se descargan los feeds y luego se ejecuta el entrenamiento local. Hasta entonces, el archivo `.joblib` original sigue funcionando con compatibilidad.

---

## 2. Requisitos

- Windows 10/11.
- Python 3.10 o posterior.
- XAMPP con Apache, PHP y MySQL/MariaDB.
- Brave.
- Conexión a Internet para descargar dependencias y fuentes.
- El ZIP actualizado de GuardDNS 2.0.

---

## 3. Preparar la actualización sin perder tu instalación

1. Detén el DNS Gateway con `CTRL + C`.
2. Detén FastAPI con `CTRL + C`.
3. En XAMPP, detén Apache y MySQL.
4. Haz una copia de seguridad de la carpeta actual `guarddns-xampp`.
5. Exporta la base `guarddns_demo` desde phpMyAdmin.
6. Extrae el ZIP de GuardDNS 2.0 en una carpeta temporal.
7. Copia los archivos actualizados sobre la instalación existente, conservando:
   - `app/config.local.php`
   - `ml-service/data/raw/` si ya existe
   - `ml-service/data/feedback_verified.csv` si ya existe
   - tus registros y la base de datos
8. No reemplaces `app/config.local.php` por el archivo de ejemplo.

Ruta utilizada en esta guía:

```text
C:\xampp\htdocs\guarddns-xampp
```

---

## 4. Instalar dependencias actualizadas

### 4.1. DNS Gateway

Abre PowerShell:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway

py -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si ya existía `.venv`, no hace falta crearla otra vez. Ejecuta la actualización de `pip` y la instalación de `requirements.txt`.

### 4.2. Servicio de Machine Learning

En otra ventana de PowerShell:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service

py -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Comprueba la versión de scikit-learn:

```powershell
.\.venv\Scripts\python.exe -c "import sklearn; print(sklearn.__version__)"
```

El modelo original fue serializado con scikit-learn 1.9.1. Conserva la versión fijada en `requirements.txt` para evitar incompatibilidades con el archivo `.joblib`.

---

## 5. Configurar las claves de los proveedores

Las claves se guardan como variables de entorno en PowerShell. No las escribas en `assets/app.js`, HTML, JavaScript del navegador ni en repositorios públicos.

### 5.1. Google Safe Browsing

1. Accede a Google Cloud Console.
2. Crea o selecciona un proyecto.
3. Habilita la API de Safe Browsing.
4. Crea una API key.
5. Restringe la clave a la API correspondiente cuando sea posible.
6. Guárdala de forma privada.

Documentación:  
https://developers.google.com/safe-browsing/reference/rest

**Restricción:** Safe Browsing API está destinada a uso no comercial. Para detección comercial Google indica utilizar Web Risk.

### 5.2. VirusTotal

1. Crea una cuenta en VirusTotal Community.
2. Consulta la API key en la configuración de la cuenta.
3. Guárdala de forma privada.

Documentación:  
https://docs.virustotal.com/reference/domain-info

**Restricción:** la API pública de VirusTotal tiene cuotas y condiciones de uso específicas. No debe integrarse en un producto comercial sin autorización o licencia adecuada. Las consultas de indicadores pueden incorporarlos a su conjunto de datos; no envíes información confidencial.

### 5.3. PhishTank

1. Regístrate en PhishTank.
2. Confirma la cuenta.
3. Obtén la clave de aplicación desde la sección de API.
4. Guárdala de forma privada.

Documentación:
- https://www.phishtank.org/developer_info.php
- https://data.dev.phishtank.com/api_info.php

El proyecto utiliza el feed de registros verificados y en línea para el conjunto de entrenamiento y una consulta individual opcional.

### 5.4. OpenPhish

El script utiliza el feed comunitario:

```text
https://openphish.com/feed.txt
```

No requiere clave para este feed comunitario. Respeta sus condiciones de uso y límites.

Documentación:  
https://openphish.com/phishing_feeds.html

### 5.5. URLhaus

1. Regístrate en el portal de autenticación de abuse.ch.
2. Obtén un Auth-Key.
3. Guárdalo de forma privada.

Documentación:  
https://urlhaus.abuse.ch/api/

El feed hostfile requiere Auth-Key. Si no se define, el script informa que URLhaus se omitió; las demás fuentes pueden seguir descargándose.

---

## 6. Definir las variables de entorno

Abre PowerShell y define las claves para la sesión actual. Sustituye los valores de ejemplo:

```powershell
$env:GUARDDNS_API_KEY = "CLAVE_LARGA_COMPARTIDA_POR_TU_SERVICIO"
$env:GUARDDNS_GOOGLE_SAFE_BROWSING_KEY = "CLAVE_GOOGLE"
$env:GUARDDNS_VIRUSTOTAL_KEY = "CLAVE_VIRUSTOTAL"
$env:GUARDDNS_PHISHTANK_KEY = "CLAVE_PHISHTANK"
$env:GUARDNS_URLHAUS_AUTH_KEY = "CLAVE_URLHAUS"

$env:GUARDDNS_REPUTATION_TIMEOUT = "1.8"
$env:GUARDDNS_AI_TIMEOUT = "3.0"
$env:GUARDDNS_POLICY = "balanced"
$env:GUARDDNS_REPUTATION_TTL = "21600"
$env:GUARDDNS_REPUTATION_MIN_SCORE = "0.40"
$env:GUARDDNS_MODEL_BLOCK_MIN = "0.97"
```

Si todavía no tienes una clave para algún proveedor, deja esa variable sin definir. El sistema la mostrará como no configurada y no tratará la falta de respuesta como señal maliciosa.

La clave `GUARDDNS_API_KEY` es la clave interna compartida por FastAPI y el DNS Gateway. No es una clave de Google ni de VirusTotal.

### 6.1. Clave de bitácora

Define también la clave usada por PHP y el DNS Gateway:

```powershell
$env:GUARDDNS_LOG_API_KEY = "OTRA_CLAVE_LARGA_PARA_LA_BITACORA"
```

Debe coincidir con `log_api_key` en:

```text
app/config.local.php
```

---

## 7. Configurar la lista blanca

Abre:

```text
ml-service/trusted_domains.txt
```

El archivo contiene dominios candidatos para confianza explícita. Revisa cada entrada con su propietario o una fuente institucional oficial antes de mantenerla.

Reglas:

- Una entrada por línea.
- Solo el dominio registrable.
- No añadas dominios porque su nombre parezca legítimo.
- No añadas plataformas de alojamiento compartido como si todos sus subdominios fueran confiables.
- No uses una entrada comodín `*`.
- El sistema compara el dominio registrable; los subdominios de ese dominio quedan cubiertos.
- Revisa periódicamente la titularidad y elimina entradas que ya no correspondan.

Tranco ya no se usa como lista blanca dura. Es una clasificación de popularidad, no una prueba de legitimidad.

---

## 8. Descargar y actualizar las fuentes de amenazas

Asegúrate de que las variables de proveedor estén definidas en la misma sesión de PowerShell.

Ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service

.\.venv\Scripts\python.exe download_data.py
```

El script intenta descargar:

| Fuente | Uso |
|---|---|
| Tranco | Ejemplos de dominios populares legítimos; no es allowlist |
| Phishing.Database | Señal complementaria de dominios reportados |
| OpenPhish | Feed comunitario de phishing |
| PhishTank | Phishing verificado y en línea, si se configuró la clave |
| URLhaus | Hosts asociados con distribución de malware, si se configuró Auth-Key |

Los archivos se guardan en:

```text
ml-service\data\raw\
```

Comprueba que aparezcan, cuando las fuentes estén disponibles:

```text
tranco.txt
phishing_database.txt
openphish.txt
phishtank.txt
urlhaus.txt
```

Si un proveedor no está configurado o no responde, el script informa el problema y continúa con las otras fuentes.

---

## 9. Construir el conjunto de datos

En la misma carpeta:

```powershell
.\.venv\Scripts\python.exe build_dataset.py
```

El proceso:

1. Normaliza los nombres de dominio.
2. Elimina duplicados.
3. Une ejemplos legítimos y maliciosos.
4. Incorpora las fuentes disponibles.
5. Incluye dominios bolivianos y ejemplos sintéticos.
6. Incorpora únicamente el feedback revisado exportado.
7. Agrupa por dominio registrable para evitar que un mismo dominio quede en entrenamiento y prueba.

Se genera:

```text
ml-service\data\dataset.csv
```

No edites manualmente las etiquetas de los feeds sin dejar registro de la fuente y la evidencia.

---

## 10. Entrenar los tres modelos

Ejecuta:

```powershell
.\.venv\Scripts\python.exe train.py
```

El entrenamiento incorpora:

1. TF-IDF de caracteres + Regresión Logística.
2. HistGradientBoostingClassifier.
3. ExtraTreesClassifier.

El ensamble utiliza el promedio de las probabilidades de los tres modelos.

El entrenamiento guarda:

```text
ml-service\models\guarddns_model.joblib
ml-service\models\metrics.json
```

El proceso separa los dominios por grupo de dominio registrable para reducir fuga entre entrenamiento, validación y prueba.

### 10.1. Qué revisar en las métricas

Abre:

```text
ml-service\models\metrics.json
```

Revisa:

- AUC de cada clasificador.
- AUC del ensamble.
- Average Precision.
- FPR (tasa de falsos positivos).
- Recall.
- Precisión.
- Matriz de confusión.
- Resultados por fuente.

No compares únicamente el AUC. Para una herramienta DNS, la tasa de falsos positivos en el umbral de bloqueo es especialmente importante.

Si el FPR aumenta respecto al modelo anterior, no publiques el modelo nuevo como reemplazo. Conserva el modelo anterior y revisa el conjunto de datos, las etiquetas y el umbral.

### 10.2. Copia de seguridad antes del reemplazo

Antes de entrenar, copia:

```text
ml-service\models\guarddns_model.joblib
ml-service\models\metrics.json
```

a una carpeta de respaldo, por ejemplo:

```text
ml-service\models\backup_pre_v2\
```

---

## 11. Iniciar los servicios

### 11.1. Iniciar XAMPP

Abre XAMPP Control Panel y activa:

- Apache.
- MySQL.

Comprueba:

```text
http://localhost/guarddns-xampp/
```

y:

```text
http://localhost/guarddns-xampp/api/health.php
```

### 11.2. Iniciar FastAPI

En PowerShell, define primero las claves necesarias y ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service

$env:GUARDDNS_API_KEY = "LA_MISMA_CLAVE_INTERNA"
$env:GUARDDNS_GOOGLE_SAFE_BROWSING_KEY = "CLAVE_GOOGLE"
$env:GUARDDNS_VIRUSTOTAL_KEY = "CLAVE_VIRUSTOTAL"
$env:GUARDDNS_PHISHTANK_KEY = "CLAVE_PHISHTANK"

.\.venv\Scripts\python.exe -m uvicorn api_server:app --host 127.0.0.1 --port 8000
```

Deja la ventana abierta.

Comprueba:

```text
http://127.0.0.1:8000/health
```

La respuesta debe mostrar `status: ok`, versión del modelo, cantidad de dominios de confianza y tamaños de feeds.

### 11.3. Revisar las fuentes configuradas

En PowerShell:

```powershell
$headers = @{ "X-API-Key" = "LA_MISMA_CLAVE_INTERNA" }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/sources" -Headers $headers
```

Comprueba los contadores de feeds y los indicadores de proveedores configurados.

### 11.4. Iniciar el DNS Gateway

En una segunda ventana de PowerShell como administrador:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway

$env:GUARDDNS_API_KEY = "LA_MISMA_CLAVE_INTERNA"
$env:GUARDDNS_LOG_API_KEY = "LA_CLAVE_DE_BITACORA"
$env:GUARDDNS_AI_URL = "http://127.0.0.1:8000"
$env:GUARDDNS_AI_TIMEOUT = "3.0"
$env:GUARDDNS_POLICY = "balanced"
$env:GUARDNS_DNS_HOST = "127.0.0.1"
$env:GUARDNS_DNS_PORT = "5353"
$env:GUARDDNS_UPSTREAM = "1.1.1.1:53,8.8.8.8:53"
$env:GUARDDNS_LOG_URL = "http://127.0.0.1/guarddns-xampp/api/log_dns.php"

.\.venv\Scripts\python.exe dns_gateway.py
```

Deja esta ventana abierta.

### 11.5. Probar primero en el puerto 5353

En otra terminal:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway
.\.venv\Scripts\python.exe test_dns.py example.com
```

No conectes Windows a GuardDNS hasta confirmar que esta prueba responde.

---

## 12. Cómo funciona la política equilibrada

La decisión se aplica así:

1. Si el dominio registrable está en la lista blanca verificada, se permite.
2. Una coincidencia exacta en OpenPhish, PhishTank verificado o URLhaus se considera evidencia fuerte.
3. Un positivo de Google Safe Browsing permite bloquear.
4. Dos fuentes externas positivas permiten bloquear.
5. VirusTotal requiere cinco o más motores marcando malicioso.
6. Phishing.Database por sí sola genera una señal de revisión, no un bloqueo.
7. Un puntaje ML elevado sin corroboración se marca sospechoso y se permite.
8. Si un proveedor no responde, se considera no disponible, nunca positivo.
9. Si FastAPI no responde, el gateway mantiene resolución normal; si coincide con el feed URLhaus local, puede aplicar el bloqueo local como respaldo. La variable `GUARDDNS_BLOCK_SUSPICIOUS=1` solo tiene efecto si `GUARDDNS_POLICY=legacy`; en `balanced` no se bloquea por sospecha ML.

Los feeds OpenPhish, PhishTank y URLhaus se comparan por nombre de host exacto para evitar bloquear dominios hermanos por una coincidencia amplia.

---

## 13. Prueba manual de análisis

Abre:

```text
http://localhost/guarddns-xampp/
```

Selecciona **Analizar dominio**.

Prueba primero dominios legítimos que conozcas y cuya titularidad puedas verificar. No uses un dominio desconocido como referencia de seguridad.

La prueba manual `/test` utiliza el modelo y los feeds locales sin consultas externas en vivo. Para comprobar el enriquecimiento externo en el flujo DNS, realiza la prueba con el gateway y revisa los registros y la consola de FastAPI.

---

## 14. Prueba controlada de bloqueo en Brave

Usa un dominio ficticio de laboratorio. No visites páginas reales sospechosas.

### 14.1. Crear una lista local de prueba

Con Apache activo, crea:

```text
C:\xampp\htdocs\guarddns-test-feed.txt
```

Contenido:

```text
127.0.0.1 guarddns-prueba.test
```

Comprueba que abre:

```text
http://127.0.0.1/guarddns-test-feed.txt
```

### 14.2. Iniciar el gateway con el feed de prueba

Detén el gateway con `CTRL + C`.

En PowerShell, vuelve a definir las variables de configuración anteriores y añade:

```powershell
$env:GUARDNS_FEED_URL = "http://127.0.0.1/guarddns-test-feed.txt"
```

Inicia de nuevo el gateway en el puerto 5353 para la primera validación. Cuando conectes Windows, usa el puerto 53.

### 14.3. Conectar Windows al DNS local

Primero comprueba el gateway en el puerto 53. Detén el servicio, cambia:

```powershell
$env:GUARDNS_DNS_PORT = "53"
```

y vuelve a iniciarlo como administrador.

Antes de cambiar la red, guarda una captura de la configuración DNS original.

1. Presiona `Windows + R`.
2. Escribe `ncpa.cpl`.
3. Abre las propiedades del adaptador activo.
4. Selecciona IPv4.
5. Elige usar las siguientes direcciones DNS.
6. Configura el DNS preferido como:

```text
127.0.0.1
```

7. Deja el alternativo vacío durante la prueba.

Si el puerto 53 está ocupado, no detengas procesos desconocidos. Identifica primero el servicio que lo utiliza.

### 14.4. Configurar Brave

Abre:

```text
brave://settings/security
```

Desactiva temporalmente **Usar DNS seguro** para que Brave utilice el DNS del sistema.

Después, en CMD como administrador:

```cmd
ipconfig /flushdns
```

Comprueba:

```cmd
nslookup example.com 127.0.0.1
```

Debe responder con direcciones IP.

Luego:

```cmd
nslookup guarddns-prueba.test 127.0.0.1
```

Debe devolver `127.0.0.1`.

### 14.5. Abrir la pantalla de advertencia

En Brave escribe:

```text
http://guarddns-prueba.test
```

Debe mostrarse la página local `blocked.php`.

Usa HTTP para esta prueba. El DNS no intercepta TLS ni genera certificados para el dominio original; en HTTPS puede aparecer un error de certificado.

Esta prueba valida la integración DNS y la página de advertencia. No demuestra que el modelo de IA haya detectado un phishing real.

---

## 15. Validar que los falsos positivos disminuyeron

Prepara un conjunto de prueba separado con:

- Dominios oficiales de instituciones.
- Dominios legítimos bolivianos.
- Servicios digitales conocidos.
- Dominios legítimos poco populares.
- Dominios maliciosos verificados.
- Dominios de typosquatting controlados.

Para cada dominio, registra:

- Etiqueta real verificada.
- Clasificación de GuardDNS.
- Puntaje.
- Acción.
- Fuente de la decisión.
- Proveedores que aportaron evidencia.
- Si fue falso positivo o falso negativo.

Calcula:

```text
FPR = falsos positivos / (falsos positivos + verdaderos negativos)
```

y:

```text
Precisión de bloqueo = verdaderos positivos / (verdaderos positivos + falsos positivos)
```

No declares que el sistema es más preciso hasta comparar el modelo anterior y el nuevo con el mismo conjunto independiente de dominios.

---

## 16. Restaurar la conexión normal

Al terminar:

1. Abre `ncpa.cpl`.
2. En las propiedades IPv4 del adaptador, restaura la configuración DNS original.
3. Ejecuta:

```cmd
ipconfig /flushdns
```

4. Detén el DNS Gateway con `CTRL + C`.
5. Vuelve a activar DNS seguro en Brave si estaba activado originalmente.
6. Elimina `C:\xampp\htdocs\guarddns-test-feed.txt`.
7. Detén Apache y MySQL si ya no necesitas el panel.

No dejes `127.0.0.1` como DNS cuando el gateway esté detenido.

---

## 17. Problemas frecuentes

### FastAPI muestra `401`

La clave enviada por el DNS Gateway no coincide con `GUARDDNS_API_KEY` de FastAPI.

### Un proveedor aparece como no configurado

La variable de entorno correspondiente no estaba definida al iniciar FastAPI. Cierra el servicio, define la variable y vuelve a iniciarlo.

### VirusTotal responde con límite o error

La cuota pública es limitada. El error se registra como `unavailable`; no debe provocar bloqueo. Evita consultar dominios indiscriminadamente.

### Google Safe Browsing devuelve error

Revisa que la API esté habilitada, la clave sea válida y el proyecto tenga permisos/cuota.

### PhishTank no devuelve resultados

La consulta es por `http://dominio/`; no equivale a verificar cualquier URL con ruta. Para datasets usa el feed de verificados y en línea.

### Un dominio legítimo aparece como sospechoso

Revisa si la fuente es `model`, `model_review` o una fuente externa. Si confirmas que es legítimo, agrega el dominio registrable a `trusted_domains.txt` solo después de verificarlo y reinicia FastAPI para recargar la lista.

### El dominio legítimo está bloqueado por un feed

Verifica el host exacto y la fuente que lo publicó. No lo añadas a la lista blanca solo para ocultar un error sin investigar la alerta. Revisa si el reporte sigue vigente y si el dominio sirve contenido compartido.

### La pantalla roja no aparece

Comprueba que la consulta DNS devuelve `127.0.0.1`, Apache está activo, el `.htaccess` está configurado y `blocked.php` abre localmente.

---

## 18. Consideraciones de seguridad y límites

- GuardDNS 2.0 está preparado como laboratorio en una computadora local.
- No expongas FastAPI públicamente.
- No compartas claves ni `app/config.local.php`.
- VirusTotal Community API no debe usarse en un producto comercial sin autorización.
- Google Safe Browsing API es para uso no comercial; para uso comercial corresponde revisar Web Risk.
- Las fuentes pueden equivocarse o tener retrasos.
- Los dominios legítimos pueden ser comprometidos.
- Los feeds deben actualizarse periódicamente y revisarse.
- Una ausencia de detección no demuestra que un sitio sea seguro.
- El DNS no ve la ruta completa ni el contenido de páginas HTTPS.
- Las listas blancas deben tener un responsable y fecha de revisión.

---

## 19. Comandos para futuras sesiones

### XAMPP

Inicia Apache y MySQL desde XAMPP.

### FastAPI

Define las variables de entorno y ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service
.\.venv\Scripts\python.exe -m uvicorn api_server:app --host 127.0.0.1 --port 8000
```

### DNS Gateway

En otra PowerShell como administrador:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway
.\.venv\Scripts\python.exe dns_gateway.py
```

Recuerda definir el puerto 53 para conectar Windows, o 5353 para pruebas manuales.

---

## 20. Lista final de comprobación

- [ ] Copia de seguridad de GuardDNS anterior.
- [ ] Dependencias instaladas.
- [ ] Clave interna compartida configurada.
- [ ] Claves externas configuradas cuando estén disponibles.
- [ ] `trusted_domains.txt` revisado.
- [ ] Fuentes descargadas.
- [ ] `dataset.csv` generado.
- [ ] Tres modelos entrenados.
- [ ] Métricas revisadas y comparadas.
- [ ] FastAPI activo.
- [ ] `/health` responde.
- [ ] `/sources` muestra el estado de feeds y proveedores.
- [ ] DNS Gateway activo.
- [ ] Prueba en 5353 correcta.
- [ ] DNS de Windows configurado temporalmente.
- [ ] DNS seguro de Brave desactivado temporalmente.
- [ ] Dominio de laboratorio dirigido a la alerta.
- [ ] Pantalla de bloqueo visible en Brave.
- [ ] Bitácora verificada.
- [ ] DNS original restaurado.

**Resultado esperado:** GuardDNS 2.0 combina aprendizaje automático, listas de amenazas y reputación externa, con una política equilibrada que evita bloquear automáticamente un dominio únicamente por una puntuación heurística elevada.
