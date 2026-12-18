# Mejoras desde la EPA oficial: repartir respuestas, eventos de unidad, instrumentos y plan anual en Word

## Objetivo
Tomar, a nuestra manera, lo que la EPA 3.0 oficial (portal Mi Marista) hace mejor:
- repartir una respuesta de la IA en varios campos;
- presentar mejor los instrumentos: tabla de especificaciones, Word, versiones y modificaciones;
- tener el plan anual en el Word del colegio y una vista anual de la especialidad.

No se copia su estructura ni su interfaz. Tampoco se repiten sus errores:
- títulos que se cuelan dentro de los campos («Meta de aprendizaje …», «Desarrollo» repetido);
- tildes rotas («Evaluaci�n»);
- fechas inválidas.

## Alcance

### W01 · Repartir una respuesta de la IA en varios campos
Cierra el pendiente de R02 (chips y filas).
- **Dónde:** con el botón «Propuesta para toda la sección», junto a «Dame ideas», en:
  - **V:** Experiencia, Inicio, Desarrollo y Cierre;
  - **I:** filas de metas parciales;
  - **J:** filas de actividades, con su meta parcial y sus horas;
  - **K:** filas de evaluaciones, con propósito formativo o sumativo, instrumento, actividad y qué evalúa.
  «Dame ideas» sigue como en R02. Al implementar se vio que «sin campo elegido» no sirve como señal: sin cursor,
  «Dame ideas» trabaja el primer campo vacío (N01). Por eso la propuesta completa tiene su propio botón
  (`repartir=1`).
- **La IA responde en JSON validado con un esquema:** una propiedad por campo de destino. Nunca responde en HTML
  ni en `data-field`.
  - **V:** `{experiencia, inicio, desarrollo, cierre}`.
  - **I:** `{metas: [{texto}]}`.
  - **J:** `{actividades: [{descripcion, meta, horas}]}`. `meta` es el número de la meta parcial de la
    propuesta o de las filas existentes.
  - **K:** `{evaluaciones: [{proposito, instrumento, actividad, que_evalua}]}`. `proposito` es un enum.
- **Con Groq:** el esquema va como `response_format` estricto (`ia.esquema_estricto`, como en los instrumentos).
- **En copiar y pegar:** el esquema va dentro del prompt. Lo pegado se envía a la misma ruta con `repartir=1`, sin
  fetch, y se valida en el servidor. Si no es válido, se vuelve a ofrecer el prompt y el cuadro de pegar con los
  errores, y nada se inserta.
- **Sin «Pide un ajuste»:** el ajuste de R03 es para las respuestas en texto.
- **Limpieza del texto:** al validar, el servidor quita el nombre del destino cuando aparece como encabezado al
  inicio de un valor. Eso incluye las formas «Inicio:», «**Desarrollo**», «## Cierre» y «Meta de aprendizaje …»,
  con o sin tildes y en mayúsculas o minúsculas. El texto que llega al campo nunca empieza con el nombre del
  campo.
- **Cada parte tiene sus botones,** reutilizando `insertar_idea.js` de R02:
  - **Campos de V:** «Reemplazar», «Agregar al final» y «Deshacer», como en R02.
  - **Filas de I, J y K** (decisión de Macarena):
    - «Agregar» suma una fila nueva al final del formulario;
    - «Reemplazar» actúa sobre una fila existente que el docente elige en un `<select>`;
    - «Deshacer» quita la fila agregada o restaura la reemplazada.
  - **«Llevar todo»:** lleva todas las partes con un solo «Deshacer».
    - En V agrega al final de cada campo, y si el campo está vacío lo llena.
    - En I, J y K solo agrega filas, nunca borra.
  - **Enlaces entre filas:** las metas y actividades se resuelven por número. Si el número no existe, el
    `<select>` de la fila queda en «Sin meta» o «Sin actividad» y se avisa.
- **Sin camino paralelo a la BD:** el script escribe en los campos y filas del formulario y dispara `input`. Se
  guarda con el autoguardado o «Guardar» de siempre, con `version_edicion` y CSRF. Para crear filas se clona la
  plantilla de fila que ya usa el formulario de I, J y K.
- **En el navegador:** solo `textContent` y `.value`.
- **Accesibilidad:**
  - cada botón dice su destino («Agregar al final de «Inicio»», «Agregar como actividad nueva»);
  - el resultado se anuncia con `aria-live`;
  - sin JavaScript se ve la respuesta como texto, sin botones.
