-- 023_profesor_especialidad.sql · profesores por especialidad (2026-12-17), ticket P01.
-- Cada profesor tiene una o más especialidades: en «Nuevo plan anual» ve solo sus asignaturas y cursos.
CREATE TABLE usuario_especialidad (
  usuario_id INT UNSIGNED NOT NULL,
  especialidad_id INT UNSIGNED NOT NULL,
  PRIMARY KEY (usuario_id, especialidad_id),
  FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  FOREIGN KEY (especialidad_id) REFERENCES especialidad(id)
);

-- Comportamiento de la especialidad, sin depender de su nombre (el admin lo puede cambiar):
-- formacion_general ve todos los cursos; pie aparece siempre al buscar codocentes.
ALTER TABLE especialidad
  ADD COLUMN clase ENUM('especialidad', 'formacion_general', 'pie') NOT NULL DEFAULT 'especialidad';

UPDATE especialidad SET clase = 'formacion_general' WHERE nombre = 'Formación General';
INSERT IGNORE INTO especialidad (nombre, clase) VALUES ('PIE', 'pie');
UPDATE especialidad SET clase = 'pie' WHERE nombre = 'PIE';
