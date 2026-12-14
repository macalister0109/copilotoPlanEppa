-- 018_prompt_meta_gerundio.sql · C17 (2026-12-14): la revisión de la meta no inventa partes faltantes.
-- Caso real: con «usando» y «Demostrando» en la meta, el copiloto dijo que no había gerundio y pidió
-- agregar el OA y el nivel de autenticidad. Nueva versión de seccion_H = la activa + estas reglas.
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'seccion_H', p.version + 1, TRUE, 'C17: citar antes de decir que falta, gerundio débil, sin agregados',
CONCAT(p.texto, '\n',
'Antes de decir que falta una parte de la fórmula, cita la palabra exacta que la cumple en el texto del docente: solo di que falta si de verdad no aparece. Revisa bien los gerundios (palabras terminadas en -ando o -iendo).\n',
'Un gerundio genérico como «usando» o «utilizando» es un gerundio débil, no un gerundio faltante: sugiere uno que nombre la habilidad (construyendo, aplicando, modelando, programando).\n',
'Si el contenido actitudinal quedó en una oración aparte, sugiere integrarlo en la misma oración de la meta.\n',
'No pidas agregar a la meta el OA ni el nivel de autenticidad de la tarea: esos datos ya están en otras secciones.')
FROM prompt_plantilla p
WHERE p.clave = 'seccion_H'
  AND p.version = (SELECT MAX(version) FROM prompt_plantilla WHERE clave = 'seccion_H');

UPDATE prompt_plantilla p
JOIN (SELECT MAX(version) AS v FROM prompt_plantilla WHERE clave = 'seccion_H') ultima
SET p.activa = (p.version = ultima.v) WHERE p.clave = 'seccion_H';
