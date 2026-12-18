-- 024_profesor_tutor.sql · profesor tutor (2026-12-17), ticket U01.
-- Cada curso tiene un tutor, que planifica la Orientación del nivel de su curso.
ALTER TABLE curso
  ADD COLUMN tutor_id INT UNSIGNED NULL,
  ADD CONSTRAINT fk_curso_tutor FOREIGN KEY (tutor_id) REFERENCES usuario(id);

-- Asignaturas de Orientación: solo las ven los tutores (y el admin) en «Nuevo plan anual».
ALTER TABLE asignatura_modulo
  ADD COLUMN orientacion BOOLEAN NOT NULL DEFAULT FALSE;
