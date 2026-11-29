-- ============================================================
-- HealthCure - CardioPredict
-- MIGRACIÓN 003: Código CIE-10 del diagnóstico principal
-- ============================================================
-- Aplica SOLO si tu base de datos ya existe (creada con un schema.sql previo).
-- Si la BD es nueva (vas a correr schema.sql actualizado), NO necesitas esto.
--
-- Ejecutar en MySQL:
--   mysql -u tu_usuario -p healthcure_db < app/resources/migrations/007_cie10_atencion.sql
--
-- Alternativa idempotente (no falla si la columna ya existe):
--   python -m scripts.migrar_cie10_atencion
-- ============================================================

ALTER TABLE atenciones
    ADD COLUMN cie10 VARCHAR(10) NULL AFTER indicaciones;