- **Controles de todo pedido:** privacidad, términos excluidos, citas (también en cada valor del JSON), cupo y
  registro en `sugerencia_ia` con el prompt.
- **Sube `prompts.VERSION_ARMADO`**, porque se agrega un bloque fijo de formato JSON.

### W02 · Que los eventos (V) representen toda la unidad
- **Plantilla nueva `seccion_V` v2 (migración 027):** la crea la migración y la activa. La v1 queda guardada,
  sin cambios, para poder volver a ella desde el admin. La v2 pide:
  - armar los momentos desde las actividades de J (citadas como «Actividad N»), las metas parciales de I y la
    duración total de la EPPA (C);
  - que el Desarrollo recorra las actividades en orden, a lo largo de las sesiones de la unidad;
  - que el Cierre sea de la unidad (producto final, metacognición de la unidad), no de una sola clase.
- **Los DATOS de V:** al implementar se vio que ya incluían I, J con sus horas y la duración de C. Se agrega una
  línea con el total, «Horas de las actividades (J): 9 h en 3 actividades», y por eso `VERSION_ARMADO` pasa a 5.
- **Aviso de horas en V** (decisión de Macarena: basarse en las horas que ya se avisan en la duración):
  - un texto informativo bajo la guía, por ejemplo «Esta EPPA dura 24 h (C) y tiene 6 actividades en J, que
    suman 22 h: los eventos deben cubrir toda la unidad»;
  - las horas salen de `eppa.duracion_horas` y de `listas.horas_resumen`, no de un umbral nuevo.
- **Chequeo determinista** (en `chequeos.py`): no bloquea el cierre, es un aviso en la revisión. Se activa
  cuando V tiene texto en algún momento y además:
  1. **Hay actividades de J que no aparecen en V.** Una actividad cuenta como cubierta si V dice «Actividad N»
     o si comparte al menos 2 palabras significativas con su descripción. Son palabras significativas las de 5
     o más letras que no son palabras vacías; se comparan sin tildes y en minúsculas. El aviso lista las
     actividades que faltan.
  2. **V parece de una sola clase.** Esto pasa cuando J tiene más de una actividad, V usa marcas de clase única
     («esta clase», «la clase de hoy», «al final de la clase», «en esta sesión») y no tiene marcas de varias
     sesiones («sesiones», «clases», «semanas», «etapas», «a lo largo de la unidad», «Actividad 2»…).
  Las listas de palabras viven en el código y tienen tests.

### W03 · Tabla de especificaciones del instrumento (sin IA)
- **Cada ítem o criterio dice qué OA evalúa** (decisión de Macarena):
  - se agrega `oa` (el código, por ejemplo «OA 1» o un OA genérico «A») a los criterios de la rúbrica, a los
    indicadores de la pauta y la escala y a los ítems de la prueba;
  - con Groq, el esquema se arma por EPPA con `enum` = los códigos de OA de la sección F, así que la IA no puede
    inventar uno;
  - en copiar y pegar se valida al pegar;
  - la capa común `instrumento_base` pasa a v2 (migración 028) y pide el OA de cada ítem; las capas por tipo
    no cambian;
  - la edición manual del instrumento tiene un `<select>` de OA por ítem.
- **Instrumentos antiguos sin `oa`:** siguen siendo válidos. La tabla los agrupa en la fila «Sin OA asignado»,
  y se sugiere asignarlos en la edición.
- **Cálculo** (`services/especificaciones.py`, puro), desde el JSON:
  - **Puntaje de cada ítem:**
    - rúbrica y escala: el máximo de los niveles;
    - pauta: sus puntos;
    - prueba: sus puntos.
  - **Columnas:** OA (código y texto corto), indicadores o ítems (números y texto), puntaje y porcentaje.
  - **Porcentajes:** se calculan con `Fraction` y se redondean a un decimal con el método del mayor resto, así
    que la columna suma exactamente 100,0 %. El total es igual a `instrumentos.puntaje_maximo`.
- **Avisos:**
  - un OA de la EPPA (sección F) que no tiene ningún ítem;
  - un OA que concentra más del umbral del puntaje (solo si F tiene más de un OA: con uno, siempre tendría
    el 100 %);
  - ítems sin OA asignado y códigos que no están en F. El umbral es `config.instrumento_umbral_oa`, de 50 % por
    defecto, editable en Administración → IA en un bloque «Instrumentos» (de 10 a 100). No necesita migración:
    vive en `config`, como `ia_max_ajustes`.
