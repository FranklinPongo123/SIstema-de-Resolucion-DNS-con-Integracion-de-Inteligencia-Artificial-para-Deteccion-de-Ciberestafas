# GUÍA DE INSTALACIÓN, FUNCIONAMIENTO Y USO DE GUARDDNS 2.0

**Proyecto:** GuardDNS 2.0  
**Plataforma documentada:** Windows 10/11, XAMPP, Python y navegadores Chromium  
**Navegadores contemplados:** Brave, Opera GX y Google Chrome  
**Versión de la guía:** 29 de noviembre de 2026

---

## 1. Introducción

GuardDNS 2.0 es un sistema de laboratorio para analizar dominios y aplicar decisiones de bloqueo mediante un servicio DNS local. Combina un **DNS Gateway**, un servicio de análisis con **Machine Learning**, listas de dominios y proveedores externos de reputación. También incluye un panel web y una base de datos para consultar las pruebas y las decisiones DNS registradas.

La instalación descrita en este documento corresponde a la ejecución local en una computadora con Windows. No configura automáticamente otros equipos de la red ni el router.

## 2. ¿Cómo funciona GuardDNS?

### 2.1. Arquitectura general

El sistema está dividido en los siguientes componentes:

| Componente | Ubicación | Función |
|---|---|---|
| Panel web | `index.php`, `assets/` | Muestra el dashboard, permite analizar dominios y consultar la bitácora. |
| Base de datos | `database/` | Conserva consultas DNS, análisis manuales y correcciones enviadas por los usuarios. |
| DNS Gateway | `dns-gateway/dns_gateway.py` | Recibe consultas DNS, consulta al servicio IA y decide si permite o redirige el dominio. |
| Servicio de Machine Learning | `ml-service/api_server.py` | Analiza el dominio, consulta listas y fuentes externas disponibles, y devuelve una clasificación y un riesgo estimado. |
| Página de alerta | `blocked.php` | Muestra la advertencia local cuando un dominio fue bloqueado y el navegador llega al servidor Apache. |

### 2.2. Flujo de funcionamiento

Cuando una persona escribe una dirección en el navegador, ocurre el siguiente proceso:

1. **El navegador solicita resolver el dominio.** Por ejemplo, necesita conocer la dirección IP asociada a `ejemplo.com`.
2. **Windows envía la consulta al DNS configurado.** Durante la integración, el DNS preferido del adaptador será `127.0.0.1`.
3. **El DNS Gateway recibe la consulta.** En modo de prueba escucha en el puerto `5353`; para utilizarlo como DNS del sistema escucha en el puerto estándar `53`.
4. **El Gateway consulta a FastAPI.** El servicio analiza el dominio y devuelve una clasificación, un puntaje de riesgo, señales y una acción sugerida.
5. **Se aplica la política de seguridad.** Si el dominio está permitido, el Gateway reenvía la consulta a los resolutores DNS configurados. Si debe bloquearse, devuelve la dirección de la pantalla de alerta, que por defecto es `127.0.0.1`.
6. **Apache presenta la advertencia.** La configuración de reescritura de Apache dirige la solicitud HTTP del dominio bloqueado hacia `blocked.php`.
7. **Se registra la decisión.** Cuando Apache, PHP, MySQL y las claves están correctamente configurados, el Gateway envía los datos a la API PHP para guardarlos en la base de datos.

El servicio DNS y el servicio IA son independientes. Si FastAPI deja de responder, el Gateway no se apaga: continúa resolviendo los dominios y los identifica como **Sin análisis**, salvo las coincidencias que pueda bloquear mediante su lista local URLhaus de respaldo. Por lo tanto, que un dominio se resuelva durante una caída de FastAPI no significa que haya sido verificado como seguro.

### 2.3. Política equilibrada de bloqueo

La configuración prevista para GuardDNS 2.0 utiliza la política `balanced`, diseñada para reducir los falsos positivos:

- Los dominios incluidos por el administrador en `ml-service/trusted_domains.txt` tienen prioridad como dominios confiables.
- Las coincidencias exactas con feeds de alta confianza, como OpenPhish, PhishTank verificado y URLhaus, pueden provocar el bloqueo.
- Una coincidencia positiva de Google Safe Browsing puede aportar evidencia suficiente para bloquear.
- Dos proveedores externos positivos también pueden corroborar una amenaza.
- VirusTotal requiere al menos cinco motores que informen el dominio como malicioso para considerarlo evidencia de bloqueo.
- Una señal de Phishing.Database o un puntaje alto del modelo, sin corroboración suficiente, genera una clasificación de revisión o sospechosa, pero no bloquea por sí sola.
- Una clave ausente, un límite de consultas o un error de un proveedor externo no se interpreta como evidencia de que el dominio sea malicioso.

La política es conservadora, pero no garantiza que no existan falsos positivos o falsos negativos. Las decisiones deben comprobarse con un conjunto de pruebas independiente.

### 2.4. ¿Qué hace la inteligencia artificial?

GuardDNS utiliza **aprendizaje automático supervisado (Machine Learning)**. No utiliza ChatGPT ni un modelo de lenguaje generativo.

El modelo evalúa características del nombre del dominio, por ejemplo:

- Longitud y estructura del dominio.
- Cantidad y distribución de números, guiones y subdominios.
- Secuencias de caracteres y patrones de escritura.
- Indicadores léxicos que pueden relacionarse con suplantación o typosquatting.
- Algunas características adicionales extraídas por `ml-service/features.py`.

