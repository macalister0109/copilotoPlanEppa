# Mejoras al panel de IA: transparencia, llevar la idea al campo, ajustes, glosario y filtros

## Objetivo
Incorporar al copiloto, a nuestra manera, cuatro detalles de uso de la IA del módulo EPA 3.0 oficial (portal Mi
Marista) y una mejora de listado:
- ver qué recibió la IA;
- llevar una idea al campo sin copiar y pegar;
- pedir ajustes a la respuesta;
- consultar un glosario del modelo;
- filtrar «Mis EPPA».

No se copia la estructura ni la interfaz de la oficial: se mantienen el orden A→F→B/C→H→I→D→J→K→… y las guías por
sección.

## Alcance

### 1. Transparencia: qué recibió la IA (R01)
- **Dónde:** bajo cada respuesta automática (Groq). Aplica a todos los paneles: «Dame ideas», «Revisa lo que
  escribí», la revisión de alineación y los instrumentos de evaluación. En el modo copiar y pegar, el prompt ya
  se ve y no cambia nada (decisión de Macarena).
- **Dos bloques `<details>`, cerrados por defecto:**
  - **«Lo que recibió la IA»:** la parte DATOS del prompt, es decir, los OA y AE y los campos de la EPPA usados,
    tal como se enviaron.
  - **«Prompt enviado»:** el texto completo enviado, en un `<pre>` de solo lectura que se ajusta a 375 px. En
    los instrumentos con Groq es el prompt estructurado que de verdad se envió, no el de copiar y pegar.
- **El prompt queda guardado (decisión de Macarena, 2026-12-18):** cuando Groq responde bien, la alineación y
  los instrumentos guardan el resultado y recargan la página, y el prompt se perdía. Ahora:
  - cada sugerencia guarda el prompt enviado (o el copiado, si fue de copiar y pegar) en
    `sugerencia_ia.prompt` (migración 025);
  - la recarga lleva `?sugerencia=<id>`, y la página lo muestra solo si esa fila es del mismo docente, de la
    misma EPPA y de la misma acción.
- **Qué no se muestra:**
  - el nombre del modelo, las claves ni los encabezados de la petición;
  - nada de otros usuarios, porque el prompt solo lleva la EPPA propia.

### 2. Llevar una idea al campo: Reemplazar, Agregar al final y Deshacer (R02)
- **Cuándo aparece:** en «Dame ideas», cuando la respuesta corresponde a un campo simple de tipo `area` o
  `texto`. Es el campo de `ideas_campo.js` o, sin cursor, el primer campo vacío.
- **Una idea a elección (decisión de Macarena):**
  - Cada elemento de primer nivel de la lista de la respuesta (con guion o numerado) lleva sus botones
    «Reemplazar» y «Agregar al final».
  - Si la respuesta no viene en lista, los botones aparecen una sola vez, para el texto completo.
  - Lo que se inserta es texto plano: sin marcas de Markdown ni el guion inicial.
- **El docente decide:** nada se inserta sin su clic.
  - Después de insertar aparece «Deshacer», que restaura el valor anterior mientras siga en la sección. Es una
    pila en memoria: varios deshacer seguidos vuelven atrás paso a paso.
  - «Agregar al final» separa con una línea en blanco. Si el campo ya termina con esa idea, no la duplica y
    avisa «Esa idea ya está al final del campo».
- **Sin camino paralelo a la BD:** el script escribe en el campo del formulario y dispara `input`. El
  autoguardado normal guarda con `version_edicion` y CSRF.
- **Accesible:** los botones dicen a qué campo van («Agregar al final de «Cómo se viven en la unidad»»), y el
  resultado se anuncia en una región `aria-live`. Sin JavaScript no aparecen y el panel queda como hoy.
- **Pendiente (fuera de la v1):** chips y filas de I, J y K.

### 3. «Pide un ajuste» (R03, R04)
- **Dónde:** bajo una respuesta automática (Groq) de «Dame ideas» o «Revisa lo que escribí». Es un cuadro con
  ejemplos («más corto», «que mencione el kiosco») que continúa la misma conversación.
- **Solo con Groq (decisión de Macarena):** en copiar y pegar, la conversación sigue en esa IA, y el panel lo
  dice en una línea.
- **Máximo de ajustes:** 4 por respuesta por defecto (`config.ia_max_ajustes`, editable en Administración →
  IA). Al llegar al máximo, el cuadro se reemplaza por «Llegaste al máximo de ajustes: pide ideas de nuevo».
