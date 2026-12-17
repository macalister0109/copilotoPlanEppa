# «Dame ideas» para el campo donde está el cursor, coherentes con lo ya planificado

## Objetivo
Que «Dame ideas» ayude con el campo o la fila en que el docente está trabajando. Las ideas deben conectarse
de forma explícita con lo que ya planificó (meta, tarea auténtica, metas parciales, actividades,
evaluaciones), en lugar de dar una pincelada general.

## Por qué pasa hoy
- **El prompt no sabe en qué campo está el cursor.** Solo indica la sección («Sección a trabajar: G»). La
  sección G tiene cuatro campos, así que la IA responde para toda la sección.
- **El contexto no se usa.** Los DATOS ya traen la meta, la tarea auténtica, las metas parciales, las
  actividades y las evaluaciones, pero la tarea «accion_ideas» solo pide «2 o 3 opciones». No exige
  conectarlas con lo escrito.

## Alcance
**Incluye**
- **Recordar el campo.** La página recuerda el último campo de la sección que tuvo el cursor: un texto, un
  grupo de chips o una fila de I, J o K. Lo envía con «Dame ideas» en el campo oculto `campo`.
  - Campos simples: el nombre del campo, por ejemplo `sello_marista`, que se muestra como «Cómo se viven en
    la unidad».
  - Filas de I, J y K: la fila completa, por ejemplo «Actividad 3» o «Meta parcial 2», con lo que ya tenga
    escrito.
- **Sin cursor en la sección:** las ideas son para el **primer campo vacío** de la sección. Si todos tienen
  texto, son para la sección completa, como hoy (decisión de Macarena).
- **El prompt de «Dame ideas» agrega:**
  - En DATOS, la línea «Campo a trabajar: «Cómo se viven en la unidad» (sección G)», con lo que ya tiene
    escrito ese campo o esa fila.
  - Al final, un bloque fijo en el código (no en las plantillas editables):
    > Las ideas son SOLO para «<campo>». No des ideas para otros campos ni consejos generales que sirvan
    > para cualquier unidad. Cada idea debe conectarse de forma explícita con lo ya planificado en DATOS:
    > nombra la meta de aprendizaje, la tarea auténtica, la meta parcial o la actividad con que se relaciona.
    > Las ideas deben ser coherentes entre sí y con el resto de la EPPA. Si falta algo previo importante
    > (por ejemplo, la meta), dilo en una línea y sugiere completarlo primero.
  - En una fila (por ejemplo, «Actividad 3»), el bloque pide también que sea coherente con su meta parcial
    y que continúe las filas anteriores sin repetirlas.
- **«Revisa lo que escribí»** sigue revisando la sección completa (decisión de Macarena). Solo se le suma
  una línea: «Revisa también que lo escrito sea coherente con la meta, las metas parciales y las actividades
  de DATOS».
- **Visible y accesible:** junto a los botones se lee «Ideas para: Cómo se viven en la unidad», y se
  actualiza al cambiar de campo con `aria-live`. Sin JavaScript, se usa el primer campo vacío.
- **Funciona con todas las IA:** Groq, Claude, ChatGPT y Gemini.

**No incluye**
- Escribir automáticamente en el campo: las ideas siguen siendo sugerencias.
- Cambiar las plantillas de prompts que edita el admin: los bloques nuevos van en el código y no necesitan
  migración.

## Modelo de datos
Sin cambios.

## Rutas y permisos
Sin rutas nuevas. `POST /eppa/<id>/ia/<slug>/ideas` lee además `campo`.
- Un `campo` que no es de la sección, o una fila que no existe, se trata como «sin cursor»: no da error.

## Decisiones
- **Primer campo vacío sin cursor:** ayuda a avanzar en lo que falta, sin dar ideas para lo ya escrito.
- **Filas de I, J y K por fila:** las actividades y las evaluaciones dependen de su meta parcial y de las
  filas anteriores. La IA las recibe todas en DATOS y se le pide continuarlas.
- **Bloques en el código y versión del armado 3:** queda registro de con qué reglas se generó cada
  sugerencia, en `sugerencia_ia.prompt_versiones`.

## Riesgos
- **Privacidad:** el texto del campo ya va en DATOS. El chequeo de datos de estudiantes (T28) se mantiene.
- **Prompt más largo:** son unas 100 palabras más, que caben en los límites de Groq.

## Criterios de aceptación
1. Con `campo=sello_marista` en G, el prompt de ideas dice «Campo a trabajar: «Cómo se viven en la unidad»
   (sección G)» y termina con el bloque «Las ideas son SOLO para «Cómo se viven en la unidad»…».
2. Sin `campo` (o con uno inválido), se elige el primer campo vacío de la sección. Si no hay ninguno vacío,
   el prompt no lleva «Campo a trabajar» y pide ideas para la sección.
3. En J, con `campo=descripcion-2`, el prompt dice «Campo a trabajar: Actividad 3 (sección J)» con su
   descripción, su meta parcial y sus horas, y pide continuar las actividades anteriores sin repetirlas.
   Igual en I («Meta parcial n») y K («Evaluación n»).
4. El bloque de coherencia nombra la meta, la tarea auténtica, las metas parciales y las actividades, y va
   en el prompt para Groq y en el de copiar y pegar.
5. «Revisa lo que escribí» no lleva «Campo a trabajar», pero sí la línea de coherencia.
6. La página muestra «Ideas para: …», que cambia al mover el cursor (script estático y `aria-live`), y envía
   `campo` con el formulario.
7. Las páginas pasan el chequeo de accesibilidad.

## Tickets
- **N01** – Prompt: «Campo a trabajar», primer campo vacío, filas de I, J y K, y bloques de coherencia ·
  CA 1–5 · —
- **N02** – Página: recordar el campo con el cursor, «Ideas para: …» y campo `campo` (script) · CA 6, 7 · N01

## Estado
Aprobada por Macarena (2026-12-17). N01 y N02 hechos con TDD: `tests/test_n01_ideas_por_campo.py` y
`tests/test_n02_ideas_para.py`.

**Límite conocido:** la fila se identifica por su posición en el formulario. Si el docente vacía una fila
intermedia y, en el mismo envío, pide ideas para una fila posterior, la numeración se corre en uno. Pasa
pocas veces y basta con volver a pedir.
