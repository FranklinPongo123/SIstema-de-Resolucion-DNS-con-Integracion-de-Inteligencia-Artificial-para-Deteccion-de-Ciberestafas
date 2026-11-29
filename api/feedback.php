<?php
declare(strict_types=1);
require __DIR__ . '/../app/bootstrap.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, max-age=0');
header('X-Content-Type-Options: nosniff');

function feedback_respond(int $status, array $payload): never {
    http_response_code($status);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    feedback_respond(405, ['ok' => false, 'error' => 'Método no permitido.']);
}
$origin = (string)($_SERVER['HTTP_ORIGIN'] ?? '');
$host = preg_replace('/:\\d+$/', '', (string)($_SERVER['HTTP_HOST'] ?? ''));
if ($origin !== '' && strcasecmp((string)(parse_url($origin, PHP_URL_HOST) ?? ''), $host) !== 0) {
    feedback_respond(403, ['ok' => false, 'error' => 'Origen no permitido.']);
}
if (($_SERVER['HTTP_X_REQUESTED_WITH'] ?? '') !== 'XMLHttpRequest') {
    feedback_respond(403, ['ok' => false, 'error' => 'Solicitud no autorizada.']);
}
$raw = file_get_contents('php://input');
if ($raw === false || strlen($raw) > 2048) feedback_respond(413, ['ok' => false, 'error' => 'Solicitud demasiado grande.']);
try {
    $body = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
} catch (JsonException $e) {
    feedback_respond(400, ['ok' => false, 'error' => 'JSON inválido.']);
}
$testId = filter_var($body['test_id'] ?? null, FILTER_VALIDATE_INT);
$label = (string)($body['label'] ?? '');
if (!$testId || $testId < 1 || !in_array($label, ['trusted', 'malicious'], true)) {
    feedback_respond(422, ['ok' => false, 'error' => 'Datos de retroalimentación no válidos.']);
}
try {
    $pdo = db();
    $find = $pdo->prepare('SELECT domain,classification,risk_score FROM domain_tests WHERE id=?');
    $find->execute([$testId]);
    $test = $find->fetch();
    if (!$test) feedback_respond(404, ['ok' => false, 'error' => 'No se encontró el análisis.']);

    $save = $pdo->prepare(
        'INSERT INTO domain_feedback (test_id,domain,predicted_classification,predicted_score,label,reviewed,used_for_training)
         VALUES (?,?,?,?,?,0,0)
         ON DUPLICATE KEY UPDATE label=VALUES(label),reviewed=0,used_for_training=0,reviewed_at=NULL,created_at=CURRENT_TIMESTAMP'
    );
    $save->execute([$testId, $test['domain'], $test['classification'], (int)$test['risk_score'], $label]);
    feedback_respond(201, ['ok' => true, 'message' => 'Retroalimentación guardada para revisión.']);
} catch (Throwable $e) {
    error_log('[GuardDNS feedback] ' . $e->getMessage());
    feedback_respond(500, ['ok' => false, 'error' => 'No se pudo guardar la retroalimentación.']);
}