- **Dónde se ve:** en la vista del instrumento, en la versión para imprimir y en el Word (W04).

### W04 · Descargar el instrumento en Word
- **Botón «Descargar Word»** en la vista del instrumento. Lo usan quienes ya ven el instrumento: el responsable
  y los codocentes en lectura.
- **Se arma desde cero con el mismo enfoque de `exportar.py`** (lxml sobre un .docx mínimo, sin dependencias
  nuevas), sin plantilla del colegio. El documento lleva:
  - una ficha: asignatura, curso(s), OA, meta de aprendizaje, tipo, puntaje total y exigencia;
  - la tabla de especificaciones (W03);
  - los ítems con sus opciones, o la rúbrica, la pauta o la escala como tabla;
  - la escala de notas (`escala_notas`), si existe.
- **Sin pauta de respuestas para el estudiante:** las respuestas correctas van en una sección final «Pauta de
  corrección», separada por un salto de página.
- **Nombre del archivo:** `Instrumento - <título>.docx`. Va con `Content-Disposition` de dos formas:
  `filename=` en ASCII y `filename*=UTF-8''…` con las tildes y la ñ.
- **Tests obligatorios:** tildes y ñ en el contenido y en el nombre del archivo; el XML se abre y no tiene
  caracteres de reemplazo (U+FFFD).

### W05 · Versiones y «Pedir una modificación» del instrumento
- **Cada guardado crea una versión** (v1, v2…), sea una generación con IA, una respuesta pegada, una
  modificación o una edición manual (decisión de Macarena). Es una versión por guardado, no por tecla.
  Al implementar: guardar la edición sin ningún cambio (ni en el contenido ni en la exigencia) no crea versión.
- **Se conservan todas:** se puede ver cualquier versión. «Volver a esta versión» crea una nueva (v4 igual a v2,
  con origen «restaurada»), sin borrar nada.
- **`eppa_instrumento` sigue con la versión vigente,** para que la vista, la impresión y el Word no cambien. Se
  agrega `version_actual`.
- **«Pedir una modificación»** (por ejemplo, «agrega 2 ítems de completación», «baja la dificultad»):
  - envía el prompt original, el JSON vigente y la petición;
  - la respuesta se valida con el mismo esquema y guarda una versión nueva;
  - reutiliza los controles de R03: privacidad con «Enviar igual», términos excluidos, citas, cupo y registro en
    `sugerencia_ia` con `prompt_versiones.ajuste = n`;
  - máximo: `ia_max_ajustes` modificaciones seguidas desde la última generación (crear con IA o pegar reinicia
    la cuenta; editar a mano o restaurar, no);
  - con Groq funciona en el momento. En copiar y pegar, el prompt de modificación se copia y la respuesta se pega
    y se valida.

### W06 · Plan anual en Word con la plantilla del colegio
- **Un Word por profesor, año y nivel** (decisión de Macarena), como los PDF del colegio. Reúne todos los planes
  del profesor de ese año y ese nivel, uno tras otro.
  - El botón está en «Mis planes», por cada par año y nivel: «Descargar Word (3° medio 2026)».
  - La vista de un plan enlaza al Word de su grupo.
- **La plantilla no va al repo:**
  - el admin la sube en Administración → Plantilla plan anual, igual que la de la EPPA (T34);
  - `flask cargar-semillas` la instala desde `PLAN ANUAL*.docx`;
  - queda en `UPLOAD_DIR/plantillas` con su clave en `config`.
