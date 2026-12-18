-- 027_seccion_v_unidad.sql · eventos de toda la unidad (2026-12-18), ticket W02.
-- Nueva versión de seccion_V: arma los eventos desde las actividades de J, las metas parciales de I y la
-- duración de la EPPA, con un cierre de unidad. La v1 queda guardada sin cambios (se puede volver a ella
-- desde Administración > Prompts).
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.
UPDATE prompt_plantilla SET activa = FALSE WHERE clave = 'seccion_V';

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'seccion_V', COALESCE(MAX(version), 0) + 1, TRUE, 'W02: eventos de toda la unidad',
'Sección V, Eventos de aprendizaje (formato EPA del colegio): cuentan cómo se vive toda la unidad en el aula, desde la primera hasta la última sesión, en cuatro momentos coherentes con la meta, la tarea auténtica, las metas parciales (I) y las actividades (J) de los DATOS.
Usa la duración total de la EPPA (C) y las horas de cada actividad de J para repartir el trabajo en las sesiones de la unidad. Los eventos describen la unidad completa, no de una sola clase.
Experiencia: el desafío de la unidad que asumen los estudiantes y lo que vivirán y aprenderán al resolverlo, en lenguaje cercano.
Inicio: cómo se presenta el desafío al comenzar la unidad y se activan los conocimientos previos (preguntas, acuerdos sobre el problema, repaso breve de lo que necesitan).
Desarrollo: recorre en orden las actividades de J a lo largo de las sesiones, citando cada una como «Actividad N» junto a la meta parcial que apoya. Muestra el alto protagonismo de los estudiantes (en equipos o individual), cómo prueban y corrigen, y cómo acompaña el docente con retroalimentación y evaluación formativa.
Cierre: es el cierre de la unidad, no de una sola clase: la entrega o presentación del producto de la tarea auténtica, la metacognición sobre lo aprendido en la unidad (qué lograron, qué les costó, qué harán después) y cómo se recoge evidencia para retroalimentar.
Cada momento se escribe como párrafo, en tercera persona y en futuro o presente, sin nombres de estudiantes.'
FROM prompt_plantilla WHERE clave = 'seccion_V';