El resultado se transforma en una estimación de riesgo de 0 a 100 y en una clasificación como `trusted`, `suspicious` o `malicious`. Este porcentaje no es una certeza matemática de que el sitio sea fraudulento.

**Estado del modelo incluido:** el ZIP contiene `ml-service/models/guarddns_model.joblib` y el archivo de métricas correspondiente. El modelo incluido conserva la compatibilidad con el cargador actual. El código de entrenamiento actualizado puede generar un ensamble de tres clasificadores: TF-IDF de caracteres con Regresión Logística, HistGradientBoosting y ExtraTrees. El nuevo ensamble se obtiene al ejecutar el reentrenamiento; no debe suponerse que el archivo `.joblib` incluido ya fue generado con ese entrenamiento actualizado.

Las correcciones manuales tampoco entrenan la IA automáticamente. Se guardan pendientes de revisión para que el administrador verifique las etiquetas antes de exportarlas e incorporarlas a un entrenamiento posterior.

### 2.5. Qué no hace GuardDNS

- No inspecciona el contenido de una página web ni analiza los datos escritos en formularios.
- No ve la ruta completa de una URL, como `/inicio/sesion`; trabaja principalmente con el nombre del dominio consultado por DNS.
- No intercepta ni descifra el tráfico HTTPS.
- No garantiza detectar todos los dominios fraudulentos.
- No modifica el modelo automáticamente con cada clic del usuario.
- No reemplaza al antivirus, al navegador ni a otras medidas de seguridad.

---

## 3. Requisitos previos

Antes de comenzar, prepara lo siguiente:

- Windows 10 u 11.
- Python 3.10 o posterior, con el lanzador `py` disponible en PowerShell.
- XAMPP con Apache, PHP y MySQL/MariaDB.
- Extensión PHP `pdo_mysql` habilitada (obligatoria para la conexión a MySQL). La extensión `curl` es recomendable; el proyecto contempla un cliente HTTP alternativo de PHP si no está disponible.
- Permisos de administrador de Windows para cambiar temporalmente la configuración DNS del adaptador y, normalmente, para iniciar el Gateway en el puerto `53`.
- Conexión a Internet para instalar dependencias y descargar fuentes de inteligencia.
- El archivo ZIP `V4-GuardDNS_2.0_mejorado.zip`.
- Brave, Opera GX o Google Chrome instalado.

Comprueba Python desde PowerShell:

```powershell
py --version
```

La ruta principal utilizada en esta guía será:

```text
C:\xampp\htdocs\guarddns-xampp
```

Si instalaste XAMPP en otra unidad o carpeta, adapta esa ruta en todos los comandos.

## 4. Instalar GuardDNS en Windows

### 4.1. Extraer el proyecto

1. Detén los servicios de GuardDNS que estén ejecutándose.
2. Haz una copia de seguridad de cualquier instalación anterior y exporta su base de datos.
3. Extrae `V4-GuardDNS_2.0_mejorado.zip`.
4. Copia la carpeta `guarddns-xampp` dentro de:

```text
C:\xampp\htdocs\
```

5. Comprueba que existan, entre otras, estas rutas:

```text
C:\xampp\htdocs\guarddns-xampp\index.php
C:\xampp\htdocs\guarddns-xampp\app\
C:\xampp\htdocs\guarddns-xampp\api\
C:\xampp\htdocs\guarddns-xampp\database\
C:\xampp\htdocs\guarddns-xampp\dns-gateway\
C:\xampp\htdocs\guarddns-xampp\ml-service\
```

No extraigas solamente los archivos internos de `guarddns-xampp`: conserva la estructura de carpetas del proyecto.

### 4.2. Iniciar y comprobar XAMPP

1. Abre **XAMPP Control Panel**.
2. Inicia **Apache**.
3. Inicia **MySQL**.
4. Abre en el navegador:

```text
http://localhost/
```

Si aparece la página de XAMPP, Apache está respondiendo.

Comprueba también que PHP tenga habilitada la extensión `pdo_mysql`. Desde XAMPP puedes abrir `php.ini` con el botón **Config** de Apache y revisar que la línea `extension=pdo_mysql` no esté comentada. Después de modificar `php.ini`, reinicia Apache.

### 4.3. Crear o actualizar la base de datos

**Para una instalación nueva:**

1. Abre `http://localhost/phpmyadmin/`.
2. Entra en la pestaña **Importar** o **SQL**.
3. Importa el archivo:

```text
C:\xampp\htdocs\guarddns-xampp\database\schema.sql
```

4. Ejecuta la importación y comprueba que se haya creado la base `guarddns_demo` con las tablas `analyses`, `domain_tests` y `domain_feedback`.

**Para actualizar una instalación anterior:**

1. Exporta primero la base de datos desde phpMyAdmin.
2. No importes encima el esquema completo sin revisar la estructura existente.
3. Si la base anterior todavía no tiene las columnas `source`, `domain_age_days` y `registered_at` de la tabla `analyses`, ejecuta una sola vez `database/migrate_v2.sql`.
4. Si aún no existen `domain_tests` y `domain_feedback`, ejecuta una sola vez `database/migrate_v3.sql`.
5. No ejecutes las migraciones repetidamente ni añadas columnas que ya existan.

### 4.4. Configurar PHP y las claves internas

