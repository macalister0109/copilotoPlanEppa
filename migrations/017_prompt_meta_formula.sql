-- 017_prompt_meta_formula.sql · C15 (2026-12-14): fórmula de la meta y grados de la tarea auténtica.
-- Fuente: jornada de planificación del colegio. Nueva versión de seccion_H, que queda como la única activa
-- (las anteriores se conservan). La guía en pantalla está en templates/eppa/_guia_meta.html.
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'seccion_H', COALESCE(MAX(version), 0) + 1, TRUE, 'C15: fórmula de la meta y grados de la tarea auténtica',
'Sección H, Meta de aprendizaje: enunciado que define cómo el estudiante integrará lo aprendido en una tarea auténtica y de uso significativo, aplicada a un contexto real de los estudiantes. Relaciona habilidades, eje temático y actitudes, y explicita contenidos declarativos, procedimentales y actitudinales. También declara qué competencia para el aprendizaje desarrollan.
Fórmula del colegio para redactarla: verbo en infinitivo (habilidad superior) + tarea auténtica + verbo en gerundio (habilidad) + contenido específico de la asignatura (eje temático) + contenido actitudinal.
Ejemplo: Diseñar un sistema de turnos para el laboratorio del curso, construyendo algoritmos y diagramas de flujo con variables, condicionales y ciclos, con perseverancia ante el error.
Tarea auténtica: emula lo más posible la realidad y une la escuela con la vida (un producto o desafío con destinatario real). Grados: no auténtica (responder un cuestionario consultando el libro), medianamente auténtica (responder preguntas consultando varias fuentes) y auténtica (grabar un audiolibro para la biblioteca escolar). Si la tarea no es auténtica, propone cómo acercarla a la realidad.
Al revisar, indica cuál de las cinco partes de la fórmula falta o está débil.'
FROM prompt_plantilla WHERE clave = 'seccion_H';

UPDATE prompt_plantilla p
JOIN (SELECT MAX(version) AS v FROM prompt_plantilla WHERE clave = 'seccion_H') ultima
SET p.activa = (p.version = ultima.v) WHERE p.clave = 'seccion_H';
