<?php
declare(strict_types=1);
require __DIR__ . '/../app/bootstrap.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

try {
    $drivers = PDO::getAvailableDrivers();
    if (!in_array('mysql', $drivers, true)) {
        throw new RuntimeException('El controlador PDO MySQL no está habilitado en PHP.');
    }
    db()->query('SELECT 1');
    echo json_encode([
        'ok' => true,
        'php' => PHP_VERSION,
        'pdo_mysql' => true,
        'database' => 'connected',
    ], JSON_UNESCAPED_UNICODE);
} catch (Throwable $e) {
    http_response_code(503);
    error_log('[GuardDNS] Health check: ' . $e->getMessage());
    echo json_encode([
        'ok' => false,
        'php' => PHP_VERSION,
        'pdo_mysql' => in_array('mysql', PDO::getAvailableDrivers(), true),
        'database' => 'unavailable',
        'message' => 'Verifica la extensión pdo_mysql, MySQL y app/config.php.',
    ], JSON_UNESCAPED_UNICODE);
}