El panel PHP necesita comunicarse con FastAPI y autenticar los registros DNS. Para una configuración local, crea una copia del archivo de ejemplo:

```text
C:\xampp\htdocs\guarddns-xampp\app\config.local.example.php
```

Guárdala con este nombre:

```text
C:\xampp\htdocs\guarddns-xampp\app\config.local.php
```

Abre `config.local.php`. La configuración debe tener la misma estructura que el siguiente ejemplo:

```php
<?php
declare(strict_types=1);
return [
    'db_host' => '127.0.0.1',
    'db_port' => '3306',
    'db_name' => 'guarddns_demo',
    'db_user' => 'root',
    'db_pass' => '',
    'ml_api_url' => 'http://127.0.0.1:8000',
    'ml_api_key' => 'PEGA_AQUI_LA_CLAVE_INTERNA_DE_FASTAPI',
    'log_api_key' => 'PEGA_AQUI_LA_CLAVE_DE_BITACORA'
];
```

Ajusta `db_user` y `db_pass` si tu instalación de MySQL utiliza credenciales diferentes. En una instalación XAMPP local nueva, `root` y contraseña vacía suelen ser los valores iniciales, pero debes utilizar los valores reales de tu equipo.

Genera dos claves distintas desde PowerShell. Ejecuta el comando dos veces y guarda los resultados en un lugar privado:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(32))"
```

- La primera clave será la clave interna de FastAPI. Colócala en `ml_api_key`.
- La segunda será la clave de la bitácora. Colócala en `log_api_key`.

En las ventanas de PowerShell donde se inicien FastAPI y el DNS Gateway se deberán definir las mismas claves correspondientes. No publiques `config.local.php`, no compartas las claves y no las escribas en archivos JavaScript o HTML.

### 4.5. Configurar la página de alerta de Apache

Para que un dominio bloqueado muestre `blocked.php` conservando el nombre del dominio en la barra de direcciones, el proyecto incluye una configuración para el `.htaccess` del directorio principal de Apache.

1. Abre:

```text
C:\xampp\htdocs\guarddns-xampp\docs\htdocs.htaccess.txt
```

2. Copia su contenido a un archivo llamado `.htaccess` directamente en:

```text
C:\xampp\htdocs\.htaccess
```

3. Si ya existe un `.htaccess` en `C:\xampp\htdocs`, no lo reemplaces sin revisar su contenido. Integra las reglas de GuardDNS sin eliminar las reglas que necesiten otros proyectos.
4. En la configuración de Apache (`httpd.conf`), verifica que el módulo `mod_rewrite` esté habilitado y que el directorio `htdocs` permita las reglas `.htaccess` mediante `AllowOverride All`.
5. Reinicia Apache después de cambiar la configuración.

El archivo de reglas excluye `localhost`, `127.0.0.1` y direcciones privadas comunes, y redirige los nombres de host externos que llegan al servidor local hacia `guarddns-xampp/blocked.php`. Si tienes otros sitios locales alojados en XAMPP, revisa las reglas antes de aplicarlas para evitar alterar su enrutamiento.

Comprueba que se pueda abrir directamente:

```text
http://localhost/guarddns-xampp/blocked.php
```

La página debe mostrarse incluso si todavía no hay un registro de bloqueo en la base de datos.

### 4.6. Instalar dependencias del DNS Gateway

Abre una ventana de PowerShell y ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si ya existe la carpeta `.venv`, no es necesario crearla nuevamente. Ejecuta las instrucciones de actualización de `pip` e instalación de dependencias.

### 4.7. Instalar dependencias del servicio de Machine Learning

Abre otra ventana de PowerShell y ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Comprueba la versión de scikit-learn instalada:

```powershell
.\.venv\Scripts\python.exe -c "import sklearn; print(sklearn.__version__)"
```

El archivo del modelo incluido se serializó con scikit-learn `1.9.1`; conserva la versión fijada en `ml-service/requirements.txt` para evitar incompatibilidades al cargar el `.joblib`.

---

## 5. Configurar las fuentes de inteligencia (opcional)

GuardDNS puede funcionar con el modelo y los archivos de listas incluidos. Las claves de servicios externos son opcionales; disponer de ellas permite activar proveedores adicionales, sujetos a sus cuotas y condiciones.

| Fuente | Uso dentro del proyecto | Requisito |
|---|---|---|
| OpenPhish | Feed comunitario de dominios asociados con phishing. | El feed comunitario indicado por el proyecto no requiere clave. |
| PhishTank | Feed de phishing verificado y consulta individual opcional. | Clave de aplicación para las funciones que la requieren. |
| URLhaus | Feed de hosts asociados con distribución de malware. | Auth-Key de abuse.ch para la descarga del feed hostfile. |
| Google Safe Browsing | Comprobación externa de amenazas conocidas. | API key y API habilitada. Su API tiene condiciones de uso no comercial. |
| VirusTotal | Consulta de reputación y estadísticas de motores de análisis. | API key. La API pública tiene cuotas y condiciones de uso específicas. |
| Phishing.Database | Señal de apoyo para revisión y generación de datos. | Feed público utilizado por el script. |
| Tranco | Referencia de popularidad de dominios legítimos para construir datos. | Descarga pública. No se utiliza como lista blanca dura. |

Documentación de proveedores:

- Google Safe Browsing: <https://developers.google.com/safe-browsing/reference/rest>
- VirusTotal: <https://docs.virustotal.com/reference/domain-info>
- PhishTank: <https://www.phishtank.org/developer_info.php>
- OpenPhish: <https://openphish.com/phishing_feeds.html>
- URLhaus: <https://urlhaus.abuse.ch/api/>

**Restricciones:** revisa las condiciones vigentes de cada proveedor antes de emplearlo. Google Safe Browsing API está destinada a uso no comercial; para escenarios comerciales Google indica revisar Web Risk. VirusTotal Community API tiene límites y no debe incorporarse a un producto comercial sin la autorización o licencia correspondiente.

### 5.1. Definir las variables de entorno

Las variables definidas con `$env:` existen en la ventana actual de PowerShell y son heredadas por los procesos que se inicien desde ella. Si abres una segunda ventana para otro servicio, vuelve a definir allí las variables que ese servicio necesite.

Ejemplo de configuración para una sesión de PowerShell (reemplaza los valores entre comillas):

```powershell
$env:GUARDDNS_API_KEY = "MISMA_CLAVE_INTERNA_CONFIGURADA_EN_PHP"
$env:GUARDDNS_LOG_API_KEY = "MISMA_CLAVE_DE_BITACORA_CONFIGURADA_EN_PHP"

