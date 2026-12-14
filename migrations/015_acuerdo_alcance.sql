-- 015_acuerdo_alcance.sql · correcciones IA (2026-12-14), ticket T01.
-- Acuerdo de alcance de cada EPPA (lo aprueba el docente responsable) y los términos que ese acuerdo
-- excluye (uno por línea), para revisar las respuestas de la IA. Ambos opcionales.
ALTER TABLE eppa
  ADD COLUMN acuerdo_alcance TEXT NULL AFTER anexos,
  ADD COLUMN terminos_excluidos TEXT NULL AFTER acuerdo_alcance;
