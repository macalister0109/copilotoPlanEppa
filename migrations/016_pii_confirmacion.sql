-- 016_pii_confirmacion.sql · correcciones IA (2026-12-14), ticket T06.
-- Cada «Enviar igual» del aviso de datos de estudiantes: quién, en qué EPPA y sección, y cuándo.
-- Sin el texto (que podría tener datos de estudiantes): sirve para ajustar el detector.
CREATE TABLE pii_confirmacion (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  usuario_id INT UNSIGNED NOT NULL,
  eppa_id INT UNSIGNED NULL,
  seccion VARCHAR(10) NOT NULL,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_pii_fecha (creado_en),
  FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE SET NULL
);