$env:GUARDDNS_GOOGLE_SAFE_BROWSING_KEY = ""
$env:GUARDDNS_VIRUSTOTAL_KEY = ""
$env:GUARDDNS_PHISHTANK_KEY = ""
$env:GUARDNS_URLHAUS_AUTH_KEY = ""

$env:GUARDDNS_REPUTATION_TIMEOUT = "1.8"
$env:GUARDDNS_REPUTATION_TTL = "21600"
$env:GUARDDNS_REPUTATION_MIN_SCORE = "0.40"
$env:GUARDDNS_MODEL_BLOCK_MIN = "0.97"
$env:GUARDDNS_AI_TIMEOUT = "3.0"
$env:GUARDDNS_POLICY = "balanced"
```

Si no tienes una clave de un proveedor, deja su variable vacía o sin definir. El sistema lo identificará como no configurado. No confundas `GUARDDNS_API_KEY` (clave privada compartida entre FastAPI y el Gateway) con las claves de Google, VirusTotal o PhishTank.

> En el proyecto, los nombres `GUARDNS_URLHAUS_AUTH_KEY`, `GUARDNS_DNS_HOST` y `GUARDNS_DNS_PORT` están escritos así en el código. Conserva exactamente esa escritura al definirlos; no los cambies por variantes con una letra adicional.

### 5.2. Descargar las fuentes de datos

Esta operación es útil para actualizar las listas o preparar un reentrenamiento. No es obligatoria para abrir el panel ni para utilizar el modelo `.joblib` que ya viene en el ZIP.

Desde PowerShell, con las variables de proveedor correspondientes definidas:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service
.\.venv\Scripts\python.exe download_data.py
```

El programa crea `ml-service/data/raw/` y guarda las fuentes que consiga descargar. Si una fuente no está configurada o no responde, muestra un aviso y continúa con las demás.

### 5.3. Revisar la lista blanca

Abre:

```text
C:\xampp\htdocs\guarddns-xampp\ml-service\trusted_domains.txt
```

Esta lista es una lista blanca explícita administrada. Añade dominios únicamente después de verificar su titularidad y legitimidad. No agregues un dominio simplemente porque su nombre parezca conocido y no uses comodines para confiar en plataformas de alojamiento compartido.

---

## 6. Iniciar los servicios de GuardDNS

Para utilizar todas las funciones, inicia los servicios en este orden. Mantén abiertas las ventanas de PowerShell mientras uses el sistema.

### 6.1. Iniciar Apache y MySQL

Desde XAMPP Control Panel, comprueba que **Apache** y **MySQL** estén en ejecución.

Abre el panel:

```text
http://localhost/guarddns-xampp/
```

Comprueba la conexión PHP con la base de datos:

```text
http://localhost/guarddns-xampp/api/health.php
```

El resultado esperado contiene `ok: true`, `pdo_mysql: true` y `database: connected`.

### 6.2. Iniciar FastAPI (servicio IA)

En una ventana de PowerShell, define la misma clave de API que pusiste en `app/config.local.php` y las claves externas que hayas configurado:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service

$env:GUARDDNS_API_KEY = "MISMA_CLAVE_INTERNA_CONFIGURADA_EN_PHP"
$env:GUARDDNS_GOOGLE_SAFE_BROWSING_KEY = ""
$env:GUARDDNS_VIRUSTOTAL_KEY = ""
$env:GUARDDNS_PHISHTANK_KEY = ""
$env:GUARDDNS_REPUTATION_TIMEOUT = "1.8"
$env:GUARDDNS_REPUTATION_TTL = "21600"
$env:GUARDDNS_REPUTATION_MIN_SCORE = "0.40"
$env:GUARDDNS_MODEL_BLOCK_MIN = "0.97"

