<?php
declare(strict_types=1);
require __DIR__ . '/../app/bootstrap.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function respond(int $status, array $body): never {
    http_response_code($status);
    echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    respond(405, ['ok' => false, 'error' => 'Método no permitido.']);
}

$config = app_config();
$expectedKey = (string)($config['log_api_key'] ?? '');
$receivedKey = (string)($_SERVER['HTTP_X_API_KEY'] ?? '');
if ($expectedKey === '') {
    error_log('[GuardDNS] GUARDDNS_LOG_API_KEY no está configurada.');
    respond(503, ['ok' => false, 'error' => 'La autenticación de la bitácora no está configurada.']);
}
if ($receivedKey === '' || !hash_equals($expectedKey, $receivedKey)) {
    respond(401, ['ok' => false, 'error' => 'No autorizado.']);
}

try {
    $raw = file_get_contents('php://input');
    if ($raw === false || strlen($raw) > 65536) {
        respond(413, ['ok' => false, 'error' => 'Solicitud vacía o demasiado grande.']);
    }

    $payload = json_decode($raw, true, 32, JSON_THROW_ON_ERROR);
    if (!is_array($payload)) {
        throw new InvalidArgumentException('El cuerpo debe ser un objeto JSON.');
    }

    $domain = normalize_domain((string)($payload['domain'] ?? ''));
    if ($domain === '') {
        throw new InvalidArgumentException('Dominio inválido.');
    }

    $classification = (string)($payload['classification'] ?? 'trusted');
    if (!in_array($classification, ['trusted', 'suspicious', 'malicious'], true)) {
        $classification = 'suspicious';
    }

    $action = (string)($payload['action'] ?? 'allowed');
    if (!in_array($action, ['allowed', 'blocked'], true)) {
        $action = 'allowed';
    }

    $source = (string)($payload['source'] ?? 'unknown');
    $allowedSources = ['model', 'allowlist', 'blocklist', 'urlhaus', 'fallback', 'unknown'];
    if (!in_array($source, $allowedSources, true)) {
        $source = 'unknown';
    }

    $score = max(0, min(100, (int)($payload['risk_score'] ?? 0)));
    $latency = (float)($payload['latency_ms'] ?? 0);
    if (!is_finite($latency)) {
        $latency = 0;
    }
    $latency = max(0, min(60000, $latency));

    $ageValue = $payload['domain_age_days'] ?? null;
    $domainAgeDays = null;
    if ($ageValue !== null && $ageValue !== '') {
        $domainAgeDays = max(0, min(65535, (int)$ageValue));
    }

    $registeredAt = null;
    $registeredRaw = $payload['registered_at'] ?? null;
    if (is_string($registeredRaw) && trim($registeredRaw) !== '') {
        try {
            $registeredAt = (new DateTimeImmutable($registeredRaw))
                ->setTimezone(new DateTimeZone('UTC'))
                ->format('Y-m-d H:i:s');
        } catch (Throwable $ignored) {
            $registeredAt = null;
        }
    }

    $reasons = $payload['reasons'] ?? [];
    if (!is_array($reasons)) {
        $reasons = [];
    }
    $reasons = array_slice(array_values(array_filter(
        $reasons,
        static fn($v) => is_string($v) && trim($v) !== ''
    )), 0, 20);

    $pdo = db();
    $insert = $pdo->prepare(
        'INSERT INTO analyses (domain, risk_score, classification, action, source, domain_age_days, registered_at, reasons_json, latency_ms)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
    );
    $insert->execute([
        $domain,
        $score,
        $classification,
        $action,
        $source,
        $domainAgeDays,
        $registeredAt,
        json_encode($reasons, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR),
        number_format($latency, 3, '.', ''),
    ]);

    respond(201, [
        'ok' => true,
        'data' => ['id' => (int)$pdo->lastInsertId(), 'domain' => $domain],
    ]);
} catch (InvalidArgumentException $e) {
    respond(422, ['ok' => false, 'error' => $e->getMessage()]);
} catch (JsonException $e) {
    respond(400, ['ok' => false, 'error' => 'JSON inválido.']);
} catch (Throwable $e) {
    // El detalle se conserva en el log de PHP, pero no se expone al cliente.
    error_log('[GuardDNS] No se pudo guardar análisis: ' . $e->getMessage());
    respond(500, ['ok' => false, 'error' => 'No fue posible registrar la decisión. Revisa el log de PHP y la conexión MySQL.']);
}
