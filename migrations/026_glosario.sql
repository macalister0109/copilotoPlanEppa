-- 026_glosario.sql · glosario del modelo (2026-12-18), ticket R05.
-- Los 14 componentes de la portada del módulo EPA 3.0 oficial, SIN definición: Macarena carga los textos del
-- modelo marista en Administración → Glosario (no se inventan ni se generan con IA). Un término sin definición
-- no se muestra al docente. `secciones`: slugs del asistente separados por coma (propuesta inicial a revisar).
CREATE TABLE glosario_termino (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  termino VARCHAR(80) NOT NULL,
  definicion TEXT NULL,
  secciones VARCHAR(60) NOT NULL DEFAULT '',
  orden INT NOT NULL DEFAULT 0,
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_glosario_termino (termino)
);

INSERT INTO glosario_termino (termino, secciones, orden) VALUES
('Objetivo de aprendizaje', 'f', 1),
('Alineamiento curricular', 'f,h,k', 2),
('Meta de aprendizaje', 'h,i', 3),
('Tarea auténtica', 'h', 4),
('Problema auténtico', 'h', 5),
('Aprendizaje situado', 'h,j', 6),
('Aprendizaje profundo', 'h,i', 7),
('Socioconstructivismo', 'd,j', 8),
('Métodos activos', 'd,j', 9),
('Aprendizaje significativo', 'j', 10),
('Evaluación formativa', 'k', 11),
('Evaluación para el aprendizaje', 'k', 12),
('Competencia', 'g', 13),
('Recursos de aprendizaje', 'elm', 14);
