<?php
declare(strict_types=1);
require __DIR__ . '/../app/bootstrap.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, max-age=0');
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: same-origin');

function test_respond(int $status, array $payload): never {
    http_response_code($status);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    test_respond(405, ['ok' => false, 'error' => 'Método no permitido.']);
}
$origin = (string)($_SERVER['HTTP_ORIGIN'] ?? '');
$host = (string)($_SERVER['HTTP_HOST'] ?? '');
if ($origin !== '') {
    $originHost = (string)(parse_url($origin, PHP_URL_HOST) ?? '');
    if ($originHost === '' || strcasecmp($originHost, preg_replace('/:\\d+$/', '', $host)) !== 0) {
        test_respond(403, ['ok' => false, 'error' => 'Origen no permitido.']);
    }
}
if (($_SERVER['HTTP_X_REQUESTED_WITH'] ?? '') !== 'XMLHttpRequest') {
    test_respond(403, ['ok' => false, 'error' => 'Solicitud no autorizada.']);
}
$config = app_config();
$apiKey = trim((string)($config['ml_api_key'] ?? ''));
$apiBase = rtrim((string)($config['ml_api_url'] ?? 'http://127.0.0.1:8000'), '/');
if ($apiKey === '') {
    test_respond(503, ['ok' => false, 'error' => 'Configura la clave de acceso del motor IA en app/config.php.']);
}
$raw = file_get_contents('php://input');
if ($raw === false || strlen($raw) > 4096) {
    test_respond(413, ['ok' => false, 'error' => 'Solicitud vacía o demasiado grande.']);
}
try {
    $body = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
} catch (JsonException $e) {
    test_respond(400, ['ok' => false, 'error' => 'JSON inválido.']);
}
$domain = normalize_domain((string)($body['domain'] ?? ''));
if ($domain === '' || !str_contains($domain, '.')) {
    test_respond(422, ['ok' => false, 'error' => 'Introduce un dominio válido, por ejemplo ejemplo.com.']);
}
$payload = json_encode(['domain' => $domain], JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
$url = $apiBase . '/test';
$responseBody = false;
$status = 0;
if (function_exists('curl_init')) {
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => $payload,
        CURLOPT_HTTPHEADER => ['Content-Type: application/json', 'X-API-Key: ' . $apiKey],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_CONNECTTIMEOUT => 2,
        CURLOPT_TIMEOUT => 8,
    ]);
    $responseBody = curl_exec($ch);
    $status = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $curlError = curl_error($ch);
    curl_close($ch);
    if ($responseBody === false) error_log('[GuardDNS test] cURL: ' . $curlError);
} else {
    $context = stream_context_create(['http' => [
        'method' => 'POST',
        'header' => "Content-Type: application/json\r\nX-API-Key: {$apiKey}\r\n",
        'content' => $payload,
        'timeout' => 8,
        'ignore_errors' => true,
    ]]);
    $responseBody = @file_get_contents($url, false, $context);
    foreach (($http_response_header ?? []) as $headerLine) {
        if (preg_match('/^HTTP\\/\\S+\\s+(\\d{3})/', $headerLine, $m)) $status = (int)$m[1];
    }
}
if (!is_string($responseBody) || $responseBody === '') {
    test_respond(502, ['ok' => false, 'error' => 'No se pudo contactar con el servicio de IA. Verifica que esté iniciado en 127.0.0.1:8000.']);
}
$data = json_decode($responseBody, true);
if (!is_array($data) || $status < 200 || $status >= 300) {
    $detail = is_array($data) ? (string)($data['detail'] ?? 'Respuesta no válida del motor IA.') : 'Respuesta no válida del motor IA.';
    test_respond($status >= 400 && $status < 500 ? $status : 502, ['ok' => false, 'error' => $detail]);
}

try {
    $classification = (string)($data['classification'] ?? 'suspicious');
    if (!in_array($classification, ['trusted', 'suspicious', 'malicious'], true)) $classification = 'suspicious';
    $suggestedAction = (string)($data['action'] ?? 'allowed') === 'blocked' ? 'blocked' : 'allowed';
    $source = (string)($data['source'] ?? 'model');
    if (!in_array($source, ['model', 'model_review', 'reputation', 'allowlist', 'blocklist', 'urlhaus', 'openphish', 'phishtank', 'fallback', 'unknown'], true)) $source = 'unknown';
    $score = max(0, min(100, (int)($data['risk_score'] ?? 0)));
    $latency = (float)($data['latency_ms'] ?? 0);
    if (!is_finite($latency)) $latency = 0.0;
    $latency = max(0, min(60000, $latency));
    $reasons = $data['reasons'] ?? [];
    if (!is_array($reasons)) $reasons = [];
    $reasons = array_slice(array_values(array_filter($reasons, static fn($v) => is_string($v) && trim($v) !== '')), 0, 20);

    $pdo = db();
    $insert = $pdo->prepare(
        'INSERT INTO domain_tests (domain,risk_score,classification,suggested_action,source,reasons_json,latency_ms)
         VALUES (?,?,?,?,?,?,?)'
    );
    $insert->execute([
        $domain,
        $score,
        $classification,
        $suggestedAction,
        $source,
        json_encode($reasons, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR),
        number_format($latency, 3, '.', ''),
    ]);
    $data['domain'] = $domain;
    $data['risk_score'] = $score;
    $data['classification'] = $classification;
    $data['source'] = $source;
    $data['action'] = $suggestedAction;
    $data['test_id'] = (int)$pdo->lastInsertId();
    $data['saved'] = true;
    test_respond(200, ['ok' => true, 'result' => $data]);
} catch (Throwable $e) {
    error_log('[GuardDNS test] No se pudo guardar el análisis: ' . $e->getMessage());
    test_respond(500, ['ok' => false, 'error' => 'El análisis terminó, pero no se pudo guardar. Aplica database/migrate_v3.sql y verifica MySQL.']);
}