- **Estructura real de `FORMATO PLAN ANUAL-2026.docx`** (analizada el 2026-12-18 y comparada con los llenos de
  3° y 4°):
  - **Logos:** son una imagen dentro del cuerpo, no un encabezado de página (el documento no tiene `header` ni
    `footer`). Se conservan tal cual.
  - **Título:** un párrafo con el texto «PLAN ANUAL 2026».
  - **Párrafo «Datos»:** usa una numeración automática de Word en letras mayúsculas (`numPr`, formato
    `upperLetter`). Las letras A, B, C… no están escritas en el texto: las pone Word. Al copiar el bloque con
    el mismo `numId`, Word sigue solo con C/D, E/F…, que es justo lo que hacen los llenos.
  - **Cuadro de texto anclado** (`mc:AlternateContent`, con la versión `wps:txbx` y la VML de respaldo), de
    17 cm × 1,8 cm, con dos párrafos: «NOMBRE PROFESOR:» y «ASIGNATURA:». En los llenos, el dato va en el
    mismo párrafo, después de la etiqueta.
  - **Párrafo «DISTRIBUCIÓN de los OA»:** también numerado.
  - **Tabla de 5 columnas:**
    - el encabezado: NIVEL | PERÍODO 1 | PERIODO 2 | PERIODO 3 | PERÍODO 4;
    - una fila vacía de alto 453, que en los llenos lleva el nivel («Cuarto Medio») y el OA unido en los
      4 períodos;
    - una fila vacía de alto 427, que los llenos borran;
    - la fila «COMPETENCIAS», con una celda por período o celdas unidas con `gridSpan`.
    - Los altos no traen `hRule`, así que valen como mínimo y la fila crece con el texto.
  - **Separación entre bloques:** párrafos vacíos. El copiloto usa un salto de página.
  - **Lo que pide y el copiloto tiene:** nombre del profesor, asignatura, año, nivel, OA y AE por período. No pide
    fechas, curso ni horas. No falta ningún dato.
- **Cómo se ubica cada lugar: por su texto, no por su posición** (como `exportar.normalizar_titulo`):
  - **el título:** el párrafo cuyo texto normalizado empieza con «plan anual». Su año se reemplaza;
  - **el bloque modelo:** va desde el párrafo «datos» hasta la tabla cuyo encabezado contiene «nivel» y
    «periodo 1». Ese tramo se copia una vez por plan;
  - **el cuadro:** el `AlternateContent` con un cuadro de texto que contiene «nombre profesor». El dato se
    escribe en el párrafo de cada etiqueta, en la versión `wps` y en la VML, reutilizando los ayudantes de
    cuadros de `exportar.py`;
  - **las filas modelo:** la de competencias es la fila cuya primera celda dice «competencias», y la de nivel es
    la primera fila después del encabezado. Las demás filas vacías se descartan;
  - **los identificadores:** cada copia del cuadro recibe un `wp:docPr id` nuevo, para que Word no reclame por
    ids repetidos;
  - **si falta una marca:** la subida se rechaza con la lista de lo que falta, como `validar_plantilla`.
- **Relleno de la tabla:** las filas modelo se copian por cada OA, con su formato, y se llenan con el plan.
  - **Módulos con AE** (TP):
    - por cada OA, una fila «Nivel» con «Tercero Medio» y el OA, unida en los períodos que lo trabajan;
    - debajo, una fila «COMPETENCIAS» con los AE de cada período;
    - los períodos consecutivos con el mismo conjunto de AE se unen (`gridSpan`), como en los PDF.
  - **Asignaturas sin AE** (FG y Orientación): una fila por plan con los OA marcados en cada período,
    con los períodos consecutivos iguales unidos. Al implementar: sin AE no hay fila «COMPETENCIAS» (quedaría vacía).
  - **Nivel de un plan:** el de su asignatura («3° medio»; «3° y 4° medio» da los dos) que tenga cursos en el
    plan. Un plan de un módulo de 3° con un curso de 4° va solo en el Word de 3°.
  - **Período vacío:** la celda queda vacía, sin texto de relleno.
  - **Texto largo:** la fila crece (sin alto fijo, `w:hRule` fuera); nunca se corta texto.
- **Tests:** usan una plantilla sintética armada con `tests/docx_minimo.py` y comprueban tildes y ñ, una celda
  con muchos OA, un plan con períodos vacíos, la unión de períodos y varias asignaturas en un documento.

### W07 · Vista anual de la especialidad (solo el admin)
- **Quién la ve:** solo el admin (decisión de Macarena), en Administración → Plan anual por especialidad.
  - Tiene un selector de especialidad y de año.
  - Por defecto muestra la especialidad de «Ver como», si hay una.
  - Para cualquier otro rol responde 403.
- **Grilla de solo lectura:** filas = módulos o asignaturas activas de la especialidad con un programa vigente;
  columnas = períodos 1 a 4.
  - Cada celda lista los OA y AE marcados en los planes de ese año, con el profesor y los cursos de cada plan.
  - Muestra solo `plan_anual` y `plan_anual_oa`. Nunca muestra EPPA, ni enlaces a ellas.
- **Resaltado:** los OA y AE del programa vigente de cada módulo que ningún plan del año marca en ningún período.
  Se resaltan con texto («Sin cubrir en 2026») y no solo con color.
