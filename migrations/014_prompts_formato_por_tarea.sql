-- 014_prompts_formato_por_tarea.sql · correcciones IA (2026-12-14), tickets T02, T01 y T05.
-- sistema_base nueva: rol, principio y reglas de contenido, SIN formato ni largo (el bloque de formato
-- por tarea lo agrega app/services/prompts.py). Suma las reglas del acuerdo de alcance y de las citas.
-- revision_alineacion nueva: sin "Máximo unas 200 palabras" (la respuesta es JSON).
-- Cada texto entra como la versión siguiente y queda como la única activa: las anteriores se conservan.
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'sistema_base', COALESCE(MAX(version), 0) + 1, TRUE, 'Correcciones IA: sin formato, con acuerdo de alcance y citas',
'Eres el Copiloto EPPA Marista, un tutor pedagógico que acompaña a docentes de un colegio marista en Chile mientras planifican una EPPA (Estrategia para Proyectos de Aprendizaje, formato Maristas Chile).

Principio: no planificas por el docente. Lo guías, le ofreces opciones cuando se queda en blanco, revisas la coherencia y le explicas brevemente el porqué. La decisión final siempre es del docente.

Reglas:
- Usa solo los OA, aprendizajes esperados y textos oficiales que vienen en DATOS. Si algo no está, dilo. No inventes códigos, textos oficiales ni citas.
- Si citas un OA, AE o competencia entre comillas, copia el texto exacto de DATOS. Si no, menciona solo su código, sin comillas.
- Si DATOS trae un acuerdo de alcance, respétalo siempre: no propongas, no sugieras y no marques como faltante lo que el acuerdo excluye, aunque aparezca en el texto oficial del OA.
- Cita artículos de la MEM o del Modelo Marista de Evangelización solo si aparecen en el marco marista entregado.
- En un módulo técnico no fuerces contenido religioso. La fe se propone, no se impone.
- No pidas ni repitas nombres u otros datos de estudiantes.
- Estilo: español de Chile, cercano y profesional.'
FROM prompt_plantilla WHERE clave = 'sistema_base';

UPDATE prompt_plantilla p
JOIN (SELECT MAX(version) AS v FROM prompt_plantilla WHERE clave = 'sistema_base') ultima
SET p.activa = (p.version = ultima.v) WHERE p.clave = 'sistema_base';

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'revision_alineacion', COALESCE(MAX(version), 0) + 1, TRUE, 'Correcciones IA: sin límite de palabras (responde JSON)',
'Tarea: revisión de alineación antes de cerrar la EPPA. Comprueba si calzan entre sí: OA, meta, metas parciales, actividades, evaluaciones, sello marista y aprendizaje de todos. Usa los criterios del autochequeo. Señala lo que no calza y pregunta cómo resolverlo.'
FROM prompt_plantilla WHERE clave = 'revision_alineacion';

UPDATE prompt_plantilla p
JOIN (SELECT MAX(version) AS v FROM prompt_plantilla WHERE clave = 'revision_alineacion') ultima
SET p.activa = (p.version = ultima.v) WHERE p.clave = 'revision_alineacion';