- **Sin historial en la BD ni en la sesión.** La cookie de sesión de Flask no alcanza, porque son unos 4 KB.
  - El servidor vuelve a armar el prompt original desde la EPPA, como en «Dame ideas».
  - Las respuestas y los ajustes anteriores viajan en campos ocultos del formulario.
  - En la BD solo queda el registro de uso: una fila en `sugerencia_ia` por ajuste, con
    `prompt_versiones.ajuste = n`.
- **Cada ajuste pasa por los mismos controles que el pedido original:**
  - privacidad (`privacidad.detectar`) sobre el ajuste y los turnos anteriores, con el aviso «Enviar igual» y
    su registro;
  - términos excluidos del acuerdo de alcance;
  - `corregir_citas` en la respuesta;
  - cupo diario en `uso_ia`: cada ajuste cuenta como una consulta;
  - límites de Groq (C18): el aviso por minuto o por tope diario se muestra y la conversación anterior se
    conserva.
- **Si la EPPA cambió entre turnos** (por el autoguardado), el prompt original se arma con lo guardado. Es lo
  que el docente ve en pantalla.

### 4. Glosario del modelo (R05, R06)
- **Tabla `glosario_termino` (migración 026):** término, definición, secciones relacionadas, orden y activo.
- **Los 14 términos de la portada oficial**, con la definición **vacía**:
  - Socioconstructivismo, Alineamiento curricular, Competencia y Métodos activos;
  - Meta de aprendizaje, Tarea auténtica y Recursos de aprendizaje;
  - Aprendizaje situado, Aprendizaje profundo y Aprendizaje significativo;
  - Evaluación formativa, Evaluación para el aprendizaje, Objetivo de aprendizaje y Problema auténtico.
- **Las definiciones las carga Macarena** con los textos del modelo marista. No se inventan ni se generan con IA.
- **Secciones relacionadas:** van con una propuesta inicial que Macarena revisa en el admin. No tocan las
  definiciones.

  | Término | Secciones |
  |---|---|
  | Objetivo de aprendizaje | F |
  | Alineamiento curricular | F, H, K |
  | Meta de aprendizaje | H, I |
  | Tarea auténtica | H |
  | Problema auténtico | H |
  | Aprendizaje situado | H, J |
  | Aprendizaje profundo | H, I |
  | Socioconstructivismo | D, J |
  | Métodos activos | D, J |
  | Aprendizaje significativo | J |
  | Evaluación formativa | K |
  | Evaluación para el aprendizaje | K |
  | Competencia | G |
  | Recursos de aprendizaje | E/L/M |

- **Administración → Glosario:** lista y edición con el mismo estilo que Ejemplos y Opciones. Tiene término,
  definición, casillas de secciones, orden y activo. Solo el admin.
- **En la guía de cada sección (`guia-seccion`):**
  - un bloque «¿Qué significa…?» con los términos relacionados;
  - cada término es un `<details>` que abre su definición sin salir de la página (sin JavaScript);
  - un término sin definición o inactivo no se muestra.

### 5. Filtros en «Mis EPPA» (R07, prioridad baja)
- **Filtros por GET**, para poder compartir el enlace: año, período, asignatura o módulo y estado (borrador o
  cerrada). Las opciones salen de las EPPA del propio usuario.
- **Para el admin, filtro por profesor:** compatible con «ver como». **Pregunta abierta para R07:** hoy el admin
  solo ve sus propias EPPA y no puede abrir las de otros (`exigir_docente_de_eppa`). Un filtro por profesor
  exige que el admin vea las EPPA de otros, aunque sea solo en el listado. Lo confirmo con Macarena antes de
  empezar R07.

## Modelo de datos
- **Migración `025_sugerencia_prompt.sql` (R01):**
  ```sql
  ALTER TABLE sugerencia_ia ADD COLUMN prompt MEDIUMTEXT NULL;
  ```
- **Migración `026_glosario.sql`:**
  ```sql
  CREATE TABLE glosario_termino (
    id INT AUTO_INCREMENT PRIMARY KEY,
    termino VARCHAR(80) NOT NULL UNIQUE,
    definicion TEXT NULL,
    secciones VARCHAR(60) NOT NULL DEFAULT '',   -- slugs separados por coma: "h,i"
    orden INT NOT NULL DEFAULT 0,
    activo BOOLEAN NOT NULL DEFAULT TRUE
  );
  INSERT INTO glosario_termino (termino, secciones, orden) VALUES (...);  -- los 14, sin definición
  ```
- **`config.ia_max_ajustes`:** se lee con un valor por defecto (4), así que no necesita migración. El admin lo
  guarda en la tabla `config` existente.
