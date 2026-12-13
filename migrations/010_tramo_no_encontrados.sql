-- 010_tramo_no_encontrados.sql · resultado de la verificación literal (T17).
-- Lista de textos extraídos que no aparecen en el PDF: [{"ruta", "codigo", "texto"}].
-- NULL = sin verificar (tramo sin extraer, en error o PDF ausente).
ALTER TABLE programa_tramo ADD COLUMN no_encontrados JSON NULL AFTER extraccion_json;