- **Orientación queda fuera,** porque va por tutoría y no por especialidad. Formación General sale como
  cualquier otra especialidad.

### W08 · Aviso de asignatura sin programa
- **En «Nuevo plan anual»**, bajo la lista de asignaturas, un aviso con las asignaturas activas de las
  especialidades del profesor que no tienen un programa vigente con tramos aprobados. Por ejemplo: «Emprendimiento
  y empleabilidad aún no tiene un programa aprobado. El administrador lo sube y aprueba en Programas de estudio:
  pídeselo».
- **Las asignaturas sin programa no se pueden elegir,** porque quedarían sin OA. Esto se mantiene.
- **Para el admin,** el aviso enlaza a Programas de estudio.

### W09 · Llevar las ideas con todas las IA y propuesta completa en todas las secciones
Pedido de Macarena (2026-12-18), después de usar W01: los botones para llevar una idea a un campo solo aparecen
con Groq, y la «Propuesta para toda la sección» solo existe en V, I, J y K.
- **«Dame ideas» para un campo, con todas las IA (W09a):**
  - Hoy (R02) los botones «Reemplazar», «Agregar al final» y «Deshacer» salen solo con una respuesta automática.
  - Con Claude, ChatGPT o Gemini, cuando el pedido tiene un campo de destino, lo pegado se envía sin fetch (como
    en W01): la página vuelve con la respuesta y los mismos botones. Sin campo de destino, todo sigue como hoy.
  - El campo viaja con lo pegado (oculto), y el servidor vuelve a calcular el destino: nunca se confía en lo que
    manda el navegador.
- **Filas de I, J y K como destino (W09a, decisión de Macarena):** «Dame ideas» sobre una fila existente lleva la
  idea a su texto (la meta parcial, la descripción de la actividad o «qué evalúa»), con Groq y con las demás IA.
  La fila nueva (todavía sin guardar) no tiene botones: para varias filas está la propuesta completa.
- **«Propuesta para toda la sección» en BC, H, D, G y ELM (W09b):**
  - BC: título. H: meta y tarea auténtica. D: estrategias (casillas) y cómo se aplican. G: énfasis colegial y
    rasgos marista (casillas), cómo se trabaja, cómo se viven y aprendizaje de todos. ELM: descripción,
    materiales y anexos. La duración (C) queda fuera: la fija el docente con las horas de J.
  - **Casillas (decisión de Macarena):** la IA elige solo del catálogo (`enum` con Groq, validado al pegar). En el
    panel salen como una parte más, con «Marcar estas» (marca sin desmarcar las que ya estaban) y «Deshacer».
  - Se reutilizan `repartir.py` y `_partes_ia.html`: un esquema y unas reglas por sección, y los mismos botones
    («Reemplazar», «Agregar al final», «Deshacer», «Llevar todo»).
  - El prompt cambia: sube `VERSION_ARMADO` y `repartir.VERSION`.
- **Lo que no cambia:** la IA nunca escribe en la BD; lo llevado se guarda con el autoguardado y
  `version_edicion`; en el navegador, solo `textContent` y `.value`.

## Fuera de alcance
- Las definiciones del glosario: las carga Macarena.
- Instrumentos con tema libre, sin EPPA.
- «Enviar para revisión» hacia otra persona.
- Que los profesores o un rol «jefe de especialidad» vean la grilla de W07.
- Fechas de los períodos en el Word: los PDF del colegio no las piden.

## Modelo de datos
- **`027_seccion_v_unidad.sql`:**
  ```sql
  UPDATE prompt_plantilla SET activa = FALSE WHERE clave = 'seccion_V';
  INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
  SELECT 'seccion_V', MAX(version) + 1, TRUE, 'W02: eventos de toda la unidad', '…'
  FROM prompt_plantilla WHERE clave = 'seccion_V';
  ```
- **`028_instrumento_oa.sql`:** versión nueva y activa de `instrumento_base` que pide el OA (las capas por tipo
  no cambian). La anterior queda inactiva.