.\.venv\Scripts\python.exe -m uvicorn api_server:app --host 127.0.0.1 --port 8000
```

Deja esta ventana abierta. Comprueba el servicio en:

```text
http://127.0.0.1:8000/health
```

La respuesta debe incluir `status: ok` y la versión del modelo. El endpoint `/health` no requiere clave. Para revisar los feeds y proveedores configurados, abre otra ventana de PowerShell y ejecuta:

```powershell
$headers = @{ "X-API-Key" = "MISMA_CLAVE_INTERNA_CONFIGURADA_EN_PHP" }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/sources" -Headers $headers
```

El endpoint `/sources` requiere la clave interna.

### 6.3. Iniciar el DNS Gateway en modo de prueba (puerto 5353)

Abre una segunda ventana de PowerShell. Para esta primera comprobación, el puerto `5353` permite probar el Gateway sin cambiar todavía la configuración DNS de Windows.

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway

$env:GUARDNS_DNS_HOST = "127.0.0.1"
$env:GUARDNS_DNS_PORT = "5353"
$env:GUARDDNS_API_KEY = "MISMA_CLAVE_INTERNA_CONFIGURADA_EN_PHP"
$env:GUARDDNS_LOG_API_KEY = "MISMA_CLAVE_DE_BITACORA_CONFIGURADA_EN_PHP"
$env:GUARDDNS_AI_URL = "http://127.0.0.1:8000"
$env:GUARDDNS_AI_TIMEOUT = "3.0"
$env:GUARDDNS_POLICY = "balanced"
$env:GUARDDNS_UPSTREAM = "1.1.1.1:53,8.8.8.8:53"
$env:GUARDDNS_LOG_URL = "http://127.0.0.1/guarddns-xampp/api/log_dns.php"

.\.venv\Scripts\python.exe dns_gateway.py
```

Deja la ventana abierta. El Gateway debe indicar en la consola que está escuchando en `127.0.0.1:5353`.

### 6.4. Probar la resolución DNS en el puerto 5353

En una tercera ventana de PowerShell ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway
.\.venv\Scripts\python.exe test_dns.py example.com
```

Si el Gateway y los resolutores upstream responden, aparecerá una dirección IP para `example.com`. Esta prueba verifica que el Gateway resuelve consultas en `5353`; **todavía no significa que el navegador esté utilizándolo**.

---

## 7. Preparar una prueba de bloqueo segura

Antes de cambiar el DNS del equipo, comprueba que la página de alerta funciona. Utiliza un dominio ficticio reservado para pruebas, no un dominio de phishing activo.

### 7.1. Crear un dominio de laboratorio

1. Detén FastAPI con `CTRL + C`.
2. En la carpeta `ml-service`, crea `data\raw` si todavía no existe.
3. Crea o abre este archivo:

```text
C:\xampp\htdocs\guarddns-xampp\ml-service\data\raw\urlhaus.txt
```

4. Añade una línea con este dominio ficticio:

```text
guarddns-prueba.test
```

El archivo de prueba debe contener un dominio por línea. Si ya existen datos en ese archivo, conserva su contenido y añade el dominio de prueba en una línea nueva.

5. Inicia nuevamente FastAPI siguiendo el apartado 6.2. El servicio carga los feeds al arrancar; por eso debe reiniciarse después de añadir el dominio.
6. Reinicia el DNS Gateway si se encontraba ejecutándose, para limpiar las decisiones guardadas en su memoria.

**Por qué se realiza así:** el Gateway consulta primero a FastAPI. La lista de prueba debe estar visible para FastAPI para que la API responda `blocked`. La lista URLhaus local del Gateway funciona como respaldo cuando FastAPI no responde; una lista local exclusiva del Gateway no sustituye la decisión de FastAPI cuando este está disponible.

### 7.2. Confirmar el bloqueo en el puerto 5353

Con FastAPI y el Gateway ejecutándose, abre otra ventana de PowerShell y ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway
.\.venv\Scripts\python.exe test_dns.py guarddns-prueba.test
```

El resultado esperado es:

```text
Respuesta A: 127.0.0.1
Resultado: el gateway devolvió la IP de la pantalla de alerta.
```

Si devuelve otra dirección, revisa que el dominio esté escrito en `urlhaus.txt`, que FastAPI se haya reiniciado y que el Gateway esté consultando el puerto `8000` correcto.

---

## 8. Integrar GuardDNS con Brave, Opera GX o Google Chrome

### 8.1. Entender la conexión con el navegador

No es necesario descargar ni instalar una extensión de GuardDNS. La integración consiste en hacer que el navegador utilice el DNS del sistema operativo:

```text
Brave / Opera GX / Chrome
          │
          ▼
     DNS de Windows
          │
          ▼
  127.0.0.1:53 (GuardDNS)
          │
          ▼
 FastAPI + listas + Machine Learning
          │
     ┌────┴─────┐
     ▼          ▼
  Permitido   Bloqueado
     │          │
 DNS externo   127.0.0.1
                │
                ▼
         Apache / blocked.php
```

El navegador puede evitar el DNS de Windows cuando tiene activado DNS seguro (DoH), cuando utiliza una VPN o cuando una configuración de proxy/resolución propia altera el recorrido. Para esta prueba, desactiva temporalmente el DNS seguro del navegador y cualquier VPN que pueda desviar las consultas.

### 8.2. Cambiar el DNS de Windows a 127.0.0.1

**No realices este paso hasta que la prueba del puerto 5353 haya respondido correctamente.** Guarda una captura o anota la configuración DNS original del adaptador para restaurarla al terminar.

1. Presiona `Windows + R`.
2. Escribe `ncpa.cpl` y presiona Enter.
3. Identifica el adaptador que realmente estás utilizando, por ejemplo **Wi-Fi** o **Ethernet**.
4. Haz clic derecho sobre el adaptador y selecciona **Propiedades**.
5. Selecciona **Protocolo de Internet versión 4 (TCP/IPv4)** y pulsa **Propiedades**.
6. Anota o captura la configuración actual.
7. Selecciona **Usar las siguientes direcciones de servidor DNS**.
8. En **Servidor DNS preferido**, escribe:

