-- 011_eppa_comentario.sql · comentarios de codocentes y PIE por sección (T22c).
-- Solo el responsable edita la EPPA (T22b); los demás docentes comentan para que sepa qué mejorar.
-- seccion = slug del asistente ('a','f','bc','h','i','d','j','k','g','elm','revision').
CREATE TABLE eppa_comentario (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  seccion VARCHAR(10) NOT NULL,
  autor_id INT UNSIGNED NOT NULL,
  texto TEXT NOT NULL,
  resuelto BOOLEAN NOT NULL DEFAULT FALSE,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_eppa_comentario (eppa_id, seccion),
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (autor_id) REFERENCES usuario(id)
);