- **`029_instrumento_versiones.sql`:**
  ```sql
  CREATE TABLE eppa_instrumento_version (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    instrumento_id INT UNSIGNED NOT NULL,
    numero SMALLINT UNSIGNED NOT NULL,
    tipo ENUM('rubrica','rubrica_presentacion','pauta_cotejo','escala_apreciacion','prueba') NOT NULL,
    titulo VARCHAR(200) NOT NULL,
    contenido JSON NOT NULL,
    exigencia TINYINT UNSIGNED NOT NULL,
    origen ENUM('ia','pegada','modificacion','manual','restaurada') NOT NULL,
    sugerencia_id BIGINT UNSIGNED NULL,  -- sugerencia_ia.id es BIGINT
    creado_por INT UNSIGNED NULL,
    creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_version (instrumento_id, numero),
    FOREIGN KEY (instrumento_id) REFERENCES eppa_instrumento(id) ON DELETE CASCADE,
    FOREIGN KEY (sugerencia_id) REFERENCES sugerencia_ia(id) ON DELETE SET NULL,
    FOREIGN KEY (creado_por) REFERENCES usuario(id) ON DELETE SET NULL
  );
  ALTER TABLE eppa_instrumento ADD COLUMN version_actual SMALLINT UNSIGNED NOT NULL DEFAULT 1;
  -- v1 de cada instrumento existente, con origen 'manual'
  INSERT INTO eppa_instrumento_version (instrumento_id, numero, tipo, titulo, contenido, exigencia, origen,
                                        creado_por, creado_en)
  SELECT id, 1, tipo, titulo, contenido, exigencia, 'manual', actualizado_por, actualizado_en
  FROM eppa_instrumento;
  ```
- **Sin migración:**
  - `config.instrumento_umbral_oa`;
  - `config.plantilla_plan_anual` (la ruta de la plantilla, como la de la EPPA).

## Rutas y permisos
| Ruta | Quién |
|---|---|
| `POST /eppa/<id>/ia/<slug>/ideas` con `repartir=1` (en `v`, `i`, `j`, `k`; con `respuesta`, valida lo pegado) | responsable |
| `GET /eppa/<id>/k/<ev>/instrumento/word` | quien ve la EPPA |
| `GET /eppa/<id>/k/<ev>/instrumento/versiones/<n>` | quien ve la EPPA |
| `POST /eppa/<id>/k/<ev>/instrumento/versiones/<n>/restaurar` | responsable |
| `POST /eppa/<id>/k/<ev>/instrumento/modificar` y `…/modificar/respuesta` | responsable |
| `GET /planes/word?anio=&nivel=` (solo los planes propios) | profesor |
| `GET/POST /admin/plantilla-plan-anual` y `…/descargar` | admin |
| `GET /admin/plan-especialidad?especialidad=&anio=` | admin |

## Decisiones
- **JSON con esquema y no HTML:** el origen del error de la oficial es que la IA decide dónde va cada texto y lo
  marca a mano. Con un esquema, los destinos los fija el servidor.
- **Filas: agregar, nunca borrar en bloque** (Macarena). «Reemplazar» actúa sobre una sola fila elegida.
- **V se basa en las horas que ya existen** (Macarena): la duración de C y las horas de J, sin un umbral nuevo.
- **OA por ítem, con `enum` en el esquema** (Macarena), para que el aviso «OA sin ítems» sea exacto.
- **Una versión por guardado, sin tope** (Macarena). Restaurar crea una versión nueva.
- **Plan anual en Word por profesor, año y nivel** (Macarena), como los PDF del colegio.
- **Ubicar por texto y no por posición:** si el colegio mueve un cuadro, la plantilla sigue sirviendo. Si borra
  una marca, la subida lo dice.
- **Grilla de especialidad solo para el admin** (Macarena): no abre los planes entre colegas.
- **Sin dependencias nuevas.**
- **PR por grupo:**
  - W01;
  - W02;
  - W03 y W04;
  - W05;
  - W06;
  - W07 y W08.

## Riesgos
- **Esquema estricto y `enum` vacío:** un `enum` vacío es un esquema inválido. Decisión al implementar: si la
  EPPA no tiene OA en F, el instrumento se pide con el esquema de antes (sin `oa`), y la tabla lo muestra en
  «Sin OA asignado» con su aviso.
- **Coincidencia de actividades en W02:** la regla de 2 palabras puede dar falsos avisos. No bloquea, y el prompt
  v2 pide citar «Actividad N», lo que la vuelve exacta.
- **Plantilla del colegio:** si el colegio cambia el formato, la ubicación por texto lo tolera mientras se
  mantengan las marcas («Datos», «NOMBRE PROFESOR:», «NIVEL», «COMPETENCIAS»). Si alguna falta, la subida lo
  dice.
