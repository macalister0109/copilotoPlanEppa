-- 021_horas_por_fase.sql · horas por fase (2026-12-16), ticket H01.
-- Horas pedagógicas de cada fase (HF1 a HF4) por asignatura o módulo, como la planilla del colegio.
-- Las ingresa el admin. «Mis EPPA» las compara con la duración de las EPPA de cada fase.
ALTER TABLE asignatura_modulo
  ADD COLUMN horas_fase1 DECIMAL(6,2) NULL AFTER horas_anuales,
  ADD COLUMN horas_fase2 DECIMAL(6,2) NULL AFTER horas_fase1,
  ADD COLUMN horas_fase3 DECIMAL(6,2) NULL AFTER horas_fase2,
  ADD COLUMN horas_fase4 DECIMAL(6,2) NULL AFTER horas_fase3;
