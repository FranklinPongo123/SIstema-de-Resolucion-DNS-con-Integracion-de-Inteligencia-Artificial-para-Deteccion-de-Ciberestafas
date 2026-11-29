<?php
declare(strict_types=1);

date_default_timezone_set('America/La_Paz');

function app_config(): array {
    static $config = null;
    if ($config === null) {
        $config = require __DIR__ . '/config.php';
    }
    return $config;
}

function db(): PDO {
    static $pdo = null;
    if ($pdo instanceof PDO) {
        return $pdo;
    }

    $config = app_config();
    $dsn = sprintf(
        'mysql:host=%s;port=%s;dbname=%s;charset=utf8mb4',
        $config['db_host'],
        $config['db_port'],
        $config['db_name']
    );

    $pdo = new PDO($dsn, $config['db_user'], $config['db_pass'], [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES => false,
        PDO::ATTR_TIMEOUT => 3,
    ]);

    return $pdo;
}

function h(?string $value): string {
    return htmlspecialchars((string)$value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function badge(string $classification, string $source = ''): string {
    if ($source === 'fallback') {
        return '<span class="badge badge-suspicious">Sin análisis</span>';
    }

    $badges = [
        'trusted' => ['Confiable', 'badge-trusted'],
        'suspicious' => ['Sospechoso', 'badge-suspicious'],
        'malicious' => ['Malicioso', 'badge-malicious'],
    ];
    [$label, $class] = $badges[$classification] ?? ['Sin clasificar', 'badge-suspicious'];
    return '<span class="badge ' . $class . '">' . h($label) . '</span>';
}

function source_label(string $source): string {
    return [
        'model' => 'Modelo ML',
        'model_review' => 'ML: revisión',
        'reputation' => 'Reputación externa',
        'openphish' => 'OpenPhish',
        'phishtank' => 'PhishTank',
        'allowlist' => 'Lista blanca',
        'blocklist' => 'Lista negra',
        'urlhaus' => 'URLhaus',
        'fallback' => 'Sin análisis',
    ][$source] ?? 'No especificada';
}

function decode_reasons(?string $json): array {
    if (!$json) {
        return [];
    }
    try {
        $value = json_decode($json, true, 512, JSON_THROW_ON_ERROR);
    } catch (JsonException $e) {
        return [];
    }
    if (!is_array($value)) {
        return [];
    }
    return array_values(array_filter($value, static fn($v) => is_string($v) && trim($v) !== ''));
}

function normalize_domain(string $input): string {
    $input = trim($input);
    if ($input === '' || strlen($input) > 2048) {
        return '';
    }

    if (preg_match('~^[a-z][a-z0-9+.-]*://~i', $input)) {
        $host = parse_url($input, PHP_URL_HOST);
        if (!is_string($host)) {
            return '';
        }
    } else {
        $host = preg_split('~[/\?#]~', $input, 2)[0] ?? '';
        // Acepta host:puerto y elimina el puerto. Las IPv6 entre corchetes no
        // son dominios analizables por el modelo y se rechazan más abajo.
        if (substr_count($host, ':') === 1) {
            $host = explode(':', $host, 2)[0];
        }
    }

    $host = strtolower(rtrim(trim($host, " .\t\n\r\0\x0B"), '.'));
    if ($host === '' || strlen($host) > 253 || preg_match('/[^a-z0-9.\-]/', $host)) {
        return '';
    }

    foreach (explode('.', $host) as $label) {
        if ($label === '' || strlen($label) > 63 || !preg_match('/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/', $label)) {
            return '';
        }
    }
    return $host;
}
