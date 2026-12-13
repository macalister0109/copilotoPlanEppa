-- 007_semillas_catalogos.sql · catálogos iniciales (T08, spec sección 4).
-- INSERT IGNORE: si el admin ya creó alguna, no se duplica ni falla.
INSERT IGNORE INTO especialidad (nombre) VALUES
  ('Formación General'),
  ('Programación');

-- Módulo de 3° medio de Programación. La nota de alcance es el acuerdo que la IA debe respetar.
INSERT IGNORE INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel, nota_alcance)
SELECT id, 'Programación y bases de datos', 'EMTP', '3° medio',
       'Solo la parte de programación del OA1; las bases de datos se ven en 4° medio.'
FROM especialidad WHERE nombre = 'Programación';