- **Nada más cambia en la estructura.** El prompt guardado repite texto de la EPPA que ya está en la BD.

## Rutas y permisos
- `POST /eppa/<id>/ia/<slug>/<accion>/ajuste`: solo el responsable de la EPPA (`exigir_responsable`), con
  CSRF. `accion` es `ideas` o `revisar`.
- `GET/POST /admin/glosario` y `/admin/glosario/<id>`: solo el admin.
- `GET /eppa/?anio=&periodo=&asignatura=&estado=` (y `profesor=` para el admin, según R07).

## Decisiones
- **Una idea a elección:** insertar toda la respuesta obliga a borrar las otras opciones, que es justo el error
  de la oficial.
- **Transparencia en todos los paneles:** el docente siempre puede ver qué salió del colegio.
- **Chat solo con Groq:** en copiar y pegar, la conversación ya ocurre en la otra IA.
- **Historial en el formulario y no en la sesión:** la cookie no alcanza, y guardarlo en la BD contradice «solo
  en la sesión de esa sección».
- **Glosario sin definiciones:** inventar o generar con IA el modelo marista choca con el cuidado de las citas
  oficiales.
- **Un PR por grupo pequeño:**
  - R01;
  - R02;
  - R03 y R04;
  - R05 y R06;
  - R07.
- **Sin dependencias nuevas.**

## Riesgos
- **Privacidad:**
  - el panel muestra el prompt solo al docente de la EPPA, que ya ve esos datos;
  - los ajustes pasan por `privacidad.detectar`.
- **Manipulación de campos ocultos:** el docente solo puede alterar su propia conversación.
  - El máximo de ajustes se revisa en el servidor con lo que llega.
  - El cupo diario de `uso_ia` limita el abuso.
  - Todo el texto de los turnos vuelve a pasar por la privacidad.
- **Tamaño del prompt:** 4 ajustes de unas 150 palabras caben en los 8.000 tokens por minuto de Groq. Si Groq
  avisa del límite, se ve el aviso de C18.
- **Duplicados al insertar:** el test de «Agregar al final» dos veces es obligatorio.

## Criterios de aceptación
1. Una respuesta automática de «Dame ideas», «Revisa», la alineación o un instrumento muestra «Lo que recibió la
   IA» y «Prompt enviado», cerrados, con lo enviado tal cual. No aparece el modelo ni ninguna clave. En copiar y
   pegar no se agregan.
2. Las páginas con esos bloques pasan `test_t35_accesibilidad` y no se desbordan a 375 px
   (`test_t35_visual_375`).
3. En «Dame ideas» con un campo `area` o `texto`, cada idea de la lista tiene «Reemplazar» y «Agregar al final».
   Sin lista, hay un solo par. Con chips, una fila o la sección completa, no hay botones.
4. «Agregar al final» pulsado dos veces seguidas deja la idea una sola vez y avisa. «Deshacer» restaura el valor
   anterior paso a paso. Lo insertado se guarda por el autoguardado con `version_edicion`.
5. Bajo una respuesta de Groq de «Dame ideas» o «Revisa» aparece «Pide un ajuste». El ajuste continúa la
   conversación (el prompt original, la respuesta y el ajuste) y muestra la nueva respuesta con su
   transparencia.
6. El ajuste pasa por la privacidad (aviso y «Enviar igual» registrado), los términos excluidos,
   `corregir_citas`, el cupo diario y el registro en `sugerencia_ia` con `ajuste = n`.
7. Al llegar a `ia_max_ajustes` (4 por defecto, editable en Administración → IA), el servidor no envía más
   ajustes y la página lo dice. En copiar y pegar no hay cuadro de ajuste.
8. La migración 026 crea los 14 términos sin definición y con las secciones propuestas. El admin los edita. Un
   profesor no entra al admin del glosario.
9. La guía de una sección muestra «¿Qué significa…?» solo con los términos activos que tienen definición y están
   relacionados con ella. La definición se abre sin salir de la página.
10. «Mis EPPA» filtra por año, período, asignatura o módulo y estado, con los filtros en la URL. El filtro por
    profesor del admin queda sujeto a la pregunta abierta de R07.
11. Todos los tests existentes siguen en verde. No cambia ninguna plantilla de prompt activa.

## Tickets
Ver `docs/specs/2026-12-18-mejoras-panel-ia-tickets.md`.

## Estado
Aprobada por Macarena (2026-12-18). Cambio aprobado en R01: guardar el prompt (migración 025); el glosario
pasa a la 026.