```text
127.0.0.1
```

9. Durante esta prueba local, deja vacío el servidor DNS alternativo.
10. Acepta los cambios.

No dejes `127.0.0.1` como DNS si el Gateway está detenido. Si Windows tiene un DNS IPv6 personalizado, verifica que no esté desviando las consultas fuera del Gateway durante la prueba.

### 8.3. Iniciar el DNS Gateway en el puerto 53

El navegador y Windows utilizan el puerto DNS estándar `53`. Por ello, el Gateway debe cambiarse de `5353` a `53`.

1. Detén el DNS Gateway con `CTRL + C`.
2. Abre PowerShell **como administrador**.
3. Ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\dns-gateway

$env:GUARDNS_DNS_HOST = "127.0.0.1"
$env:GUARDNS_DNS_PORT = "53"
$env:GUARDDNS_API_KEY = "MISMA_CLAVE_INTERNA_CONFIGURADA_EN_PHP"
$env:GUARDDNS_LOG_API_KEY = "MISMA_CLAVE_DE_BITACORA_CONFIGURADA_EN_PHP"
$env:GUARDDNS_AI_URL = "http://127.0.0.1:8000"
$env:GUARDDNS_AI_TIMEOUT = "3.0"
$env:GUARDDNS_POLICY = "balanced"
$env:GUARDDNS_UPSTREAM = "1.1.1.1:53,8.8.8.8:53"
$env:GUARDDNS_LOG_URL = "http://127.0.0.1/guarddns-xampp/api/log_dns.php"

.\.venv\Scripts\python.exe dns_gateway.py
```

No cierres esta ventana. Si el puerto `53` está ocupado, no detengas procesos desconocidos. Identifica primero el programa que lo utiliza. Puedes consultar los procesos asociados al puerto desde PowerShell como administrador:

```powershell
Get-NetUDPEndpoint -LocalPort 53 -ErrorAction SilentlyContinue
```

No continúes si el Gateway no logra escuchar en el puerto `53`.

### 8.4. Comprobar el DNS local en Windows

Abre CMD o PowerShell y ejecuta:

```cmd
ipconfig /flushdns
nslookup example.com 127.0.0.1
```

Debe aparecer una respuesta DNS para `example.com`.

Después consulta el dominio de laboratorio:

```cmd
nslookup guarddns-prueba.test 127.0.0.1
```

El resultado debe contener `127.0.0.1`. Esto comprueba que Windows puede consultar el Gateway local y que el dominio de prueba está siendo bloqueado.

### 8.5. Configurar Brave

1. Abre Brave.
2. Escribe en la barra de direcciones:

```text
brave://settings/security
```

3. Busca la sección **Seguridad** y, dentro de las opciones avanzadas, localiza **Usar DNS seguro** o **Use secure DNS**.
4. Desactiva esa opción temporalmente para que Brave utilice el DNS configurado en Windows.
5. Cierra completamente Brave y vuelve a abrirlo.
6. En la barra de direcciones escribe:

```text
http://guarddns-prueba.test
```

Debe aparecer la página de advertencia de GuardDNS.

### 8.6. Configurar Google Chrome

1. Abre Google Chrome.
2. Escribe en la barra de direcciones:

```text
chrome://settings/security
```

3. Busca **Usar DNS seguro** o **Use secure DNS**.
4. Desactiva la opción temporalmente para que Chrome utilice el DNS de Windows.
5. Cierra completamente Chrome y vuelve a abrirlo.
6. Visita:

```text
http://guarddns-prueba.test
```

Debe aparecer la página de advertencia de GuardDNS.

### 8.7. Configurar Opera GX

1. Abre Opera GX.
2. Escribe en la barra de direcciones:

```text
opera://settings/system
```

3. Busca la opción **Use DNS-over-HTTPS instead of the system's DNS settings** o una traducción equivalente a **Usar DNS sobre HTTPS en lugar de la configuración DNS del sistema**.
4. Desactiva esa opción temporalmente.
5. Si Opera GX tiene activa su VPN integrada, desactívala durante la prueba para evitar que el tráfico utilice una ruta distinta.
6. Cierra completamente Opera GX y vuelve a abrirlo.
7. Visita:

```text
http://guarddns-prueba.test
```

Debe aparecer la página de advertencia de GuardDNS.

> Los nombres y la ubicación exacta de las opciones pueden variar según la versión y el idioma del navegador. Puedes pegar directamente las direcciones internas indicadas en la barra de direcciones para abrir las páginas de configuración.

### 8.8. ¿Cómo sé que la integración funcionó?

La prueba completa debe cumplir estas condiciones:

- `nslookup example.com 127.0.0.1` responde con una dirección IP normal.
- `nslookup guarddns-prueba.test 127.0.0.1` responde con `127.0.0.1`.
- El navegador muestra `blocked.php` cuando se abre `http://guarddns-prueba.test`.
- En la consola del Gateway se observa la consulta del dominio de laboratorio como bloqueada.
- Si MySQL y la clave de bitácora están correctamente configurados, la decisión aparece en el dashboard o en la tabla `analyses`.

**La prueba del dominio ficticio valida el recorrido DNS y la pantalla local. No demuestra por sí sola que el modelo haya detectado un phishing real.**

