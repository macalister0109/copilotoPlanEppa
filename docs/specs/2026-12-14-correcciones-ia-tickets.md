# Correcciones del copiloto IA · tickets (2026-12-14)

Origen: pruebas del piloto en eppa.mjvirtual.cl. Flujo de-idea-a-ship en versión corta (sin entrevista ni spec aparte:
el problema y los criterios vienen del pedido de Macarena).

## Código involucrado

| Pieza | Dónde |
|---|---|
| Armado del prompt (INSTRUCCIONES / DATOS) | `app/services/prompts.py` → `armar()`, `_datos()`, `_autochequeo_completo()` |
| DATOS de la EPPA | `app/eppa/ayuda_ia.py` → `datos()`, `armar_pedido()` |
| Revisión de alineación (anexo, esquema, puntajes) | `app/eppa/revision_ia.py` → `_anexo()`, `ESQUEMA`, `interpretar()` |
| Llamada a Groq | `app/services/ia.py` → `OpenAICompatAdapter.pedir()`, `pedir()`, `_interpretar()` |
| Registro de cada sugerencia | `app/services/uso_ia.py` → `registrar()` (tabla `sugerencia_ia`) |
| Detector de datos de estudiantes | `app/services/privacidad.py` → `detectar()`; uso en `ayuda_ia.datos_de_estudiantes()` |
| Rutas | `app/eppa/__init__.py` → `ayuda_ia()`, `revisar_alineacion()`, `guardar_seccion()` |
| Plantillas | `app/templates/_panel_ia.html`, `app/templates/eppa/seccion.html` |
| Textos de prompt sembrados | `migrations/008_prompts_y_catalogos_ia.sql` (`sistema_base`, `revision_alineacion`, …) |

## Hallazgos de la revisión (afectan el plan)

1. **No hay Alembic.** El proyecto usa migraciones SQL numeradas (`migrations/NNN_*.sql`, runner en
   `app/migraciones.py`, `flask db-migrate`). Propuesta: seguir esa convención (`014_…sql`) en vez de agregar Alembic.
2. **La causa del T01 es doble:** `prompts.armar()` ya acepta `nota_alcance`, pero `ayuda_ia` y `revision_ia` nunca
   se lo pasan. Además existe `asignatura_modulo.nota_alcance`, que edita el admin. La propuesta es mandar ambas
   (la de la asignatura y la de la EPPA) en líneas separadas.
3. **El modelo hoy está en la tabla `config` (`ia_modelo`)** y se edita en /admin/ia. T08 pide leerlo de `.env`.
4. **`sugerencia_ia` ya guarda `modelo` y `prompt_versiones`** (versión de cada capa). Para T08 solo falta la versión del
   armado en código (bloques de formato, verificaciones): se agrega como `"armado": N` dentro de `prompt_versiones`, sin
   cambiar la tabla.
5. **La revisión de alineación usa "copiar prompt" por defecto** (`ia_proveedor_revision` = manual). Con structured outputs
   (T02) el esquema sale del prompt solo cuando el proveedor es Groq; en modo manual, Claude necesita el esquema en
   el texto, así que ahí se mantiene.
6. **"Enviar igual" ya existe** (`confirmar_privacidad=1`) y tiene un test que pasa. T06 lo renombra a `confirmado_pii`
   (y acepta el nombre antiguo para no romper formularios abiertos). Además agrega el registro de uso y los tests de
   "Guardar y seguir".
7. **Strict mode de Groq** exige `additionalProperties: false` y todas las propiedades en `required`. El `ESQUEMA` actual tiene
   campos opcionales (`resumen`, `pregunta`, `comentario`), así que hay que dejarlos requeridos y nullable.
8. **Entorno local:** no hay `.venv` ni `.env`, y ni MariaDB (Docker) ni XAMPP están corriendo. Para la fase TDD necesito
   levantar una BD de test.

## Fixture común

