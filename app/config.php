<?php
declare(strict_types=1);

// Configuración local para XAMPP. Las variables de entorno tienen prioridad.
$config = [
    'db_host' => getenv('GUARDDNS_DB_HOST') ?: '127.0.0.1',
    'db_port' => getenv('GUARDDNS_DB_PORT') ?: '3306',
    'db_name' => getenv('GUARDDNS_DB_NAME') ?: 'guarddns_demo',
    'db_user' => getenv('GUARDDNS_DB_USER') ?: 'root',
    'db_pass' => getenv('GUARDDNS_DB_PASS') !== false ? (string)getenv('GUARDDNS_DB_PASS') : '',
    // Clave compartida con FastAPI; nunca se envía al navegador.
    'ml_api_url' => getenv('GUARDDNS_ML_API_URL') ?: 'http://127.0.0.1:8000',
    'ml_api_key' => getenv('GUARDDNS_API_KEY') ?: '',
    // Debe configurarse con el mismo valor en el gateway Python.
    'log_api_key' => getenv('GUARDDNS_LOG_API_KEY') ?: '',
];

// Configuración privada opcional: crea config.local.php a partir del ejemplo.
$localFile = __DIR__ . '/config.local.php';
if (is_file($localFile)) {
    $localConfig = require $localFile;
    if (is_array($localConfig)) {
        $config = array_merge($config, $localConfig);
    }
}
return $config;
