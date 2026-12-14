# Formato EPA (sistema nuevo del colegio)

## Objetivo
Exportar la EPPA en el formato «Estrategia para el aprendizaje - EPA» del sistema nuevo del colegio, bloque por
bloque y con un botón «Copiar» en cada uno, para pegarla campo por campo. El Word A–M se mantiene.

## Alcance
**Incluye**
- Cuatro campos nuevos en la EPPA para «Eventos de aprendizaje»: Experiencia, Inicio, Desarrollo y Cierre, en una
  sección nueva del asistente («V · Eventos»), con «Dame ideas» y «Revisa lo que escribí».
- En Exportar, un bloque «Formato EPA (sistema nuevo)» con estos campos, en este orden y cada uno con «Copiar»:

  | Bloque EPA | Sale de |
  |---|---|
  | Antecedentes generales | A: docentes, asignatura, nivel, «Período N, año» |
  | Unidad | B: título |
  | Duración | C: «N hrs.» |
  | Contenidos Mineduc | F: OA y AE elegidos |
  | Tarea auténtica | H: tarea auténtica |
  | Meta de aprendizaje | H: meta |
  | Evaluaciones Formativas | K: diagnósticas y formativas |
  | Evaluaciones Sumativas | K: sumativas |
  | Eventos de aprendizaje: Experiencia, Inicio, Desarrollo, Cierre | V (nuevo) |
  | Anexos Pedagógicos | L: materiales y M: anexos |

- Texto apto para pegar: sin «·» (el sistema nuevo lo convierte en «Â·»). Las evaluaciones quedan como
  «Pauta de cotejo - actividad 1: qué evalúa».

**No incluye**
- Descargar el formato EPA como PDF o Word (se copia campo por campo).
- Cambiar el Word A–M ni la revisión de alineación: la rúbrica del colegio sigue siendo la de A–M, así que los
  eventos no se puntúan.
- D (estrategia), E (descripción), G (sello), I (metas parciales) y J (actividades) no van en el EPA: siguen
  en el Word A–M.

## Modelo de datos
Migración `019_eventos_aprendizaje.sql`:
```sql
ALTER TABLE eppa ADD COLUMN experiencia TEXT NULL, ADD COLUMN inicio TEXT NULL,
  ADD COLUMN desarrollo TEXT NULL, ADD COLUMN cierre TEXT NULL
```
y la plantilla de prompt `seccion_V` v1 (qué es cada momento: Experiencia = el desafío y lo que vivirán;
Inicio = activar conocimientos previos y presentar el desafío; Desarrollo = el trabajo de los estudiantes
con la actividad clave; Cierre = metacognición y salida).

## Rutas y permisos
- `GET/POST /eppa/<id>/v`: la sección nueva, con las mismas reglas que las demás (edita el responsable mientras
  está en borrador; codocentes leen y comentan).
- `GET /eppa/<id>/exportar`: el bloque EPA, para cualquier docente de la EPPA (como hoy).

## Decisiones
- **Campos propios** (no derivados de J ni redactados solo por la IA): así lo pidió Macarena.
- **Opcionales:** no impiden cerrar la EPPA, porque el formato oficial A–M no los tiene.
- **Sección después de J:** los eventos se escriben cuando ya están las actividades. La letra `V` no choca con
  A–M (`seccion_actual` es CHAR(1)).
- **Diagnósticas en «Evaluaciones Formativas»:** el EPA solo tiene Formativas y Sumativas.
- **Materiales y anexos juntos** en «Anexos Pedagógicos», como en el PDF de ejemplo.

## Riesgos
- Migración aditiva (columnas NULL): no destructiva; igual respaldar antes en el VPS.
- Si el sistema nuevo cambia sus campos, hay que ajustar el mapeo (está en un solo lugar: `exportar.armar_epa`).

## Criterios de aceptación
1. La sección «V · Eventos» aparece después de J, guarda los cuatro campos y no bloquea el cierre.
2. «Dame ideas» y «Revisa lo que escribí» funcionan en V, con las actividades de J como datos.
3. Exportar muestra el bloque EPA con los 10 bloques en el orden de la tabla; los vacíos dicen «(sin completar)».
4. Cada bloque tiene su botón «Copiar» que copia solo ese texto.
5. Ningún texto del bloque EPA contiene «·».
6. Las evaluaciones se separan en Formativas (con diagnósticas) y Sumativas.
7. El Word A–M y su texto no cambian.

## Tickets
- **E01** – Migración 019 (cuatro columnas y prompt `seccion_V`) · criterios 1, 2 · depende de: nada
- **E02** – Sección V en el asistente (campos, guardado, orden, no bloquea el cierre, IA) · 1, 2 · E01
- **E03** – `exportar.armar_epa(eppa)`: los 10 bloques, sin «·», evaluaciones separadas · 3, 5, 6, 7 · E01
- **E04** – Vista Exportar: bloque «Formato EPA» con «Copiar» por bloque · 3, 4 · E03

## Estado
- E01 hecho: `migrations/019_eventos_aprendizaje.sql`, `seccion_V` en `prompts.SECCIONES` y en el admin de prompts ·
  `tests/test_e01_eventos_migracion.py`.
- E02 hecho: sección `v` en `secciones.py` (después de J, campos opcionales, `LETRAS_IA`), eventos en los DATOS de
  la IA solo si tienen texto o si es la sección V · `tests/test_e02_seccion_eventos.py` (t23 y t27 con el orden nuevo).
- E03 hecho: `app/services/exportar_epa.py` · `tests/test_e03_armar_epa.py`.
- E04 hecho: bloque en `eppa/exportar.html` con «Copiar» por bloque · `tests/test_e04_vista_epa.py`.
- Despliegue: rebuild y `flask db-migrate` (aplica la 019).