`tests/fixture_eppa_programacion.py`: módulo "Programación y bases de datos" (EMTP), 3° F, período 1. Incluye OA 1 con
su texto oficial ("Desarrollar programas y rutinas de baja y mediana complejidad que involucren estructuras y bases de
datos…"), AE 1 (algoritmos y diagramas de flujo), OA genérico C y el autochequeo del colegio. Las secciones I, D, J, K,
G, E, L y M quedan vacías, y el acuerdo es "Esta unidad no incluye bases de datos". Antes de tocar nada se guarda el
prompt de alineación armado con esta EPPA en `docs/specs/2026-12-14-prompt-alineacion-antes.txt`.

## Tickets (en orden)

### T08 · Modelo configurable · depende de: —
- `GROQ_MODEL` en `.env` (por defecto `openai/gpt-oss-120b`). Se lee en `create_app` → `app.config["GROQ_MODEL"]`.
- Precedencia propuesta: **`.env` manda**. /admin/ia muestra el modelo como dato de solo lectura y se elimina la
  lectura de `config.ia_modelo`.
- `prompt_versiones` incluye `"armado": VERSION_ARMADO` (constante en `prompts.py`, que se sube con cada cambio de formato).
- `.env.example` documenta `GROQ_MODEL`.
- **Criterios:** (1) cambiar `GROQ_MODEL` cambia el `model` del cuerpo enviado a Groq (test con `urlopen` simulado).
  (2) La fila de `sugerencia_ia` guarda el modelo y `"armado"`.

### T03 · Autochequeo sin duplicar + tamaño en el log · depende de: T08
- En `alineacion`, `armar()` deja de agregar `_autochequeo_completo()`; queda solo la lista `[item_id]` del anexo.
- `ia.pedir()` registra en el log `prompt ~N tokens (accion=…)` con N = caracteres / 4.
- **Criterios:** (1) cada ítem del autochequeo aparece una sola vez en el prompt de alineación. (2) El log trae el tamaño.

### T02 · Reglas separadas por tipo de tarea · depende de: T03
- `sistema_base` v2 (migración 014): rol, principio, reglas de contenido y marco, **sin** formato ni largo.
- El bloque de formato va en código (`prompts.FORMATO`), al final de INSTRUCCIONES:
  - ideas/revisar: "Texto plano, listas con guiones, sin markdown. Máximo unas 150 palabras."
  - alineación: "Responde solo con JSON." (sin límite en prosa). `revision_alineacion` v2 quita "Máximo unas 200 palabras".
- Groq + alineación: `response_format = {"type": "json_schema", "json_schema": {"name": "revision", "strict": true,
  "schema": ESQUEMA}}`, con el esquema fuera del prompt. Modo manual: el esquema sigue en el prompt.
- Validación con `jsonschema` (nueva dependencia), que reemplaza al validador casero. Los mensajes en español se mantienen
  formateando `error.path`.
- Si no valida: un reintento. Si vuelve a fallar: "El copiloto no pudo armar la revisión. Intenta de nuevo en un rato o usa
  copiar prompt." (200, sin 500).
- **Criterios:** (1) el prompt de alineación no contiene "texto plano" ni "150 palabras". (2) Un JSON inválido simulado
  produce exactamente un reintento y luego un error controlado, sin 500.

### T01 · Acuerdo de alcance por EPPA · depende de: T02
- Migración 014: `eppa.acuerdo_alcance TEXT NULL` y `eppa.terminos_excluidos TEXT NULL` (uno por línea).
- Bloque "Acuerdos y restricciones de esta unidad" visible en **todas** las secciones, como un `<details>` sobre el panel de
  IA. Lo edita solo el responsable (igual que el resto de la EPPA, T22b); el resto lo ve en solo lectura. Usa la ruta nueva
  `POST /eppa/<id>/acuerdo`, que vuelve a la misma sección.
- Términos sugeridos: archivo `app/services/terminos_alcance.py`, que mapea temas a términos (p. ej. "bases de datos" →
  base de datos, bases de datos, SQL, consultas, tabla de datos). Si el acuerdo menciona un tema y la lista está vacía, se
  precarga; el docente la edita.
- DATOS de todas las tareas (ideas, revisar, alineación) llevan `Acuerdo de alcance: <texto>`, y la línea se omite si está
  vacío. La nota de la asignatura (admin) va como `Acuerdo de alcance de la asignatura: …`.
- Regla nueva en `sistema_base` v2: "- Si DATOS trae un acuerdo de alcance, respétalo siempre: no propongas, no sugieras y no
  marques como faltante lo que el acuerdo excluye, aunque aparezca en el texto oficial del OA."
- Verificación posterior en `ia.pedir()`: si la respuesta menciona un término excluido (sin distinguir mayúsculas ni tildes,
  palabra completa), reintenta **una vez** con el mensaje corrector "Tu respuesta anterior mencionó <términos>, que el
  acuerdo de alcance excluye. Rehazla sin proponerlos." Si vuelve a fallar, muestra la respuesta con el aviso "Ojo: la
  respuesta menciona temas que el acuerdo excluye (…)". Solo cuenta 1 consulta del límite diario.
- Comentarios de codocentes: **nunca** entran a DATOS (se agrega un test que lo asegura).
- **Criterios:** (1) con "Esta unidad no incluye bases de datos", el prompt de ideas, revisar y alineación contiene la
  línea. (2) Una respuesta simulada con "base de datos" gatilla exactamente un reintento. (3) El texto de un comentario
  de la sección no aparece en el prompt.

### T04 · No puntuar con IA lo vacío · depende de: T01
- `revision_ia`: mapa ítem → sección; se usa `sec.completas()` o el contenido de cada sección para separar los ítems.
  Los ítems de secciones sin contenido quedan con puntaje 0 y comentario "Sección sin completar", sin IA.
- Los eslabones solo se piden si sus dos extremos tienen contenido (mapa eslabón → par de secciones). DATOS ya no lista
  las secciones "(sin completar)" en la alineación.
- `interpretar()` combina los ítems de la IA con los ceros automáticos.
- Si no queda nada por revisar, no se llama a la IA: se muestran los chequeos automáticos y se guarda una revisión solo con ceros.
- UI: la columna se llama "Puntaje sugerido", con la nota "Estimación del copiloto; la evaluación oficial la hace UTP".
- **Criterios:** (1) con la EPPA de ejemplo, los ítems de I, D, J, K, G, E, L y M quedan en 0 sin pasar por la IA (no
  aparecen en el prompt). (2) Una EPPA vacía no llama a Groq (adaptador simulado que falla si se llama).

### T05 · No inventar textos oficiales · depende de: T01
- Regla en `sistema_base` v2: "Si citas un OA, AE o competencia entre comillas, copia el texto exacto de DATOS. Si no,
  menciona solo su código, sin comillas."
- `app/services/citas.py` → `corregir_citas(texto, textos_oficiales)`. Para cada `OA|AE|competencia … "…"` (también con
  “ ” y « »), si la cita normalizada (minúsculas, sin tildes ni espacios extra, tolerando "…" final) no está dentro de los
  textos de DATOS, se quitan las comillas y se agrega " (paráfrasis)". Se aplica a ideas/revisar y a los textos del JSON de
  alineación.
- **Criterio:** una respuesta simulada con una cita falsa se muestra sin comillas y con "(paráfrasis)", y una cita real se
  deja igual.

### T06 · Detector de datos de estudiantes · depende de: —
- Lista de palabras comunes con mayúscula en `app/services/palabras_no_nombres.txt` (tu, mi, el, la, primer, primera,
  nuevo, sistema, mundo, …), sumada a la lista actual. El detector ignora las coincidencias que contienen una de ellas.
- `datos_de_estudiantes()` ya no analiza Título (B), Materiales (L) ni Anexos (M).
- Marca `confirmado_pii=1` (se acepta también `confirmar_privacidad`) en ambos "Enviar igual". El backend la respeta.
- Migración 014: tabla `pii_confirmacion (id, usuario_id, eppa_id, seccion, creado_en)`, **sin texto**. Se escribe una
  fila por cada "Enviar igual" que llega a la IA.
- "Guardar" / "Guardar y seguir" no pasan por el detector (hoy ya es así; se blinda con un test).
- **Criterios:** (1) "De la idea al algoritmo: tu Primer Sistema Funcional" no se marca. (2) Con `confirmado_pii=1` la
  solicitud llega a la IA y queda una fila en `pii_confirmacion`. (3) "Guardar y seguir" redirige a la sección siguiente
  aunque el texto tenga un nombre detectado.

### T07 · Formato de las respuestas · depende de: T02
- Dependencias `markdown` y `bleach`. Filtro Jinja `md_seguro`: markdown → HTML →
  `bleach.clean` con tags p, ul, ol, li, strong, em, br, sin atributos y `strip=True`.
- `_panel_ia.html` y el texto pegado guardado usan `{{ respuesta.texto | md_seguro }}`. En `panel_ia.js`, lo pegado se sigue
  mostrando con textContent (el servidor puede devolver `html` ya limpio si se quiere más adelante; queda fuera de alcance).
- **Criterio:** `**Opción 1**` → `<strong>Opción 1</strong>` y `<script>` se elimina (test del filtro y test de la página).

## Fuera de alcance
- Enviar los comentarios de codocentes a la IA (decisión de diseño).
- Cambiar el proveedor por defecto de la revisión (sigue manual).
- Deploy al VPS y push a `main`: solo con confirmación.

## Cierre
Suite completa en verde, review contra estos criterios y retro. Al final, prompt de alineación de la EPPA de ejemplo
**antes / después** (caracteres, ~tokens y diff).

---

## Estado (2026-12-14)

Todos los tickets están hechos, cada uno en su commit, en la rama `correcciones-ia`. La suite completa corrió en
verde: 759 tests pasan y 2 se saltan.

Hubo dos ajustes al plan:
- La regla del acuerdo (T01) y la de las citas (T05) entraron en la misma `sistema_base` v2 de la migración 014,
  junto con el cambio de formato de T02. Así se crea una sola versión nueva en vez de tres. Las migraciones quedaron:
  014 (prompts), 015 (acuerdo) y 016 (`pii_confirmacion`).
- T04: cuando no hay nada que revisar, se muestra el aviso y los chequeos, pero no se guarda una revisión vacía.
  Si se guardara, el paso «Revisión» quedaría con ✓ en una EPPA vacía.

## Review contra los criterios

| Ticket | Criterio | Estado | Evidencia |
|---|---|---|---|
| T01 | 1. La línea del acuerdo va en el prompt de ideas, revisar y alineación | ✅ | `test_c01_acuerdo::test_acuerdo_en_datos_de_todas_las_tareas` |
| T01 | 2. «base de datos» en la respuesta gatilla exactamente un reintento | ✅ | `test_respuesta_con_termino_excluido_reintenta_una_vez`, `test_si_vuelve_a_fallar_muestra_la_respuesta_con_aviso` |
| T01 | 3. Los comentarios no van en el prompt | ✅ | `test_comentarios_no_van_a_la_ia` |
| T02 | 1. El prompt de alineación no dice «texto plano» ni «150 palabras» | ✅ | `test_c02_formato::test_alineacion_sin_reglas_de_texto` |
| T02 | 2. Un JSON inválido produce un reintento y un error controlado, sin 500 | ✅ | `test_json_invalido_reintenta_una_vez_y_muestra_error_amable` |
| T03 | Cada ítem del autochequeo aparece una sola vez | ✅ | `test_c03_autochequeo::test_cada_item_una_sola_vez` |
| T04 | 1. Las secciones vacías de la EPPA de ejemplo quedan en 0 sin pasar por la IA | ✅ | `test_c04_vacias::test_vacias_quedan_en_cero_sin_pasar_por_la_ia` y `test_prompt_solo_con_items...` |
| T04 | 2. Una EPPA vacía no llama a Groq | ✅ | `test_eppa_vacia_no_llama_a_la_ia` |
| T05 | Una cita falsa se muestra sin comillas y con «(paráfrasis)» | ✅ | `test_c05_citas` (unitario, ideas y alineación) |
| T06 | 1. «tu Primer Sistema Funcional» no se marca | ✅ | `test_c06_pii::test_palabras_comunes_no_son_nombres` |
| T06 | 2. Con `confirmado_pii=1` la solicitud llega a la IA | ✅ | `test_con_confirmado_pii_llega_a_la_ia_y_se_registra` |
| T06 | 3. «Guardar y seguir» funciona con un aviso activo | ✅ | `test_guardar_y_seguir_funciona_con_un_nombre` |
| T07 | `**Opción 1**` sale en negrita y el `<script>` se elimina | ✅ | `test_c07_markdown` |
| T08 | Cambiar `GROQ_MODEL` cambia el modelo de la llamada | ✅ | `test_c08_modelo::test_groq_model_cambia_el_modelo_de_la_llamada` |

Revisión general:
- **SQL:** todo va parametrizado. El único texto armado a mano es la lista de columnas de `revision_ia`,
  que sale de constantes.
- **Permisos:** solo el responsable edita el acuerdo (403 para el codocente, con test). La EPPA tiene que estar
  en borrador.
- **Validación:** el acuerdo tiene un máximo de 2.000 caracteres. Los términos tienen un máximo de 30 y de
  60 caracteres cada uno.
- **Secretos:** la clave y el modelo están en `.env`. Además, `GROQ_MODEL` se agregó a `docker-compose.prod.yml`,
  que pasa las variables una por una.
- **Errores:** si Groq falla se cae a «copiar prompt» como antes, y ese prompt sí trae el esquema. Un JSON inválido
  muestra un mensaje amable.

## Pendiente o por verificar (tickets nuevos)

- **C09 · Probar structured outputs contra Groq real.** Todos los tests usan un Groq falso. Hay que confirmar que
  `openai/gpt-oss-120b` acepta el esquema estricto (`type: ["string","null"]`, sin `minLength`). Si Groq responde
  400, hoy se cae a «copiar prompt» con el aviso. Hay que agregar un test `-m ia_real`.
- **C10 · Antes del deploy:** revisar en producción `SELECT valor FROM config WHERE clave = 'ia_modelo'`. Desde
  ahora ese valor se ignora: si el admin había elegido otro modelo, hay que copiarlo a `GROQ_MODEL` en el `.env`
  del VPS.
- **C11 · Falsos reintentos del acuerdo:** si la IA dice «no incluimos bases de datos», igual se reintenta y, si lo
  repite, se muestra el aviso. Hay que decidir si vale la pena ignorar las menciones negadas.
- **C12 · Ver `pii_confirmacion`:** falta una vista en /admin/uso con los «Enviar igual» por sección, para ajustar
  el detector.
- **C13 · Respuesta pegada:** al pegar desde Claude (modo manual) no se revisan los términos excluidos. Podría
  mostrar el mismo aviso.
- Cambio menor: con `jsonschema`, un texto de solo espacios ya no cuenta como vacío en `minLength`. Antes se
  quitaban los espacios.

## Prompt de alineación, antes y después (EPPA de ejemplo)

| | Caracteres | ~Tokens |
|---|---|---|
| Antes (`…-antes.txt`) | 8.589 | 2.147 |
| Después, modo manual (`…-despues.txt`) | 7.057 | 1.764 (−18 %) |
| Después, Groq (`…-despues-groq.txt`, el esquema va en la llamada) | 6.024 | 1.506 (−30 %) |

Para regenerarlos: `PROMPT_SALIDA=docs/specs/archivo.txt python -m pytest tests/capturar_prompt.py`.

### C14 · Modelo propio para «Dame ideas» (pedido después del deploy)
- `GROQ_MODEL_IDEAS` en `.env` (opcional; si está vacío se usa `GROQ_MODEL`). Groq cuenta la cuota por modelo, así
  que las ideas no gastan la de las revisiones. /admin/ia muestra los dos modelos en solo lectura.
- **Criterios:** «Dame ideas» usa `GROQ_MODEL_IDEAS` y «Revisa lo que escribí» usa `GROQ_MODEL`; sin
  `GROQ_MODEL_IDEAS`, todo usa `GROQ_MODEL` (`tests/test_c14_modelo_ideas.py`).

### C15 · Fórmula de la meta y grados de la tarea auténtica (jornada del colegio, 2026-12)
- Migración 017: `seccion_H` nueva (activa) con la fórmula (verbo en infinitivo + tarea auténtica + verbo en
  gerundio + contenido específico + contenido actitudinal), los grados de autenticidad y «al revisar, indica cuál
  de las cinco partes falta». La guía visible en la sección H está en `templates/eppa/_guia_meta.html`.
- Los ejemplos de metas de la jornada no van al repo (es público): se cargan en el VPS en `ejemplo_eppa`.
- **Criterios:** el prompt de H trae la fórmula y los grados; la pantalla de H los muestra y las otras secciones
  no (`tests/test_c15_meta_formula.py`).

## C17 – La revisión de la meta no inventa partes faltantes (hecho)

Caso real: la meta decía «usando secuencias…» y «Demostrando perseverancia…», y el copiloto respondió que no
había gerundio, y pidió agregar el OA y el nivel de autenticidad dentro de la meta.
- Migración `018_prompt_meta_gerundio.sql`: versión 3 de `seccion_H` (la activa más cuatro reglas): citar la
  palabra exacta antes de decir que falta una parte, «usando/utilizando» es gerundio débil (no faltante), integrar
  la actitud en la misma oración, no pedir el OA ni el nivel de autenticidad en la meta.
- Tests: `tests/test_c17_meta_gerundio.py`; `test_t12` actualizado (seccion_H pasa a v3).
- Despliegue: requiere `flask db-migrate`.

## C18 – Límites de Groq claros, razonamiento corto y revisión visible (hecho)

- Un 429 ya no dice siempre «se agotó la cuota»: se lee el mensaje de Groq. Límite por minuto → «Espera unos N
  segundos y vuelve a intentar» (de «try again in …» o de la cabecera Retry-After); tope diario → «cuota diaria
  … se libera en unos N minutos»; sin detalle → el mensaje general. El detalle de Groq queda en el log (warning).
- `reasoning_effort` (config `GROQ_RAZONAMIENTO`, por defecto `low`) en «Dame ideas» y «Revisa lo que escribí»,
  solo con modelos `openai/gpt-oss*`. La revisión de alineación usa el del modelo.
- Revisión de alineación: el formulario apunta a `#ayuda-ia` (la página baja sola al panel del prompt) y, en modo
  manual, el botón dice «Armar prompt de revisión» / «Armar prompt para revisar de nuevo».
- Tests: `tests/test_c18_limites_groq.py`; `groq_falso` admite cuerpo y cabeceras de error; `test_t30` actualizado.
- Despliegue: rebuild, sin migraciones. Opcional en `.env`: `GROQ_RAZONAMIENTO`.
