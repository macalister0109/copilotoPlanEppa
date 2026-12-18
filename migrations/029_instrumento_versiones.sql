-- 029_instrumento_versiones.sql · versiones del instrumento (2026-12-18), ticket W05.
-- Cada guardado del instrumento (IA, respuesta pegada, modificación, edición o restauración) crea una versión.
-- eppa_instrumento sigue con la vigente y anota su número en version_actual. No borra nada: los instrumentos
-- que ya existen quedan con su v1 (origen manual).
CREATE TABLE eppa_instrumento_version (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  instrumento_id INT UNSIGNED NOT NULL,
  numero SMALLINT UNSIGNED NOT NULL,
  tipo ENUM('rubrica','rubrica_presentacion','pauta_cotejo','escala_apreciacion','prueba') NOT NULL,
  titulo VARCHAR(200) NOT NULL,
  contenido JSON NOT NULL,
  exigencia TINYINT UNSIGNED NOT NULL,
  origen ENUM('ia','pegada','modificacion','manual','restaurada') NOT NULL,
  sugerencia_id BIGINT UNSIGNED NULL,
  creado_por INT UNSIGNED NULL,
  creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_version (instrumento_id, numero),
  FOREIGN KEY (instrumento_id) REFERENCES eppa_instrumento(id) ON DELETE CASCADE,
  FOREIGN KEY (sugerencia_id) REFERENCES sugerencia_ia(id) ON DELETE SET NULL,
  FOREIGN KEY (creado_por) REFERENCES usuario(id) ON DELETE SET NULL
);

ALTER TABLE eppa_instrumento ADD COLUMN version_actual SMALLINT UNSIGNED NOT NULL DEFAULT 1;

INSERT INTO eppa_instrumento_version (instrumento_id, numero, tipo, titulo, contenido, exigencia, origen,
                                      creado_por, creado_en)
SELECT id, 1, tipo, titulo, contenido, exigencia, 'manual', actualizado_por, actualizado_en
FROM eppa_instrumento;