---

## 9. Uso del panel web

Con Apache, MySQL y FastAPI activos, abre:

```text
http://localhost/guarddns-xampp/
```

El panel contiene las siguientes funciones principales:

| Sección | Descripción |
|---|---|
| Dashboard | Presenta contadores y actividad reciente registrada por el sistema. |
| Analizar dominio | Permite introducir un dominio y consultar su clasificación y riesgo estimado. La prueba manual no cambia el DNS de Windows ni la configuración del navegador. |
| Bitácora | Muestra los resultados almacenados, diferenciando las consultas DNS automáticas y las pruebas manuales. |

La API PHP utiliza `api/test_domain.php` para guardar pruebas manuales en `domain_tests`. Las consultas que pasan por el Gateway se registran mediante `api/log_dns.php` en `analyses`.

### 9.1. Cómo interpretar los resultados

- **Confiable (`trusted`):** no se encontraron señales suficientes para elevar el riesgo según las reglas y datos disponibles.
- **Sospechoso (`suspicious`):** existen características o señales que requieren revisión, pero la política equilibrada no necesariamente bloquea el dominio.
- **Malicioso (`malicious`):** existe evidencia suficiente según las fuentes y reglas que utiliza el sistema para recomendar o aplicar el bloqueo.
- **Sin análisis (`fallback`):** el servicio IA no respondió; no significa que el dominio haya sido comprobado como seguro.

Un puntaje de riesgo es una estimación. Revisa siempre las fuentes, los motivos y la acción aplicada.

## 10. Actualizar datos y reentrenar el modelo (opcional)

No necesitas reentrenar el modelo para poner en marcha el proyecto: el ZIP ya incluye `ml-service/models/guarddns_model.joblib`. El reentrenamiento se realiza cuando se desea actualizar el conjunto de datos y generar el ensamble nuevo de tres clasificadores.

### 10.1. Construir el conjunto de datos

En PowerShell, después de instalar las dependencias y configurar las claves de las fuentes que correspondan:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service
.\.venv\Scripts\python.exe download_data.py
.\.venv\Scripts\python.exe build_dataset.py
```

El conjunto preparado se genera en:

```text
ml-service\data\dataset.csv
```

El proceso combina las fuentes disponibles, elimina duplicados, normaliza los dominios e incorpora los datos definidos por el proyecto. Algunas muestras sintéticas sirven para ampliar escenarios de prueba; no deben presentarse como incidentes reales ocurridos en Bolivia.

### 10.2. Hacer una copia de seguridad y entrenar

Antes del entrenamiento, detén FastAPI y guarda una copia de:

```text
ml-service\models\guarddns_model.joblib
ml-service\models\metrics.json
```

Luego ejecuta:

```powershell
cd C:\xampp\htdocs\guarddns-xampp\ml-service
.\.venv\Scripts\python.exe train.py
```

El proceso actualizado entrena:

1. TF-IDF de caracteres con Regresión Logística.
2. HistGradientBoostingClassifier.
3. ExtraTreesClassifier.

El ensamble promedia las probabilidades de los clasificadores y guarda el modelo y las métricas en `ml-service/models/`.

Revisa el archivo `metrics.json`. Evalúa especialmente la tasa de falsos positivos (FPR), la precisión y el recall en el umbral elegido para bloqueo. No sustituyas una versión anterior por una nueva sin comparar ambas con el mismo conjunto de prueba independiente.

Después del entrenamiento, inicia nuevamente FastAPI para que cargue el modelo generado.

### 10.3. Incorporar correcciones manuales

Las correcciones de la pantalla **Analizar dominio** se guardan como pendientes en `domain_feedback`. No se incorporan automáticamente al modelo.

Solo las etiquetas que hayan sido revisadas y exportadas con sus encabezados adecuados a:

```text
ml-service\data\raw\feedback_verified.csv
```

pueden ser utilizadas por el constructor de datos. Verifica la procedencia de cada dominio antes de aprobar una etiqueta; una opinión del usuario no basta como evidencia de que un dominio sea malicioso o legítimo.

---

## 11. Detener GuardDNS y restaurar la conexión normal

**Este procedimiento es obligatorio al terminar la prueba con DNS local.**

1. En Windows abre `Windows + R` → `ncpa.cpl`.
2. Abre las propiedades del adaptador de red que modificaste.
3. En IPv4, restaura la configuración DNS original que anotaste o capturaste antes de la prueba. Si originalmente se obtenía automáticamente, vuelve a seleccionar **Obtener la dirección del servidor DNS automáticamente**.
4. Acepta los cambios.
5. Ejecuta en CMD:

```cmd
ipconfig /flushdns
```

6. Detén el DNS Gateway con `CTRL + C`.
7. Si cambiaste DNS seguro en Brave, Chrome u Opera GX, vuelve a dejarlo como estaba antes de la prueba.
8. Elimina el dominio ficticio `guarddns-prueba.test` de `ml-service/data/raw/urlhaus.txt` y reinicia FastAPI para volver a cargar el feed sin esa entrada.
9. Elimina cualquier archivo de feed temporal que hayas creado para pruebas.
10. Detén Apache y MySQL desde XAMPP si ya no necesitas el dashboard.

**No dejes el DNS de Windows configurado como `127.0.0.1` cuando GuardDNS no esté ejecutándose en el puerto `53`.** De lo contrario, el equipo podría quedarse sin resolución DNS y no abrir páginas web.

---

## 12. Problemas frecuentes y soluciones

| Problema | Causa posible y solución |
|---|---|
| No abre `http://localhost/guarddns-xampp/` | Comprueba que Apache esté activo, que la carpeta esté dentro de `C:\xampp\htdocs` y que el nombre de la carpeta sea correcto. |
| `api/health.php` muestra `database: unavailable` | Inicia MySQL, verifica `pdo_mysql` y revisa las credenciales de `app/config.local.php`. |
| FastAPI no inicia | Revisa la instalación de `ml-service/requirements.txt`, la versión de scikit-learn y que exista el archivo `.joblib`. |
| FastAPI devuelve `401` | La clave enviada por el Gateway o PHP no coincide con `GUARDDNS_API_KEY` configurada al iniciar FastAPI. |
| `/sources` indica proveedores no configurados | Define las variables API correspondientes antes de iniciar FastAPI y reinicia el servicio. |
| El Gateway no responde en `5353` | Comprueba que el proceso `dns_gateway.py` esté abierto y que la prueba use el puerto `5353`. |
| El Gateway no puede iniciar en `53` | Abre PowerShell como administrador y comprueba si otro proceso ya utiliza el puerto. No detengas procesos desconocidos. |
| `nslookup` funciona, pero el navegador no bloquea | Comprueba que el DNS de Windows sea `127.0.0.1`, desactiva temporalmente el DNS seguro/DoH del navegador, cierra y vuelve a abrir el navegador y limpia la caché DNS. |
| El navegador sigue abriendo el dominio de prueba | Comprueba que `guarddns-prueba.test` esté en `ml-service/data/raw/urlhaus.txt`, reinicia FastAPI y el Gateway, y repite `nslookup` antes de abrir la página. |
| Se devuelve `127.0.0.1`, pero no aparece la alerta | Verifica Apache, `mod_rewrite`, `AllowOverride All` y que las reglas de `C:\xampp\htdocs\.htaccess` estén instaladas. Comprueba también `http://localhost/guarddns-xampp/blocked.php`. |
| Aparece error de certificado al abrir HTTPS | Es esperado en una prueba de redirección DNS: GuardDNS no intercepta TLS ni genera certificados para el dominio original. Usa `http://` para la prueba de laboratorio y no ignores advertencias de certificados. |
| No aparecen registros en la bitácora | Comprueba MySQL, `api/log_dns.php` y que `GUARDDNS_LOG_API_KEY` en el Gateway sea idéntica a `log_api_key` en `app/config.local.php`. |
| Un proveedor externo responde con error o límite | Revisa la API key, la cuota y las condiciones del proveedor. Un proveedor no disponible no debe interpretarse como una amenaza confirmada. |
| La conexión a Internet se pierde al cerrar GuardDNS | Restaura inmediatamente el DNS original del adaptador de Windows. No mantengas `127.0.0.1` como DNS con el Gateway detenido. |

