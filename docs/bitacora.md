# Bitácora de despliegues

## 2026-12-12 · Primer despliegue en el VPS

**Dirección:** https://eppa.mjvirtual.cl (nginx + certbot, VPS "mjvirtual").
**Versión en el servidor:** `main` en `3731e7e` (PR #3 fusionado).
**Migraciones aplicadas:** 001 a 007.

### Qué quedó funcionando
- **Entrada al sistema (T04, T06, T07b):** se entra con correo o nombre de usuario más contraseña. La cuenta se bloquea 15 minutos tras 5 intentos fallidos.
- **Roles (T05, S8):** solo `profesor` y `admin`; se quitaron jefe de especialidad y UTP. Todas las rutas tienen protección CSRF.
- **Administración de usuarios (T07):** crear, editar y desactivar usuarios, e importarlos desde un CSV que entrega claves temporales.
- **Catálogos (T08):** especialidades, asignaturas o módulos (EMTP/FG, nivel, horas, nota de alcance) y cursos por año. Un curso en uso no se puede borrar.
- **Datos iniciales (migración 007):** las especialidades "Formación General" y "Programación", y el módulo "Programación y bases de datos" (3° medio).
- **Infraestructura (T36):** Docker con Gunicorn, que no corre como root. La app escucha solo en 127.0.0.1:18030 y MariaDB no publica puertos. El respaldo se hace con `despliegue/respaldar.sh` y queda en `~/respaldos/`.

### Configuración de la IA (decisión S9, todavía sin código)
- **Ayuda por sección:** Groq (API compatible con OpenAI). La clave va solo en el `.env` del servidor.
- **Extracción de OA y revisión de alineación:** modo "copiar prompt" hacia claude.ai, para pegar de vuelta la respuesta.

### Lo que todavía no existe
Las tarjetas del panel "Mis EPPA", "Mis planes anuales" y "Programas de estudio" todavía no hacen nada.

### Pendientes
- Marcar esas tarjetas del panel como "Próximamente".
- **T14:** subida de programas de estudio en PDF (hay que agregar `pypdf`). Es el siguiente paso de la ruta crítica.
- **T07c:** cambiar la propia contraseña desde la app. Hoy no existe un comando `flask cambiar-clave`.
- **T20:** agregar el test que comprueba que un curso en uso no se borra.
- **Base de desarrollo local:** el contenedor de desarrollo expone el puerto 3307 a toda la red y tiene una clave débil. Hay que recrearlo con `docker compose up -d bd` y cambiarle la clave.

### Cómo actualizar el servidor
```bash
git pull
./despliegue/respaldar.sh
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec app flask db-migrate
```

## 2026-12-15 · Correcciones de la IA y formato EPA

**Versión en el servidor:** `main` en `bd3abe9` (PR #42 fusionado).
**Migraciones aplicadas:** hasta la 019. Verificado: contenedores `healthy`, `/salud` responde `{"app":"ok","bd":"ok"}`.
Detalle de cada ticket en `docs/specs/2026-12-14-correcciones-ia-tickets.md` y `docs/specs/2026-12-14-formato-epa.md`.

### Qué cambió desde el primer despliegue (lo relevante para operar)
- **Correcciones de la IA (T01 a T08, migraciones 014 a 016):**
  - Cada EPPA tiene su acuerdo de alcance, con términos excluidos, y la IA reintenta una vez si los menciona.
  - Las respuestas automáticas se validan con un esquema JSON.
  - Las secciones vacías no se puntúan.
  - Las citas inventadas de OA o AE se marcan como «(paráfrasis)».
  - El aviso de datos de estudiantes tiene menos falsos positivos, y cada «Enviar igual» queda registrado en `pii_confirmacion`.
  - Las respuestas se muestran como markdown seguro.
- **Modelos de Groq en el `.env` (T08 y C14):** `GROQ_MODEL` para las revisiones y `GROQ_MODEL_IDEAS` para «Dame ideas», con cuota aparte en Groq. Se ven en Administración → IA, solo lectura.
- **Meta de aprendizaje (C15 y C17, migraciones 017 y 018):** la sección H trae la fórmula del colegio y los grados de la tarea auténtica. La revisión cita la palabra antes de decir que falta una parte, y trata «usando» como un gerundio débil, no como uno faltante.
- **«Guardar y seguir» (C16):** avanza aunque antes se haya usado la IA.
- **Límites de Groq (C18):**
  - El aviso distingue el límite por minuto («espera N segundos») del tope diario, y el detalle queda en el log.
  - «Dame ideas» y «Revisa lo que escribí» piden razonamiento corto (`GROQ_RAZONAMIENTO`, por defecto `low`).
  - El botón de la revisión de alineación baja solo al panel del prompt, y en modo manual dice «Armar prompt…».
- **Formato EPA del sistema nuevo (E01 a E04, migración 019):**
  - La sección «V · Eventos», entre J y K, guarda Experiencia, Inicio, Desarrollo y Cierre. Es opcional y no impide cerrar la EPPA.
  - En Exportar, el bloque «Formato EPA (sistema nuevo)» trae los campos en el orden del sistema nuevo, con un botón «Copiar» por campo y sin «·», que el sistema nuevo convertía en «Â·».
  - El Word A–M no cambia.

### Configuración actual de la IA
- **Proveedores (Administración → IA):**
  - Ayuda por sección: Groq.
  - Revisión de alineación: manual o Groq, según lo que haya elegido el admin. Con Groq aún no se prueba con datos reales (C09).
  - Extracción: manual.
- **Límite diario por docente:** 200 consultas automáticas.
- **Modelos:** `openai/gpt-oss-120b` para las revisiones y `openai/gpt-oss-20b` para «Dame ideas».

### Pendientes
- **C09:** probar la revisión de alineación con Groq real (salida JSON estricta y tamaño frente al límite por minuto).
- **C11:** no marcar las menciones negadas de términos excluidos («no usaremos SQL»).
- **C12:** una vista para el admin de los «Enviar igual» (`pii_confirmacion`).
- **C13:** revisar los términos excluidos también en las respuestas pegadas desde Claude.
- **Eventos de aprendizaje:** confirmar si el sistema nuevo permite más de un evento por unidad. Si es así, pasar la sección V a una lista.
- **Acuerdo de la EPPA de PBD:** reemplazar los términos «bases» y «datos» por «base de datos», «bases de datos», «SQL» y «tabla de datos».
- **Contenido del colegio, fuera del repo:**
  - Ejemplos EMTP para la sección H.
  - Cargar en el VPS los ejemplos FG de la jornada.

### Cómo actualizar el servidor
Igual que antes (ver [despliegue.md](despliegue.md), sección 2). `db-migrate` no hace nada si no hay migraciones
nuevas, así que se puede correr siempre.

## 2026-12-15 (tarde) · Instrumentos de evaluación

**Versión en `main`:** `b4670bc` (PR #44 y #45 fusionados).
**Migraciones:** hasta la 020, que crea la tabla `eppa_instrumento`, agrega la acción `instrumento` a `sugerencia_ia` y carga 6 prompts. La primera entrega se desplegó y se verificó en el VPS («Aplicada: 020_instrumentos», `/salud` ok). La segunda entrega no trae migraciones.
Detalle en `docs/specs/2026-12-15-instrumentos-evaluacion.md`.

### Qué quedó funcionando
- **Crear (I01 a I04):** cada evaluación guardada de K tiene «Crear instrumento» o «Ver instrumento».
  - Hay cinco tipos: rúbrica, rúbrica de presentaciones, pauta de cotejo, escala de apreciación y prueba escrita.
  - El copiloto sugiere el tipo según lo elegido en K.
  - El prompt usa la EPPA (OA, meta, tarea auténtica, actividad, propósito, «qué evalúa» y acuerdo de alcance) y pide un JSON con la forma de cada tipo.
  - La respuesta se valida antes de guardar: en completación, cada espacio debe estar marcado con `____` y tener su respuesta.
  - Con Groq, se reintenta una vez si el JSON no cumple.
- **Editar y escala de notas (I05):**
  - Formulario por tipo: agregar y quitar filas no guarda hasta «Guardar instrumento».
  - Exigencia de 1 a 99 %, con 60 % por defecto.
  - La escala de notas va al pie: nota mínima 2,0, 4,0 al llegar a la exigencia y máxima 7,0, con la media décima hacia arriba. La calcula la app, no la IA.
- **Copiar e imprimir (I06):**
  - Texto plano del instrumento con su escala, sin «·».
  - Vista para imprimir o guardar como PDF: la hoja del estudiante y, en otra página, la pauta y la escala para el docente.
- **Admin (I07):** «Instrumentos de evaluación» en Administración → IA, manual por defecto, y sus 6 prompts en Administración → Prompts.

### Configuración
- **Proveedor de instrumentos:** manual (Claude) hasta que el admin lo cambie. Con Groq, un instrumento largo puede chocar con el límite por minuto; en ese caso, el aviso dice cuánto esperar.

### Pendientes
- **Word:** descargar el instrumento en Word, después de que los docentes prueben el formato.
- **Encabezado de la vista para imprimir:** ajustarlo al formato del colegio (logo, docente), si lo piden.
- **Verificar en el VPS** que, al pegar la respuesta de Claude, la página se recargue sola y muestre el instrumento. Ese paso usa JavaScript y no lo cubren los tests.

## 2026-12-17 · Horas por fase, elegir la IA e ideas por campo

**Versión en el servidor:** `main` en `c42aa40` (PR #47 a #53 fusionados).
**Migraciones aplicadas:** hasta la 022. Verificado en el VPS el 2026-12-17: `git log` en `c42aa40`, el
contenedor `app` trae `022_horas_decimales.sql` y `schema_version` llega a `022_horas_decimales`.
Detalle en `docs/specs/2026-12-16-*.md` y `docs/specs/2026-12-17-*.md`.

### Qué quedó funcionando
- **Horas por fase (H01 a H03, migración 021):**
  - Cada asignatura o módulo tiene HF1 a HF4, que ingresa el admin en Administración → Catálogos → Asignaturas.
  - «Mis EPPA» muestra el avance por fase de cada plan anual: pendiente, cubierta o excedida, con un margen de ±2 h.
- **OA genéricos A–L (G01 a G04):**
  - Catálogo fijo de los 12 OA genéricos EMTP.
  - En el detalle del programa hay casillas por tramo EMTP aprobado.
  - Aprobar un tramo EMTP los completa. Desmarcar un OA no lo borra si un plan o una EPPA lo usa.
- **Aviso de horas de la fase (A01 a A03):** bajo la duración, en la sección B/C, se ven las horas que le
  quedan a la fase y lo que pasaría con la duración escrita. Se recalcula mientras se escribe.
- **Horas con decimales (D01 a D04, migración 022):**
  - La duración de la EPPA y las horas de cada actividad aceptan hasta 2 decimales, con coma o punto.
  - Se muestran siempre con coma.
- **Elegir la IA en cada consulta (M01 a M05):**
  - En «Dame ideas», «Revisa lo que escribí», la revisión de alineación y los instrumentos, el selector
    «Responde:» ofrece Groq (automática) o Claude, ChatGPT y Gemini (copiar y pegar).
  - En Administración → IA se eligen las IA que se ofrecen y la IA por defecto de cada acción.
  - Si Groq falla, el panel ofrece las de copiar y pegar.
- **Instrumentos en JSON (J01):** el prompt para copiar termina con un bloque que exige solo el JSON. El panel
  ayuda a pedirlo de nuevo si la IA respondió en otro formato.
- **«Dame ideas» por campo (N01 y N02):**
  - Las ideas son para el campo o la fila donde estaba el cursor. Sin cursor, son para el primer campo vacío.
  - Deben ser coherentes con la meta, la tarea auténtica, las metas parciales y las actividades.
  - Se lee «Ideas para: …» junto a los botones.

### Configuración
- **HF1 a HF4 cargadas** para las 5 asignaturas: Programación y bases de datos, Diseño de aplicaciones web,
  Sistemas operativos, Diseño de bases de datos relacionales y Corte y soldadura en construcciones metálicas.
- **Por confirmar con la planilla del colegio:** la fase 4 de Programación y bases de datos (69,43 h) y la de
  Diseño de bases de datos relacionales (27,43 h). Las dos se salen del patrón de las otras asignaturas.

### Pendientes
- **Probar en el navegador:**
  - duración con decimales, por ejemplo `2,5`;
  - el aviso de horas en B/C;
  - el selector «Responde:» con cada IA;
  - «Dame ideas» con el cursor en un campo y en una fila de I, J o K.
- **Respaldo en el VPS:** `respaldo_antes_019.sql` quedó dentro de la carpeta del repositorio. Hay que moverlo
  a `~/respaldos/` para que no se suba por error, porque el repo es público.
- Siguen abiertos los pendientes anteriores: C09, C11, C12, C13, T16 (manual), Word en MS Word y el piloto T37.

## 2026-12-17 (noche) · Profesores por especialidad, profesor tutor y dos correcciones

**Versión en el servidor:** `main` en `318120f` (PR #55 a #58 fusionados).
**Migraciones aplicadas:** hasta la 024. Verificado en el VPS: «Aplicada: 023_profesor_especialidad» y
«Aplicada: 024_profesor_tutor». `especialidad.clase` quedó en `formacion_general` para Formación General y en
`pie` para PIE. `curso.tutor_id` y `asignatura_modulo.orientacion` existen.
Detalle en `docs/specs/2026-12-17-profesor-especialidad.md` y `docs/specs/2026-12-17-profesor-tutor.md`.

### Qué quedó funcionando
- **Profesores por especialidad (P01 a P07, migración 023):**
  - En Usuarios → Editar, el admin marca una o varias especialidades por profesor. También se pueden cargar
    con la columna opcional `especialidades` del CSV, separadas con `|`; las tildes y mayúsculas no importan.
  - En «Nuevo plan anual», cada profesor ve solo las asignaturas y los cursos de sus especialidades. Quien tiene
    Formación General ve todos los cursos, pero solo las asignaturas FG.
  - Un profesor sin especialidad ve el aviso «Aún no tienes una especialidad asignada» y no puede crear planes.
  - Al buscar codocentes, salen los profesores de la especialidad de la EPPA y los de la nueva especialidad «PIE».
  - Los planes y EPPA ya creados no cambian.
- **«Ver como» del admin (P05):**
  - El admin ve todo. En la barra superior tiene el selector «Ver como: Admin (todo) / Profesor de …» para ver
    «Nuevo plan anual» y la búsqueda de codocentes como un profesor de esa especialidad.
  - Se guarda en la sesión y se borra al salir. No cambia permisos ni especialidades.
- **Profesor tutor y Orientación (U01 a U04, migración 024):**
  - En Catálogos → Asignaturas, la casilla «Orientación (la planifican los tutores)».
  - En Usuarios → Editar, «Tutor de» con los cursos del año actual y de los siguientes. Cada curso tiene un solo
    tutor y el formulario avisa si ya tiene otro. El tutor se ve en Catálogos → Cursos y en Usuarios.
  - En «Nuevo plan anual», el tutor ve además la Orientación del nivel de su curso, en el año del plan, y solo
    puede marcar su curso. Los profesores FG que no son tutores no ven Orientación.
- **Correcciones:**
  - **Admin tutor (PR #57):** con «Ver como», el admin ve también la Orientación de los cursos que él mismo
    tutora. Caso real: Macarena es admin, profesora de Programación y tutora de 4° F 2027.
  - **Falso «La EPPA está cerrada» (PR #58):** al guardar el acuerdo de alcance sin cambios, MariaDB cuenta
    0 filas y la app lo leía como «cerrada». Ahora revisa el estado real de la EPPA.

### Configuración
- **Especialidades:** Formación General, Programación, Construcciones Metalicas y PIE. Todos los cursos tienen
  su especialidad (consulta de cursos sin especialidad: vacía).
- **Tutorías 2027:** 4° F (Macarena) y 3° C (Cesar Moriz).
- **Orientación:** el programa se cargó como EMTP, así que su tramo trae los OA genéricos A–L. Se dejan a
  propósito: en 4° medio Orientación trata la práctica, el trabajo y la PAES (decisión de Macarena).

### Pendientes
- **Asignar especialidades** a todos los profesores, y «PIE» a los docentes PIE. Sin especialidad no pueden
  crear planes nuevos.
- **Orientación por nivel:** marcar la casilla «Orientación» en cada asignatura de Orientación y revisar su
  nivel (el tutor de 4° F ve solo la de 4° medio o la de «3° y 4° medio»).
- **Probar con la cuenta de un tutor** que no sea admin: «Ver como» no simula tutorías ajenas.
- **Nombre:** «Construcciones Metalicas» está sin tilde; se puede corregir en Catálogos → Especialidades.
- Siguen abiertos los pendientes anteriores: pruebas en el navegador del 2026-12-17, mover
  `respaldo_antes_019.sql` fuera del repo, C09, C11, C12, C13, T16 (manual), Word en MS Word y el piloto T37.

## 2026-12-18 · Mejoras al panel de IA: R01, transparencia

**Versión en el servidor:** `main` en `021ebce` (PR #60 fusionado).
**Migraciones aplicadas:** hasta la 025. Verificado en el VPS: «Aplicada: 025_sugerencia_prompt» y gunicorn
arrancó sin errores.
Detalle en `docs/specs/2026-12-18-mejoras-panel-ia.md`.

### Qué cambia
- **«Lo que recibió la IA» y «Prompt enviado»:** bajo cada respuesta de Groq aparecen dos bloques, cerrados por
  defecto, con los insumos (la parte DATOS) y el prompt completo tal cual se envió.
  - Aplica a «Dame ideas», «Revisa lo que escribí», la revisión de alineación y el instrumento recién creado.
  - No muestra el modelo ni las claves.
  - En copiar y pegar no cambia nada: el prompt ya está a la vista.
- **Registro:** cada sugerencia guarda el prompt enviado o copiado en `sugerencia_ia.prompt`. Las filas anteriores
  quedan en NULL.
- **Recarga con `?sugerencia=<id>`:** la alineación y el instrumento recargan así y muestran lo enviado solo al
  mismo docente, en la misma EPPA.

### Cómo probarlo
- Con Groq, pide «Dame ideas» en H y abre «Lo que recibió la IA»: debe estar la meta y el período.
- Revisa la alineación con Groq: bajo «Última revisión» aparecen los dos bloques.
- Crea un instrumento con Groq: bajo el instrumento aparecen los bloques y el aviso de que el formato JSON se envió
  aparte.

## 2026-12-18 · Mejoras al panel de IA: R02, llevar la idea al campo

**Versión en el servidor:** `main` en `5023bc1` (PR #61 fusionado). Desplegado sin migraciones; la app
arrancó sin errores.

### Qué cambia
- **«Llevar una idea a «campo»»:** bajo las ideas de Groq aparece este bloque cuando el campo es de texto o de
  área. Es el campo donde estaba el cursor o, sin cursor, el primer campo vacío.
  - Cada idea de la lista tiene «Reemplazar» y «Agregar al final». Si la respuesta no viene en lista, hay un solo
    par para el texto completo. Se inserta en texto plano, sin el guion ni las marcas de negrita.
  - «Agregar al final» no duplica: si el campo ya termina con esa idea, avisa y no la repite.
  - «Deshacer» vuelve atrás paso a paso mientras sigas en la sección.
  - Si la idea no cabe en un campo con máximo, como el título, avisa y no la inserta.
- **Lo insertado se guarda con el autoguardado de siempre**, con `version_edicion`. No hay otro camino a la BD.
- **Sin JavaScript, en copiar y pegar, con chips, en filas de I/J/K o en la sección completa,** el panel queda como
  antes. Chips y filas quedan pendientes.

### Cómo probarlo
- En G, pon el cursor en «Cómo se viven en la unidad» y pide «Dame ideas» con Groq.
- Pulsa «Agregar al final» en una idea dos veces: la segunda debe avisar «Esa idea ya está al final…».
- Pulsa «Deshacer» y espera unos segundos: el campo vuelve a como estaba y el autoguardado lo guarda.

## 2026-12-18 · Mejoras al panel de IA: R03 y R04, «Pide un ajuste»

**Versión en el servidor:** `main` en `06bb9e2` (PR #62 fusionado). Desplegado sin migraciones; la app
arrancó sin errores. `ia_max_ajustes` vive en la tabla `config` y vale 4 mientras el admin no lo cambie.

### Qué cambia
- **«Pide un ajuste»:** bajo una respuesta de Groq de «Dame ideas» o «Revisa lo que escribí» aparece un cuadro, por
  ejemplo «más corto» o «que mencione el kiosco». Continúa la misma conversación: la IA recibe el prompt original,
  sus respuestas y los ajustes.
  - La respuesta ajustada trae su transparencia (con la conversación en «Prompt enviado») y, en «Dame ideas», los
    botones para llevar la idea al campo.
  - El ajuste no guarda la sección.
- **Mismos controles que el pedido original:**
  - aviso de datos de estudiantes, con «Enviar igual» y su registro;
  - términos excluidos del acuerdo, con un reintento;
  - citas de OA/AE;
  - cupo diario (cada ajuste cuenta como una consulta);
  - registro en `sugerencia_ia`, con `prompt_versiones.ajuste = n`.
- **Límites de Groq:** con el límite por minuto o el tope diario, se avisa y sigue la respuesta anterior.
- **Copiar y pegar:** no hay cuadro. El panel dice «Para ajustar la respuesta, pídelo en la conversación de…».
- **Historial:** viaja en el formulario, no en la BD ni en la sesión. El servidor revisa su forma y el máximo.
- **Administración → IA:** «Máximo de ajustes por respuesta», de 0 a 10 (0 lo desactiva).

### Cómo probarlo
- Pide «Dame ideas» con Groq y escribe «más corto» en «Pide un ajuste»: la respuesta nueva debe ser más corta y
  decir «Quedan 3».
- En Administración → IA, pon el máximo en 1: después de un ajuste aparece «Llegaste al máximo de ajustes».

## 2026-12-18 · Mejoras al panel de IA: R05 y R06, glosario del modelo

**Versión en el servidor:** `main` en `2a34de1` (PR #63 fusionado).
**Migraciones aplicadas:** hasta la 026. Verificado en el VPS: «Aplicada: 026_glosario» y gunicorn arrancó sin
errores.

### Qué cambia
- **Migración 026:** crea los 14 términos de la portada oficial **sin definición**, con una propuesta de secciones:
  | Término | Secciones |
  |---|---|
  | Objetivo de aprendizaje | F |
  | Alineamiento curricular | F, H y K |
  | Meta de aprendizaje | H e I |
  | Tarea auténtica, Problema auténtico | H |
  | Aprendizaje situado | H y J |
  | Aprendizaje profundo | H e I |
  | Socioconstructivismo, Métodos activos | D y J |
  | Aprendizaje significativo | J |
  | Evaluación formativa, Evaluación para el aprendizaje | K |
  | Competencia | G |
  | Recursos de aprendizaje | E/L/M |
- **Administración → Glosario:** editar el término, la definición, las secciones y el orden; agregar términos y
  activarlos o desactivarlos. Los términos sin definición se marcan «Sin definición: no se muestra».
- **«¿Qué significa…?» en la guía de cada sección:** cada término relacionado abre su definición en el mismo lugar,
  sin salir de la página. Solo aparecen los términos activos y con definición.

### Pendiente de Macarena
- Cargar las 14 definiciones con los textos del modelo marista y revisar las secciones propuestas.

### Cómo probarlo
- En Administración → Glosario, escribe la definición de «Meta de aprendizaje» y guarda.
- Abre la sección H de una EPPA: en la guía aparece «¿Qué significa…?» con ese término. En K no aparece.

## 2026-12-18 · Mejoras al panel de IA: R07, filtros en «Mis EPPA»

**Versión en el servidor:** `main` en `36ff734` (PR #64 fusionado). Desplegado sin migraciones; la app
se reinició sin errores.
**Migraciones:** ninguna.

### Qué cambia
- **Filtros en «Mis EPPA»:** año, período, asignatura o módulo y estado (borrador o cerrada).
  - Van en la URL, así que el enlace se puede compartir, por ejemplo `/eppa?periodo=2&estado=borrador`.
  - Las opciones salen de tus propias EPPA. Un valor que no está entre ellas se ignora.
  - El formulario aparece cuando tienes más de una EPPA.
  - Muestra «Mostrando N de M EPPA», con el enlace «Quitar filtros».
- **El avance por fase no se filtra.**
- **Sin filtro por profesor** (decisión de Macarena): obligaba a que el admin viera las EPPA de otros, y eso es un
  cambio de permisos. Queda pendiente.

### Cómo probarlo
- En «Mis EPPA», elige un período y pulsa «Filtrar»: la lista muestra solo ese período y la URL lo incluye.

### Cierre de las mejoras al panel de IA
- R01 a R07 están hechos. Spec: `docs/specs/2026-12-18-mejoras-panel-ia.md`.
- **Pendientes:**
  - llevar ideas a chips y a filas de I/J/K (R02);
  - llevar al campo las respuestas pegadas desde Claude, ChatGPT o Gemini;
  - el filtro por profesor del admin;
  - las definiciones del glosario, que carga Macarena.

## 2026-12-18 · Mejoras desde la EPA oficial: W01, propuesta para toda la sección

**Versión en el servidor:** `main` en `961ba7e` (PR #66 fusionado). Desplegado el 2026-12-18 a las 15:12, con respaldo previo
(`copiloto-2026-12-18_1512.sql.gz`); la imagen se reconstruyó con el código nuevo y la app arrancó.
**Migraciones:** ninguna. `VERSION_ARMADO` pasa a 4.
Spec: `docs/specs/2026-12-18-mejoras-desde-epa-oficial.md`.

### Qué cambia
- **Botón «Propuesta para toda la sección»** en V, I, J y K, junto a «Dame ideas». La IA responde un JSON con una
  propiedad por campo de destino. Nunca responde en HTML ni marca dónde va cada texto: los destinos los fija el
  servidor (`app/eppa/repartir.py`).
  - **V:** un texto para Experiencia, Inicio, Desarrollo y Cierre, cada uno con «Reemplazar», «Agregar al final» y
    «Deshacer».
  - **I, J y K:** filas propuestas. «Agregar como … nueva» suma una fila al final, y «Reemplazar fila» cambia la
    fila elegida. Ninguna fila se borra.
    - En J y K, la meta parcial y la actividad se enlazan por su número. Si el número no existe, la fila queda sin
      enlace y se avisa.
  - **«Llevar todo»:** lleva todas las partes con un solo «Deshacer».
- **Sin títulos dentro de los campos:** el servidor quita «Inicio:», «**Desarrollo**», «Meta de aprendizaje …» y
  sus variantes sin tildes. Es el error de la EPA oficial.
- **Groq:** el esquema va como JSON Schema estricto.
- **Copiar y pegar:** la forma del JSON va en el prompt. Lo pegado se valida y, si falla, se vuelve a ofrecer el
  cuadro con los errores.
- **Mismos controles que siempre:** privacidad con «Enviar igual», términos excluidos, citas, cupo y registro en
  `sugerencia_ia`, con `prompt_versiones.repartir = 1`. No ofrece «Pide un ajuste».
- **Lo llevado se guarda con el autoguardado** y `version_edicion`. No hay otro camino a la BD.

### Cómo probarlo
- En V, pulsa «Propuesta para toda la sección» con Groq. Pulsa «Agregar al final» en Inicio dos veces: la segunda
  vez avisa que la idea ya está. Luego pulsa «Llevar todo» y después «Deshacer».
- En J, con metas parciales en I, pide la propuesta y pulsa «Agregar como actividad nueva». La fila aparece al
  final con su meta y sus horas. Espera el autoguardado y recarga: la fila sigue ahí.

## 2026-12-18 · Mejoras desde la EPA oficial: W02, eventos de toda la unidad

**Versión en el servidor:** `main` en `c4a261e` (PR #67 fusionado). Desplegado el 2026-12-18 a las 15:34, con respaldo previo
(`copiloto-2026-12-18_1534.sql.gz`); gunicorn arrancó bien.
**Migraciones:** 027 (`seccion_V` v2), aplicada con `flask db-migrate`. `VERSION_ARMADO` pasa a 5.

### Qué cambia
- **Prompt de V, versión 2** (migración 027):
  - pide armar los eventos desde las actividades de J, citadas como «Actividad N», las metas parciales de I y la
    duración de C;
  - pide un cierre de unidad, no de una sola clase.
  - La v1 queda guardada: se puede volver a ella en Administración → Prompts.
- **DATOS de V:** suman la línea «Horas de las actividades (J): 9 h en 3 actividades».
- **Aviso en V:** por ejemplo, «Esta EPPA dura 24 h (sección C) y tiene 6 actividades en J, que suman 22 h: los
  eventos deben cubrir toda la unidad, no una sola clase». Usa las horas que ya existen, sin umbrales nuevos.
- **Revisión (avisos que no bloquean el cierre):**
  - «Los eventos (V) no mencionan la actividad 3 de J…». Una actividad cuenta como mencionada si V la cita como
    «Actividad N» o si repite 2 palabras importantes de su descripción.
  - «Los eventos (V) parecen de una sola clase («esta clase»)…», cuando J tiene varias actividades y V no menciona
    sesiones, clases, semanas ni etapas.

### Cómo probarlo
- En una EPPA con varias actividades en J, abre V: bajo los campos aparece el aviso de horas.
- Escribe en Inicio «En esta clase…» y ve a Revisión: aparecen los dos avisos, y la EPPA se puede cerrar igual.
- Pide «Dame ideas» en V: el «Prompt enviado» trae la versión 2 de la sección V.

## 2026-12-18 · Mejoras desde la EPA oficial: W03 y W04, tabla de especificaciones y Word del instrumento

**Versión en el servidor:** `main` en `aac5860` (PR #68 fusionado). Desplegado el 2026-12-18 a las 16:21, con respaldo previo
(`copiloto-2026-12-18_1621.sql.gz`); gunicorn arrancó bien.
**Migraciones:** 028 (`instrumento_base` v2, pide el OA de cada fila), aplicada con `flask db-migrate`. `VERSION_ARMADO` pasa a 6.

### Qué cambia
- **OA por criterio, indicador o ítem (W03):**
  - con Groq, el esquema exige `oa` con un `enum` de los OA de la sección F; en copiar y pegar, una respuesta con
    un OA que no está en F se rechaza con el error a la vista;
  - si la EPPA no tiene OA en F, el instrumento se pide como antes, sin `oa`;
  - en «Editar el instrumento», cada fila tiene un selector de OA («Sin OA asignado» por defecto). Los
    instrumentos antiguos siguen valiendo.
- **Tabla de especificaciones (W03), sin IA:** una fila por OA de F con sus indicadores, ítems, puntaje y %. Los
  porcentajes suman exactamente 100,0 %. Avisa cuando un OA no tiene ítems, cuando un OA concentra más del
  umbral (con más de un OA en F), cuando hay ítems sin OA y cuando un código no está en F. Se ve en el
  instrumento, en la impresión (parte del docente) y en el Word.
- **Umbral:** Administración → IA, «Instrumentos: umbral de concentración por OA (%)», 50 por defecto (10 a 100).
- **Descargar Word (W04):** botón en «Copiar, imprimir o descargar», para el responsable y los codocentes. Lleva
  la ficha (asignatura, cursos, OA, meta, tipo, puntaje y exigencia), los datos del estudiante y el instrumento.
  Tras un salto de página, para el docente: pauta de corrección (prueba), tabla de especificaciones y escala de
  notas. Nombre: `Instrumento - <título>.docx`, con tildes y ñ.

### Cómo probarlo
- En una EPPA con dos o más OA en F, genera una rúbrica con Groq: cada criterio trae su OA, y bajo el instrumento
  aparece la tabla de especificaciones con el total en 100,0 %.
- Edita el instrumento y deja un criterio en «Sin OA asignado»: la tabla muestra esa fila y el aviso.
- En Administración → IA, baja el umbral a 30: aparece el aviso de concentración.
- Pulsa «Descargar Word» y ábrelo en Word: la segunda página es la del docente.

## 2026-12-18 · Mejoras desde la EPA oficial: W05, versiones y «Pedir una modificación» del instrumento

**Versión en el servidor:** `main` en `48c3c9d` (PR #69 fusionado). Desplegado el 2026-12-18 a las 16:38, con respaldo previo
(`copiloto-2026-12-18_1638.sql.gz`); gunicorn arrancó bien.
**Migraciones:** 029 (`eppa_instrumento_version` y `eppa_instrumento.version_actual`), aplicada con
`flask db-migrate`. Copia cada instrumento existente como su v1; no borra nada.

### Qué cambia
- **Una versión por guardado:** crear con el copiloto, pegar una respuesta, pedir una modificación, editar a mano
  o restaurar. Guardar sin cambios no crea versión.
- **Versiones:** lista en la página del instrumento (número, origen, fecha y quién). Cada una se puede ver; el
  responsable puede «Volver a esta versión», que la copia como versión nueva. Los codocentes solo las ven.
- **Pedir una modificación** (solo el responsable, EPPA en borrador): envía el prompt original, el JSON vigente
  y la petición (hasta 500 caracteres).
  - Pasa por la privacidad (con «Enviar igual»), los términos excluidos, las citas, el cupo diario y el registro
    en `sugerencia_ia` con `ajuste = n`.
  - Máximo: `ia_max_ajustes` modificaciones seguidas desde la última vez que se creó el instrumento.
  - Con Groq, se guarda en el momento. En copiar y pegar, se copia el prompt con «INSTRUMENTO ACTUAL» y
    «MODIFICACIÓN PEDIDA», y lo pegado se valida con el mismo esquema.

### Cómo probarlo
- Abre un instrumento existente: en «Versiones» aparece v1 (vigente).
- Pide «agrega 2 ítems de completación»: aparece v2 (Modificación pedida) y quedan menos modificaciones.
- Abre v1 y pulsa «Volver a esta versión»: aparece v3 (Restaurada) igual a v1.

## 2026-12-18 · Mejoras desde la EPA oficial: W06, plan anual en Word con la plantilla del colegio

**Versión en el servidor:** `main` en `aad0fb3` (PR #70 fusionado). Desplegado el 2026-12-18 a las 17:06, con respaldo previo
(`copiloto-2026-12-18_1706.sql.gz`). A las 17:10 se corrió `flask cargar-semillas /tmp/semillas` (copiada desde
`~/semillas-colegio`): instaló «FORMATO PLAN ANUAL-2026.docx» y recargó el autochequeo, los dos ejemplos y la
plantilla EPPA con los mismos archivos.
**Migraciones:** ninguna. La plantilla vive en `UPLOAD_DIR/plantillas` y su ruta en `config`.

### Qué cambia
- **Administración → Plantilla plan anual (W06a):** el admin sube el Word del colegio. Se valida por sus marcas
  de texto (título «PLAN ANUAL», «Datos», el cuadro con «NOMBRE PROFESOR:» y «ASIGNATURA:», «DISTRIBUCIÓN de
  los OA» y la tabla con «NIVEL | PERÍODO 1…» y «COMPETENCIAS»). Si falta algo, se rechaza y dice qué.
- **`flask cargar-semillas`** instala `FORMATO PLAN ANUAL-<año>.docx` y no los llenos («… 3ro.docx»).
- **«Mis planes» → «Descargar Word (3° medio 2026)» (W06b):** un documento por año y nivel con todos los planes
  del profesor, cada uno en su página. Con AE: por OA, una fila con el OA en los períodos que lo trabajan y otra
  de competencias; sin AE, una fila con los OA de cada período. Los períodos consecutivos iguales se unen.
  La vista de cada plan enlaza a su Word.
- La plantilla de la EPPA y la del plan anual comparten el código que las guarda (`services/plantillas.py`).

### Después de desplegar
- Subir la plantilla en Administración → Plantilla plan anual, o correr
  `docker compose -f docker-compose.prod.yml exec app flask cargar-semillas <carpeta>` con la carpeta de semillas.

### Cómo probarlo
- En «Mis planes», pulsa «Descargar Word (3° medio 2026)» y ábrelo: un bloque A/B, C/D… por asignatura.

## 2026-12-18 · Mejoras desde la EPA oficial: W09, llevar las ideas con todas las IA

**Versión en el servidor:** `main` en `e3a9075` (PR #71 fusionado). Desplegado el 2026-12-18 a las 17:56, con respaldo previo
(`copiloto-2026-12-18_1756.sql.gz`); los contenedores arrancaron bien.
**Migraciones:** ninguna. `VERSION_ARMADO` sube a 7 y `repartir` a 2 (quedan en `sugerencia_ia.prompt_versiones`).

### Qué cambia
- **«Dame ideas» para un campo con Claude, ChatGPT o Gemini (W09a):** al pegar la respuesta aparecen los mismos
  botones que con Groq («Reemplazar», «Agregar al final»). Antes solo salían con Groq.
- **Filas existentes de I, J y K (W09a):** «Dame ideas» sobre una meta parcial, actividad o evaluación ya
  escrita lleva los botones a esa fila, con todas las IA. Una fila nueva (sin guardar) sigue sin botones.
- **«Propuesta para toda la sección» en BC, H, D, G y ELM (W09b):** la IA responde un texto por campo (título;
  meta y tarea auténtica; cómo se aplica la estrategia; énfasis, sello y aprendizaje de todos; descripción,
  materiales y anexos), cada uno con sus botones y «Llevar todo». La duración (C) no se propone.
- **Casillas (D y G):** la IA solo elige del catálogo (si el catálogo está vacío, no las pide). «Marcar estas»
  marca las propuestas sin desmarcar las que ya estaban, y «Deshacer» quita solo las que marcó.

### Cómo probarlo
- Con la IA de ayuda en Claude: en H, «Dame ideas» con el cursor en la meta; pega la respuesta: aparecen
  «Reemplazar» y «Agregar al final».
- En G, «Propuesta para toda la sección» (con Groq o pegando): pulsa «Marcar estas» en los rasgos y luego
  «Deshacer»; las casillas que ya tenías siguen marcadas.

## 2026-12-18 · Mejoras desde la EPA oficial: W07 y W08, plan anual por especialidad y aviso sin programa

**Versión en el servidor:** `main` en `7344c05` (PR #72 fusionado). Desplegado el 2026-12-18 a las 18:22, con respaldo previo
(`copiloto-2026-12-18_1822.sql.gz`); los contenedores arrancaron bien.
**Migraciones:** ninguna.

### Qué cambia
- **Administración → Plan anual por especialidad (W07, solo el admin; 403 para los demás):**
  - Selector de especialidad y año. Por defecto, la especialidad de «Ver como», si hay una.
  - Grilla de solo lectura: una fila por módulo o asignatura activa con programa vigente (Orientación queda
    fuera) y una columna por período. Cada celda dice qué OA y competencias marca cada plan («OA 1 – 1.1»),
    con su profesor y sus cursos. Solo lee los planes anuales: no muestra EPPA.
  - «Sin cubrir en <año>»: los OA y competencias del programa vigente que ningún plan del año marca, en texto
    (no solo con color), con un enlace desde cada fila.
- **«Nuevo plan anual» (W08):** bajo la lista de asignaturas, un aviso con las asignaturas activas de las
  especialidades del profesor que aún no tienen un programa aprobado. Siguen sin poder elegirse. Al admin, el
  aviso le enlaza a Programas de estudio.

### Cómo probarlo
- Administración → Plan anual por especialidad: elige la especialidad y 2026; revisa las celdas y la lista
  «Sin cubrir en 2026».
- Con una cuenta de profesor, «Nuevo plan anual»: si alguna asignatura de su especialidad no tiene programa,
  aparece el aviso.

## 2026-12-18 · Arreglo W09c: ideas para el título

**Versión en el servidor:** `main` en `d8a6534`. Desplegado el 2026-12-18 a las 19:03, con respaldo previo
(`copiloto-2026-12-18_1903.sql.gz`); los contenedores arrancaron bien.
**Migraciones:** ninguna. `VERSION_ARMADO` sube a 8.

### Qué cambia
- Problema: en BC, «Dame ideas» para el título traía cada idea con su explicación («“Título” – conecta con el
  OA 3…»). Superaba los 200 caracteres del campo y «Reemplazar» no hacía nada (solo avisaba que no cabía).
- Ahora, en los campos cortos (el título), el prompt pide solo el texto del campo, sin comillas ni explicación y
  dentro del máximo.
- Si la idea igual llega con comillas y explicación, los botones llevan solo lo que está entre comillas. La
  explicación se sigue viendo y debajo aparece «Se lleva: «…»».

### Cómo probarlo
- En B/C, deja el cursor en el título y pulsa «Dame ideas»: «Reemplazar» deja solo el título en el campo.

## 2026-12-18 · Arreglo W09d: las ideas solo piden lo que va antes

**Versión en el servidor:** `main` en `426ae63` (PR #75 fusionado). Desplegado el 2026-12-18 a las 20:22, con respaldo previo
(`copiloto-2026-12-18_2022.sql.gz`); los contenedores arrancaron bien.
**Migraciones:** ninguna. `VERSION_ARMADO` sube a 9.

### Qué cambia
- Problema: en el título (B/C), «Dame ideas» respondía «Necesito que completes la meta de aprendizaje…», pero la
  meta (H) va después. El prompt decía a todas las secciones «si falta algo previo (por ejemplo, la meta), dilo».
- Ahora el bloque de coherencia depende de la sección: solo pide completar las secciones anteriores en el orden
  de la EPPA y avisa que las posteriores pueden estar vacías. En las secciones tardías sigue pidiendo nombrar
  la meta, la tarea auténtica, la meta parcial o la actividad con que se relaciona cada idea.
- Vale para «Dame ideas» y para «Propuesta para toda la sección».

### Cómo probarlo
- En B/C, con la meta vacía, pide ideas para el título: llegan títulos, sin pedir la meta.

## 2026-12-18 · Arreglo W09e: llevar las ideas para la sección completa

**Versión en el servidor:** `main` en `8526022`. Desplegado el 2026-12-18 a las 21:27, con respaldo previo
(`copiloto-2026-12-18_2127.sql.gz`); los contenedores arrancaron bien.
**Migraciones:** ninguna. El prompt no cambia.

### Qué cambia
- Problema: en D, con todo lleno y sin el cursor en un campo, «Dame ideas» (con Claude) daba ideas para la
  sección completa y no ofrecía llevarlas a ningún campo.
- Ahora esas ideas se pueden llevar a los campos de texto de la sección: si hay uno solo (D: «Cómo la
  aplicarás»), van ahí; si hay varios (G, H, E/L/M), el selector «Llevar a» elige el campo. «Deshacer» devuelve
  el campo donde se llevó cada idea. Con todas las IA.
- Casillas, horas y las filas de I, J y K siguen como antes.

### Cómo probarlo
- En D, con todo lleno, pulsa «Dame ideas» sin poner el cursor en un campo; pega la respuesta: aparecen
  «Reemplazar» y «Agregar al final» para «Cómo la aplicarás».
- En G, igual: aparece «Llevar a» para elegir el campo.

## 2026-12-18 · IA01: por qué falla la IA, cupo devuelto y alineación con su propio tiempo

**Versión en el servidor:** `main` en `f22b923` (PR #77 fusionado). Desplegado el 2026-12-18 a las 21:22, con respaldo previo
(`copiloto-2026-12-18_2122.sql.gz`); migración 030 aplicada con `flask db-migrate`.
**Migraciones:** 030 (`sugerencia_ia.motivo`, VARCHAR(40) NULL). Las filas anteriores quedan sin motivo.

### Por qué
En `sugerencia_ia`, 30 de unos 55 errores de los últimos días eran de la revisión de alineación con Groq, sin
texto de respuesta, y no se sabía la causa: el motivo no se guardaba y los timeouts y errores de conexión no
iban al log. Además, `IA_TIMEOUT` no se leía del entorno: Groq siempre cortaba a los 30 s, y la alineación (el
prompt más largo, con el razonamiento completo del modelo 120b) es la que más tarda.

### Qué cambia
- **`sugerencia_ia.motivo`:** `limite_groq` (429), `demora`, `conexion`, `sin_clave`, `http_<código>`,
  `formato`, `cortada` y `pegada_invalida`. Lo lleva cada `ErrorIA`.
- **Log:** las demoras y los errores de conexión también quedan con `logger.warning`, con la acción, el modelo
  y el timeout (antes, solo los errores HTTP).
- **Administración → Uso de la IA:** el número de «Con error» se abre y muestra el desglose por motivo y acción.
- **Cupo diario:** si la falla fue de Groq (límite, demora, conexión, 5xx o sin clave), la consulta se devuelve.
  Si la respuesta llegó mal (formato, cortada), cuenta.
- **Alineación:**
  - Su propio timeout, `IA_TIMEOUT_ALINEACION` (por defecto 90 s). `IA_TIMEOUT` (30 s) ahora se lee del `.env`.
    Los dos tienen un tope de 110 s, porque gunicorn y nginx cortan a los 120.
  - El reintento por formato usa solo el tiempo que quede de esos 110 s; si queda muy poco, no se reintenta.
  - Su propio razonamiento en Administración → IA («El del modelo», bajo, medio o alto). Por defecto, el del
    modelo, como antes.

### Después de desplegar
- `docker compose -f docker-compose.prod.yml exec app flask db-migrate` (030).
- Opcional: `IA_TIMEOUT_ALINEACION` en el `.env` (si no está, 90 s).
- Revisar en unos días Administración → Uso de la IA: si la alineación sigue fallando por demora, bajar su
  razonamiento a «Medio» o «Bajo» en Administración → IA.

### Pendiente para una próxima vez
- **Uso de la IA, desglose de «Con error»:** al abrirlo, la lista ensancha la columna y empuja a «Respuestas
  pegadas» (visto el 2026-12-18 en producción). Funciona, pero conviene mostrarlo en una fila propia bajo la del
  día (o en un panel aparte) para que la tabla no se deforme.
- **Revisar en unos días** el motivo de los errores de la revisión de alineación (los anteriores al 2026-12-18
  21:22 salen como «Sin motivo registrado»). Si son demoras, bajar su razonamiento en Administración → IA.


## 2026-12-19 · Glosario del modelo: definiciones cargadas con `flask cargar-semillas`

**Versión en el servidor:** `main` en `eab6c18` (subido directo a `main`, sin PR). Desplegado el 2026-12-19 a las
17:48 (20:48 UTC). Después se copió `~/semillas-colegio` al contenedor y se corrió
`flask cargar-semillas /tmp/semillas`: «Glosario: 14 definiciones (1 término nuevo)», y se recargaron el
autochequeo (16 ítems, 28 pts), los dos ejemplos y las dos plantillas con los mismos archivos.
**Migraciones:** ninguna.

### Qué cambia
- **`flask cargar-semillas`** lee `GLOSARIO*.txt` de la carpeta de semillas (fuera del repo, que es público).
  Un bloque por término, separados por una línea en blanco: la primera línea es el término, con `[d,h,j]`
  opcional para las secciones, y las siguientes, la definición.
  - Un término que ya existe conserva su nombre y su orden (y sus secciones, si no trae corchetes).
  - Uno nuevo entra con orden 0.
  - Uno sin definición se omite.
  - Secciones desconocidas: el comando se detiene con un mensaje.
- **Definiciones cargadas:** los 13 términos de la 026 con texto del modelo marista, más **«EpA»** (nuevo), en las
  secciones D, F, G, H, I, J, V, K y E/L/M.

### Cómo probarlo
- Abre una EPPA en la sección H y despliega «¿Qué significa…?»: aparecen las definiciones de esa sección.

### Pendiente para una próxima vez
- **«Meta de aprendizaje»** sigue sin definición (no venía en el texto del glosario): no se muestra al docente.
  Cargarla en Administración → Glosario o en `GLOSARIO.txt`.
