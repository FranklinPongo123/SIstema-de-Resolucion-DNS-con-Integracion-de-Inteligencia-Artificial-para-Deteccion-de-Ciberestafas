<?php
declare(strict_types=1);
require __DIR__ . '/app/bootstrap.php';

$requestHost = strtolower((string)($_SERVER['HTTP_HOST'] ?? ''));
$requestHost = preg_replace('/:\\d+$/', '', $requestHost) ?? $requestHost;
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'GET'
    && $requestHost !== ''
    && !in_array($requestHost, ['localhost', '127.0.0.1', '::1'], true)
    && str_contains($requestHost, '.')) {
    try {
        $normalizedHost = normalize_domain($requestHost);
        if ($normalizedHost !== '') {
            $stmt = db()->prepare(
                "SELECT COUNT(*) FROM analyses
                 WHERE domain = ? AND action = 'blocked'
                   AND created_at >= (NOW() - INTERVAL 2 MINUTE)"
            );
            $stmt->execute([$normalizedHost]);
            if ((int)$stmt->fetchColumn() > 0) {
                require __DIR__ . '/blocked.php';
                exit;
            }
        }
    } catch (Throwable $e) {
        error_log('[GuardDNS] No fue posible comprobar el dominio solicitado: ' . $e->getMessage());
    }
}

$page = (string)($_GET['page'] ?? 'dashboard');
$allowedPages = ['dashboard', 'analyze', 'activity'];
if (!in_array($page, $allowedPages, true)) {
    $page = 'dashboard';
}

function count_query(PDO $pdo, string $sql): int {
    return (int)$pdo->query($sql)->fetchColumn();
}

function page_title(string $page): string {
    return [
        'dashboard' => 'Dashboard',
        'analyze' => 'Analizar dominio',
        'activity' => 'Bitácora DNS',
    ][$page] ?? 'GuardDNS';
}

function risk_class(int $score): string {
    if ($score >= 80) return 'risk-high';
    if ($score >= 60) return 'risk-medium';
    return 'risk-low';
}

function render_reasons(?string $json, int $limit = 2): string {
    $reasons = decode_reasons($json);
    if (!$reasons) return '<span class="muted">Sin motivos registrados</span>';
    $visible = array_slice($reasons, 0, $limit);
    $html = '<ul class="reason-list">';
    foreach ($visible as $reason) {
        $html .= '<li>' . h($reason) . '</li>';
    }
    $html .= '</ul>';
    if (count($reasons) > $limit) {
        $html .= '<span class="muted">+' . (count($reasons) - $limit) . ' más</span>';
    }
    return $html;
}

