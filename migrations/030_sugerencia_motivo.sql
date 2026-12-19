-- 030_sugerencia_motivo.sql · por qué falló cada consulta a la IA (2026-12-18), ticket IA01.
-- NULL en las que salieron bien y en las anteriores a esta migración. Valores: limite_groq (429), demora,
-- conexion, sin_clave, http_<código>, formato, cortada, pegada_invalida.
ALTER TABLE sugerencia_ia
  ADD COLUMN motivo VARCHAR(40) NULL;