- **Migración 029:** solo crea una tabla y copia filas; no es destructiva.
- **Privacidad:** W07 muestra nombres de profesores solo al admin. Ninguna EPPA se expone.
- **Tamaño del prompt de modificación** (JSON completo y petición): cabe en el límite de Groq para 20 ítems. Si
  no, se ve el aviso de C18.

## Criterios de aceptación
1. «Dame ideas» en V, I, J o K sin un campo elegido devuelve partes validadas por esquema. Con Groq se usa el
   esquema estricto; en copiar y pegar, la respuesta pegada se valida y una inválida muestra errores sin insertar
   nada.
2. Cada parte tiene sus botones: «Reemplazar», «Agregar al final» y «Deshacer» en los campos de V, y «Agregar»,
   «Reemplazar fila» y «Deshacer» en las filas. «Llevar todo» lleva todas las partes con un solo «Deshacer» y no
   borra filas.
3. Ningún valor que llega a un campo empieza con el nombre de ese campo (test con «Inicio:», «**Desarrollo**»,
   «Meta de aprendizaje …» y variantes sin tildes).
4. Lo llevado se guarda solo por el autoguardado o «Guardar», con `version_edicion`. El JS no usa `innerHTML`.
5. La `seccion_V` v2 queda activa y la v1 sigue guardada sin cambios. Los DATOS de V traen I, J con horas y la
   duración. `VERSION_ARMADO` sube.
6. V muestra el aviso de horas (duración de C y horas de J).
7. La revisión avisa, sin bloquear el cierre, si hay actividades de J que no están en V o si V parece de una sola
   clase cuando J tiene varias actividades.
8. Los instrumentos nuevos traen `oa` en cada ítem, con un código de F (`enum` con Groq, validado al pegar). Los
   antiguos sin `oa` siguen abriendo y salen en «Sin OA asignado».
9. La tabla de especificaciones suma exactamente 100,0 % y el puntaje total es igual a `puntaje_maximo`. Avisa
   de un OA de F sin ítems y de un OA sobre el umbral, que es editable en el admin. Se ve en la vista, en la
   impresión y en el Word.
10. El Word del instrumento trae la ficha, la tabla, los ítems o la rúbrica, la escala de notas y la pauta de
    corrección. Las tildes y la ñ se ven bien en el contenido y en el nombre (`filename*=UTF-8''…`).
11. Cada guardado del instrumento crea una versión. Se puede ver cualquiera y restaurarla crea una nueva. La
    migración 029 deja la v1 de los instrumentos existentes.
12. «Pedir una modificación» pasa por la privacidad, los términos, las citas, el cupo y el registro con
    `ajuste = n`, respeta `ia_max_ajustes` y crea una versión nueva.
13. El admin sube la plantilla del plan anual (validada por sus marcas de texto), y `flask cargar-semillas` la
    instala.
14. «Descargar Word» de un año y nivel trae todos los planes propios de ese año y nivel, con los datos del
    profesor y la asignatura, el año y los OA o AE por período. Los períodos iguales y consecutivos se unen,
    las celdas largas crecen y los períodos vacíos quedan vacíos.
15. La grilla de especialidad la ve solo el admin (403 para un profesor). Muestra solo planes y resalta con texto
    los OA y AE sin cubrir en el año.
16. Un profesor con asignaturas de su especialidad sin un programa vigente ve el aviso con el camino para
    resolverlo.
18. Con Claude, ChatGPT o Gemini, «Dame ideas» para un campo de texto o una fila existente de I, J o K muestra,
    después de pegar, los mismos botones que con Groq. Con Groq, las filas también los tienen.
19. «Propuesta para toda la sección» existe en BC, H, D, G y ELM, con todas las IA. Las casillas propuestas son
    del catálogo, se marcan solo con «Marcar estas» y se pueden deshacer.
20. Todos los tests existentes siguen en verde. Las páginas nuevas pasan `test_t35_accesibilidad` y no se
    desbordan a 375 px.

## Tickets
Ver `docs/specs/2026-12-18-mejoras-desde-epa-oficial-tickets.md`.

## Estado
Borrador, 2026-12-18. Entrevista respondida por Macarena. Plantilla del plan anual analizada
(`documentos/Documentos2026/documentos/FORMATO PLAN ANUAL-2026.docx`, fuera del repo). Falta el OK de
Macarena.
