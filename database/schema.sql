CREATE DATABASE IF NOT EXISTS guarddns_demo
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE guarddns_demo;

CREATE TABLE IF NOT EXISTS analyses (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  domain VARCHAR(253) NOT NULL,
  risk_score TINYINT UNSIGNED NOT NULL DEFAULT 0,
  classification ENUM('trusted','suspicious','malicious') NOT NULL,
  action ENUM('allowed','blocked') NOT NULL,
  source VARCHAR(32) NOT NULL DEFAULT 'unknown',
  domain_age_days SMALLINT UNSIGNED NULL,
  registered_at DATETIME NULL,
  reasons_json JSON NOT NULL,
  latency_ms DECIMAL(10,3) NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_analyses_created (created_at),
  INDEX idx_analyses_classification (classification),
  INDEX idx_analyses_domain_action (domain, action, created_at),
  INDEX idx_analyses_source (source)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Pruebas manuales realizadas desde la sección «Analizar dominio».
CREATE TABLE IF NOT EXISTS domain_tests (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  domain VARCHAR(253) NOT NULL,
  risk_score TINYINT UNSIGNED NOT NULL DEFAULT 0,
  classification ENUM('trusted','suspicious','malicious') NOT NULL,
  suggested_action ENUM('allowed','blocked') NOT NULL DEFAULT 'allowed',
  source VARCHAR(32) NOT NULL DEFAULT 'unknown',
  reasons_json JSON NOT NULL,
  latency_ms DECIMAL(10,3) NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_domain_tests_created (created_at),
  INDEX idx_domain_tests_domain (domain)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Correcciones aportadas por el usuario para revisión antes de reentrenar.
CREATE TABLE IF NOT EXISTS domain_feedback (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  test_id BIGINT UNSIGNED NOT NULL,
  domain VARCHAR(253) NOT NULL,
  predicted_classification ENUM('trusted','suspicious','malicious') NOT NULL,
  predicted_score TINYINT UNSIGNED NOT NULL DEFAULT 0,
  label ENUM('trusted','malicious') NOT NULL,
  reviewed TINYINT(1) NOT NULL DEFAULT 0,
  used_for_training TINYINT(1) NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_at DATETIME NULL,
  UNIQUE KEY uq_domain_feedback_test (test_id),
  INDEX idx_domain_feedback_review (reviewed, used_for_training),
  CONSTRAINT fk_domain_feedback_test FOREIGN KEY (test_id)
    REFERENCES domain_tests(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
