<?php
declare(strict_types=1);
require_once __DIR__ . '/app/bootstrap.php';

// El navegador conserva el dominio original en HTTP_HOST aunque DNS lo haya
// resuelto a la IP local de la pantalla de advertencia.
$rawHost = (string)($_SERVER['HTTP_HOST'] ?? '');
$domainValue = normalize_domain($rawHost);
$domain = $domainValue !== '' ? $domainValue : 'dominio solicitado';
$score = null;
$domainAgeDays = null;
$registeredAt = null;
$reasons = [];
$analysisFound = false;
$dbUnavailable = false;

if ($domainValue !== '') {
    try {
        $stmt = db()->prepare(
            "SELECT risk_score, domain_age_days, registered_at, reasons_json
               FROM analyses
              WHERE domain = ? AND action = 'blocked'
              ORDER BY id DESC
              LIMIT 1"
        );
        $stmt->execute([$domainValue]);
        $row = $stmt->fetch();
        if (is_array($row)) {
            $analysisFound = true;
            $score = (int)$row['risk_score'];
            $domainAgeDays = $row['domain_age_days'] !== null ? (int)$row['domain_age_days'] : null;
            $registeredAt = $row['registered_at'] !== null ? (string)$row['registered_at'] : null;
            $reasons = decode_reasons((string)($row['reasons_json'] ?? ''));
        }
    } catch (Throwable $e) {
        // La alerta debe mostrarse incluso cuando MySQL/PDO no esté disponible.
        $dbUnavailable = true;
        error_log('[GuardDNS] La pantalla de bloqueo no pudo consultar la bitácora: ' . $e->getMessage());
    }
}

if (!headers_sent()) {
    http_response_code(403);
    header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');
    header('Pragma: no-cache');
    header('X-Content-Type-Options: nosniff');
    header('X-Frame-Options: DENY');
    header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'");
}
?>
<!doctype html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta name="robots" content="noindex,nofollow">
    <title>Sitio bloqueado · GuardDNS</title>
    <style>
        :root{color-scheme:light;--red:#b3202c;--red-dark:#a31825;--ink:#203447;--muted:#5c7080;--pale:#fff0f0}
        *{box-sizing:border-box}
        body{margin:0;min-height:100vh;padding:24px;background:var(--red);color:#fff;font-family:Arial,Helvetica,sans-serif;display:grid;place-items:center}
        .card{width:min(100%,680px);background:#fff;color:var(--ink);border-radius:18px;padding:clamp(24px,5vw,40px);box-shadow:0 16px 46px #0004}
        .icon{width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:var(--pale);color:#c94c57;font-size:38px;font-weight:800}
        .eyebrow{color:#c94c57;font-size:12px;font-weight:800;letter-spacing:1.15px;margin:18px 0 8px}
        h1{font-size:clamp(25px,4vw,32px);line-height:1.15;margin:0 0 14px}
        p,li{color:var(--muted);line-height:1.65;font-size:15px}
        .domain{margin:16px 0;background:var(--pale);color:#a83f49;padding:13px 15px;border-radius:9px;overflow-wrap:anywhere;font-weight:800}
        .risk{display:inline-flex;margin:0 0 8px;background:#c94c57;color:#fff;border-radius:99px;padding:7px 13px;font-size:13px;font-weight:800}
        h2{font-size:16px;margin:22px 0 6px}
        ul{padding-left:21px;margin-top:7px}
        .note{border-left:4px solid #087f8c;background:#eef8f7;padding:13px 16px;margin-top:22px;color:#405b66;font-size:13px;line-height:1.6}
        .small{font-size:12px;color:#738492}
        @media(max-width:480px){body{padding:12px}.card{padding:23px 19px;border-radius:14px}}
    </style>
</head>
<body>
<main class="card" role="alert" aria-live="assertive">
    <div class="icon" aria-hidden="true">!</div>
    <div class="eyebrow">POSIBLE ESTAFA · PROTECCIÓN GUARDDNS</div>
    <h1>No continúes: sitio bloqueado</h1>
    <p>GuardDNS identificó este dominio como potencialmente peligroso. Por seguridad, la solicitud no se dirigió al sitio original:</p>
    <div class="domain"><?= h($domain) ?></div>

    <?php if ($score !== null): ?>
        <span class="risk">Puntaje de riesgo: <?= h((string)$score) ?>/100</span>
    <?php endif; ?>
    <?php if ($domainAgeDays !== null): ?>
        <p class="small">Antigüedad del dominio: <b><?= h((string)$domainAgeDays) ?> días</b><?php if ($registeredAt): ?> · Fecha de registro RDAP: <?= h(date('d/m/Y', strtotime($registeredAt))) ?><?php endif; ?></p>
    <?php endif; ?>

    <?php if ($reasons): ?>
        <h2>¿Por qué se bloqueó?</h2>
        <ul>
            <?php foreach ($reasons as $reason): ?>
                <li><?= h($reason) ?></li>
            <?php endforeach; ?>
        </ul>
    <?php elseif (!$analysisFound): ?>
        <p class="small">
            <?php if ($dbUnavailable): ?>
                La alerta se muestra, pero no se pudo consultar el detalle del análisis en la base de datos.
            <?php else: ?>
                No hay detalles de análisis disponibles para esta solicitud.
            <?php endif; ?>
        </p>
    <?php endif; ?>

    <h2>Qué hacer</h2>
    <ul>
        <li>No ingreses contraseñas, códigos de verificación ni datos bancarios.</li>
        <li>Confirma cualquier solicitud con la institución mediante un canal oficial.</li>
        <li>Escribe manualmente la dirección oficial en el navegador.</li>
    </ul>
    <div class="note">Esta alerta es una medida preventiva y puede presentar falsos positivos. Si consideras que el dominio es legítimo, comunícalo al administrador de la red para su revisión.</div>
</main>
</body>
</html>