try {
    $pdo = db();
} catch (Throwable $e) {
    $setupError = $e->getMessage();
    error_log('[GuardDNS] Panel sin conexión a base de datos: ' . $e->getMessage());
}
?>
<!doctype html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title><?= h(page_title($page)) ?> · GuardDNS</title>
    <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<div class="app-shell">
    <aside class="sidebar">
        <a class="brand" href="index.php"><span class="brand-mark">G</span><span><b>GuardDNS</b><small>DNS · IA AUXILIAR</small></span></a>
        <nav aria-label="Navegación principal">
            <a class="nav-link <?= $page === 'dashboard' ? 'active' : '' ?>" href="index.php"><span class="nav-icon">▦</span>Dashboard</a>
            <a class="nav-link <?= $page === 'analyze' ? 'active' : '' ?>" href="index.php?page=analyze"><span class="nav-icon">⌕</span>Analizar dominio</a>
            <a class="nav-link <?= $page === 'activity' ? 'active' : '' ?>" href="index.php?page=activity"><span class="nav-icon">◷</span>Bitácora DNS</a>
        </nav>
    </aside>

    <main class="main-area">
        <header class="topbar">
            <div class="crumb">GuardDNS <span>/</span> <?= h(page_title($page)) ?></div>
        </header>

        <section class="content">
        <?php if (isset($setupError)): ?>
            <div class="setup-card">
                <div class="setup-icon">⚙</div>
                <h1>Base de datos no disponible</h1>
                <p>Inicia MySQL e importa <code>database/schema.sql</code>. Si ya tienes una instalación anterior, aplica <code>database/migrate_v3.sql</code>.</p>
                <p class="muted">Detalle técnico registrado en el log de PHP.</p>
            </div>

        <?php elseif ($page === 'dashboard'): ?>
            <?php
            // Los indicadores incluyen tanto las consultas DNS automáticas como las pruebas manuales.
            $total = count_query($pdo, 'SELECT (SELECT COUNT(*) FROM analyses) + (SELECT COUNT(*) FROM domain_tests)');
            $blocked = count_query($pdo, "SELECT (SELECT COUNT(*) FROM analyses WHERE action = 'blocked') + (SELECT COUNT(*) FROM domain_tests WHERE suggested_action = 'blocked')");
            $allowed = count_query($pdo, "SELECT (SELECT COUNT(*) FROM analyses WHERE action = 'allowed') + (SELECT COUNT(*) FROM domain_tests WHERE suggested_action = 'allowed')");
            $latest = $pdo->query("SELECT * FROM (SELECT domain,risk_score,classification,action,source,created_at,'DNS automático' AS tipo_registro FROM analyses UNION ALL SELECT domain,risk_score,classification,suggested_action AS action,source,created_at,'Prueba manual' AS tipo_registro FROM domain_tests) actividad ORDER BY created_at DESC LIMIT 8")->fetchAll();
            ?>
            <div class="page-heading compact-heading"><div><h1>Dashboard</h1></div></div>
            <div class="stat-grid">
                <article class="stat-card"><div class="stat-top"><span>Consultas totales</span><span class="stat-icon blue">⌕</span></div><strong><?= number_format($total) ?></strong></article>
                <article class="stat-card"><div class="stat-top"><span>Bloqueos</span><span class="stat-icon red">⛨</span></div><strong><?= number_format($blocked) ?></strong></article>
                <article class="stat-card"><div class="stat-top"><span>Permitidas</span><span class="stat-icon green">✓</span></div><strong><?= number_format($allowed) ?></strong></article>
            </div>
            <div class="section-head dashboard-section-head"><div><h2>Actividad reciente</h2></div><a class="text-link" href="index.php?page=activity">Ver bitácora →</a></div>
            <div class="table-wrap"><table class="dashboard-table"><thead><tr><th>TIPO</th><th>DOMINIO</th><th>CLASIFICACIÓN</th><th>RIESGO</th><th>ACCIÓN</th><th>FECHA</th></tr></thead><tbody>
                <?php if (!$latest): ?><tr><td colspan="6" class="empty-cell">Sin dominios registrados.</td></tr><?php endif; ?>
                <?php foreach ($latest as $row): ?>
                    <tr>
                        <td><span class="source-label"><?= h((string)$row['tipo_registro']) ?></span></td>
                        <td><b><?= h((string)$row['domain']) ?></b></td>
                        <td><?= badge((string)$row['classification'], (string)$row['source']) ?></td>
                        <td><span class="risk-score <?= risk_class((int)$row['risk_score']) ?>"><?= (int)$row['risk_score'] ?>%</span></td>
                        <td><?= $row['action'] === 'blocked' ? '<span class="action-block">Bloqueado</span>' : '<span class="action-allow">Permitido</span>' ?></td>
                        <td class="muted"><?= h(date('d/m/Y H:i', strtotime((string)$row['created_at']))) ?></td>
                    </tr>
                <?php endforeach; ?>
            </tbody></table></div>

        <?php elseif ($page === 'analyze'): ?>
            <div class="page-heading compact-heading"><div><h1>Analizar dominio</h1></div><a class="text-link" href="index.php?page=activity">Ver bitácora →</a></div>
            <section class="panel domain-test-panel" aria-labelledby="domain-test-title">
                <div class="panel-head"><div class="panel-symbol">⌕</div><div><h2 id="domain-test-title">Nueva consulta</h2></div></div>
                <form id="domain-test-form" class="analysis-form" autocomplete="off">
                    <label for="domain">Dominio</label>
                    <div class="input-row"><input id="domain" name="domain" type="text" placeholder="ejemplo.com" maxlength="253" required spellcheck="false" autocapitalize="none"><button class="button button-primary" id="domain-test-submit" type="submit">Analizar</button></div>
                </form>
                <div id="domain-test-status" class="test-status" role="status" aria-live="polite">Listo para analizar.</div>
                <div id="domain-test-result" class="test-result" hidden></div>
            </section>
            <p class="analysis-note">Las pruebas se guardan en el historial y no modifican la configuración DNS del equipo.</p>

        <?php elseif ($page === 'activity'): ?>
            <?php
            // Une las consultas DNS automáticas (analyses) y las pruebas manuales (domain_tests).
            // La columna tipo_registro permite distinguir el origen sin separar el historial.
            $logs = $pdo->query("
                SELECT * FROM (
                    SELECT a.id, a.domain, a.risk_score, a.classification, a.action, a.source,
                           a.domain_age_days, a.registered_at, a.reasons_json, a.latency_ms,
                           a.created_at, 'DNS automático' AS tipo_registro, NULL AS feedback_label, NULL AS reviewed
                    FROM analyses a
                    UNION ALL
                    SELECT t.id, t.domain, t.risk_score, t.classification, t.suggested_action AS action, t.source,
                           NULL AS domain_age_days, NULL AS registered_at, t.reasons_json, t.latency_ms,
                           t.created_at, 'Prueba manual' AS tipo_registro, f.label AS feedback_label, f.reviewed
                    FROM domain_tests t
                    LEFT JOIN domain_feedback f ON f.test_id = t.id
                ) historial
                ORDER BY created_at DESC LIMIT 500
            ")->fetchAll();
            ?>
            <div class="page-heading compact-heading"><div><h1>Bitácora</h1></div><span class="count-chip"><?= count($logs) ?> registros</span></div>
            <div class="table-wrap"><table><thead><tr><th>FECHA Y HORA</th><th>TIPO</th><th>DOMINIO</th><th>RESULTADO</th><th>RIESGO</th><th>ACCIÓN</th><th>FUENTE IA</th><th>RETROALIMENTACIÓN</th></tr></thead><tbody>
                <?php if (!$logs): ?><tr><td colspan="8" class="empty-cell">Sin dominios registrados. Realiza una prueba manual o inicia el DNS Gateway.</td></tr><?php endif; ?>
                <?php foreach ($logs as $row): ?>
                    <tr>
                        <td class="muted"><?= h(date('d/m/Y H:i:s', strtotime((string)$row['created_at']))) ?></td>
                        <td><span class="source-label"><?= h((string)$row['tipo_registro']) ?></span></td>
                        <td><b><?= h((string)$row['domain']) ?></b></td>
                        <td><?= badge((string)$row['classification'], (string)$row['source']) ?></td>
                        <td><span class="risk-score <?= risk_class((int)$row['risk_score']) ?>"><?= (int)$row['risk_score'] ?>%</span></td>
                        <td><?= $row['action'] === 'blocked' ? '<span class="action-block">Bloqueado</span>' : '<span class="action-allow">Permitido</span>' ?></td>
                        <td><?= h(source_label((string)$row['source'])) ?></td>
                        <td><?php if ($row['feedback_label']): ?><?= $row['feedback_label'] === 'malicious' ? 'Reportado como phishing' : 'Marcado como seguro' ?><?= (int)$row['reviewed'] === 1 ? ' · Revisado' : ' · Pendiente' ?><?php elseif ($row['tipo_registro'] === 'Prueba manual'): ?><span class="muted">Sin enviar</span><?php else: ?><span class="muted">—</span><?php endif; ?></td>
                    </tr>
                <?php endforeach; ?>
            </tbody></table></div>
        <?php endif; ?>
        </section>
    </main>
</div>
<script src="assets/app.js"></script>
</body>
</html>
