-- 019_eventos_aprendizaje.sql · formato EPA (2026-12-14), ticket E01.
-- Eventos de aprendizaje del formato «Estrategia para el aprendizaje - EPA» del sistema nuevo del colegio:
-- Experiencia, Inicio, Desarrollo y Cierre (sección V del asistente). Opcionales: el formato A-M no los tiene.
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.
ALTER TABLE eppa
  ADD COLUMN experiencia TEXT NULL AFTER anexos,
  ADD COLUMN inicio TEXT NULL AFTER experiencia,
  ADD COLUMN desarrollo TEXT NULL AFTER inicio,
  ADD COLUMN cierre TEXT NULL AFTER desarrollo;

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'seccion_V', COALESCE(MAX(version), 0) + 1, TRUE, 'E01: eventos de aprendizaje (formato EPA)',
'Sección V, Eventos de aprendizaje (formato EPA del colegio): cuentan cómo se vive la unidad en el aula, en cuatro momentos coherentes con la meta, la tarea auténtica y las actividades (J).
Experiencia: el desafío que asumen los estudiantes y lo que vivirán y aprenderán al resolverlo, en lenguaje cercano.
Inicio: cómo se presenta el desafío y se activan los conocimientos previos (preguntas, acuerdos sobre el problema, repaso breve de lo que necesitan).
Desarrollo: el trabajo de los estudiantes con alto protagonismo (en equipos o individual), los pasos que siguen, cómo prueban y corrigen, y cómo acompaña el docente con retroalimentación y la evaluación formativa.
Cierre: la puesta en común, la metacognición (qué lograron, qué les costó, qué harán después) y cómo se recoge evidencia para retroalimentar.
Cada momento se escribe como párrafo, en tercera persona y en futuro o presente, sin nombres de estudiantes.'
FROM prompt_plantilla WHERE clave = 'seccion_V';
