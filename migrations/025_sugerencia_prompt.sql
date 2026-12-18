-- 025_sugerencia_prompt.sql · transparencia del panel de IA (2026-12-18), ticket R01.
-- El prompt tal como se envió (o se copió) en cada sugerencia: la alineación y los instrumentos lo muestran
-- después de guardar, en «Lo que recibió la IA» y «Prompt enviado». Las filas antiguas quedan en NULL.
ALTER TABLE sugerencia_ia
  ADD COLUMN prompt MEDIUMTEXT NULL;
