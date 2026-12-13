-- 009_plantillas_extraccion.sql · plantillas de extracción de OA por tramo (T16).
-- El esquema JSON formal NO va aquí: la app lo agrega al prompt desde
-- app/programas/extraccion.py, que es también lo que valida la respuesta.
-- Ojo con el runner: ninguna línea puede terminar en punto y coma.

INSERT IGNORE INTO prompt_plantilla (clave, version, activa, nota, texto) VALUES
('extraccion_EMTP', 1, TRUE, 'v1',
'Tarea: extraer los objetivos de un módulo de un programa de estudio de Educación Media Técnico-Profesional (Mineduc, Chile). En DATOS va el texto de algunas páginas del PDF, marcado por página.

Reglas:
- Copia cada texto tal como aparece en el PDF, palabra por palabra. No resumas, no corrijas y no completes.
- No inventes nada: si un OA, aprendizaje esperado o criterio no está en el texto, no lo incluyas.
- Incluye todos los objetivos de aprendizaje (OA) de la especialidad que aparezcan, con sus aprendizajes esperados (AE) y los criterios de evaluación de cada AE. Si el texto trae objetivos genéricos (letras A, B, C...), inclúyelos con tipo OA_generico y sin AE.
- Usa los códigos como aparecen: "OA 1", "AE 1.4", "1.4.1". Si un criterio no tiene código, usa null.
- Si un texto se corta entre dos páginas, únelo.
- En sugerencias puedes anotar, en una lista breve, ejemplos de actividades que proponga el programa. Puede quedar vacía.
- Responde solo con el JSON, dentro de un bloque ```json, sin explicaciones antes ni después.

Ejemplo de la forma (los textos son inventados, no los copies):
```json
{
  "modulo": "Nombre del módulo",
  "objetivos": [
    {"codigo": "OA 1", "tipo": "OA", "texto": "Texto del OA tal como aparece.",
     "aprendizajes_esperados": [
       {"codigo": "AE 1.1", "texto": "Texto del AE.",
        "criterios": [{"codigo": "1.1.1", "texto": "Texto del criterio."}]}
     ]},
    {"codigo": "OA A", "tipo": "OA_generico", "texto": "Texto del objetivo genérico.", "aprendizajes_esperados": []}
  ],
  "sugerencias": ["Actividad propuesta por el programa."]
}
```'),

('extraccion_FG', 1, TRUE, 'v1',
'Tarea: extraer los objetivos de una unidad de un programa de estudio de Formación General (Mineduc, Chile). En DATOS va el texto de algunas páginas del PDF, marcado por página.

Reglas:
- Copia cada texto tal como aparece en el PDF, palabra por palabra. No resumas, no corrijas y no completes.
- No inventes nada: si un objetivo o indicador no está en el texto, no lo incluyas.
- Incluye los objetivos de aprendizaje de la unidad con tipo según corresponda: OA (conocimiento y comprensión), OA_habilidad (por ejemplo "OA g") y OA_actitud (actitudes). Para cada uno, los indicadores de evaluación que el programa le asocie.
- Usa los códigos como aparecen: "OA 1", "OA g". Para una actitud sin código, usa "Actitud 1", "Actitud 2"...
- Si un texto se corta entre dos páginas, únelo.
- En actividades_sugeridas anota las actividades que proponga el programa para la unidad (título y un resumen de una o dos líneas). Puede quedar vacía.
- Responde solo con el JSON, dentro de un bloque ```json, sin explicaciones antes ni después.

Ejemplo de la forma (los textos son inventados, no los copies):
```json
{
  "asignatura": "Nombre de la asignatura",
  "nivel": "3° y 4° medio",
  "unidad": "Unidad 1: nombre",
  "objetivos": [
    {"codigo": "OA 1", "tipo": "OA", "texto": "Texto del OA.", "indicadores": ["Texto del indicador."]},
    {"codigo": "OA g", "tipo": "OA_habilidad", "texto": "Texto de la habilidad.", "indicadores": []},
    {"codigo": "Actitud 1", "tipo": "OA_actitud", "texto": "Texto de la actitud.", "indicadores": []}
  ],
  "actividades_sugeridas": [{"titulo": "Título de la actividad", "resumen": "Resumen breve."}]
}
```');