---

## 13. Seguridad y recomendaciones

- Utiliza GuardDNS como laboratorio local mientras no se haya realizado una evaluación de seguridad y despliegue formal.
- Mantén FastAPI escuchando en `127.0.0.1`; no expongas el servicio de análisis directamente a Internet.
- No publiques claves, `app/config.local.php`, bases de datos ni archivos del modelo.
- No utilices la lista blanca para aprobar dominios sin comprobar su legitimidad.
- Actualiza las fuentes y revisa la vigencia de sus registros.
- Conserva una copia de seguridad antes de reentrenar y reemplazar el modelo.
- No declares que el sistema elimina el phishing por completo ni que sus métricas equivalen a una validación con tráfico real de Bolivia.
- Si se instala en más equipos, se necesita una configuración distinta: el Gateway deberá escuchar en una dirección de red accesible y deberán configurarse firewall y DNS de los clientes. No utilices `127.0.0.1` en otros dispositivos, porque esa dirección apunta al propio dispositivo y no al equipo servidor.

## 14. Lista de comprobación de la instalación

- [ ] ZIP extraído en `C:\xampp\htdocs\guarddns-xampp`.
- [ ] Apache y MySQL activos.
- [ ] Base `guarddns_demo` creada o migrada correctamente.
- [ ] `app/config.local.php` configurado y protegido.
- [ ] Clave interna de FastAPI igual en PHP, FastAPI y Gateway.
- [ ] Clave de bitácora igual en PHP y Gateway.
- [ ] Dependencias instaladas en `dns-gateway`.
- [ ] Dependencias instaladas en `ml-service`.
- [ ] `/api/health.php` responde correctamente.
- [ ] FastAPI responde en `/health`.
- [ ] Gateway responde en el puerto `5353`.
- [ ] Prueba `test_dns.py example.com` correcta.
- [ ] Dominio ficticio de laboratorio responde `127.0.0.1`.
- [ ] Gateway escucha en el puerto `53` antes de cambiar el DNS de Windows.
- [ ] DNS de Windows apunta temporalmente a `127.0.0.1`.
- [ ] DNS seguro/DoH desactivado temporalmente en el navegador.
- [ ] Brave, Opera GX o Chrome muestra `blocked.php` para el dominio de prueba.
- [ ] La bitácora registra las decisiones cuando MySQL y las claves están configurados.
- [ ] DNS de Windows y opciones del navegador restaurados al finalizar.
- [ ] Entrada ficticia de prueba eliminada.

---


