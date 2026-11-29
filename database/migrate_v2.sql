-- Ejecutar UNA SOLA VEZ en una base de datos GuardDNS creada con el esquema
-- anterior a la versión v2. No ejecutar si las tres columnas ya existen.
USE guarddns_demo;
ALTER TABLE analyses
  ADD COLUMN source VARCHAR(32) NOT NULL DEFAULT 'unknown' AFTER action,
  ADD COLUMN domain_age_days SMALLINT UNSIGNED NULL AFTER source,
  ADD COLUMN registered_at DATETIME NULL AFTER domain_age_days;
CREATE INDEX idx_analyses_source ON analyses (source);
