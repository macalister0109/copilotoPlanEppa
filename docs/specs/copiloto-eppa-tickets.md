# Tickets · Copiloto EPPA Marista (MVP)

Spec: [2026-12-12-copiloto-eppa.md](2026-12-12-copiloto-eppa.md). Los números de criterio (C#) corresponden a la sección 9 de la spec.

Reglas:
- Cada ticket cabe en una sesión corta y deja el sistema funcionando, con `pytest` en verde.
- TDD: primero el test que falla, luego el código mínimo, después refactorizar.
- Ningún test llama a la IA real: se usa el adaptador falso (T09).
- El test de permisos (T05) crece con cada ticket que agrega rutas: toda ruta nueva entra a su tabla.

Estados: `[ ]` pendiente · `[~]` en curso · `[x]` hecho.

## Bloque 1 · Base

- [x] **T01 – Esqueleto del proyecto** · C25 · depende de: —
  `create_app()`, config desde `.env` (`.env.example` sin secretos), `requirements.txt`, `docker-compose.yml` (app + MariaDB), ruta `/salud`, `pytest` con BD `copiloto_test` y fixture de cliente. `.gitignore` y `git init`.
- [x] **T02 – Migraciones y esquema inicial** · base de todos · depende de: T01
  Runner `flask db-migrate` con tabla `schema_version`; `migrations/001_inicial.sql` con todas las tablas de la spec. Test: migra una BD vacía, quedan todas las tablas, y migrar dos veces no hace nada.
- [x] **T03 – Capa de acceso a datos** · C25 · depende de: T02
  `db.py` con `consultar`, `consultar_uno`, `ejecutar` y `transaccion()`, siempre parametrizados. Test estático que falla si encuentra SQL armado con f-string o `%` en `app/`.

## Bloque 2 · Autenticación y permisos

- [x] **T04 – Login y layout base** · C1 · depende de: T03
  Flask-Login, hash con werkzeug, `flask crear-admin` (contraseña por consola), login y logout, usuario inactivo rechazado, cookies seguras. Layout Bootstrap 5 mobile-first, azul marino y dorado, y panel `/` vacío según el rol.
- [x] **T05 – Roles y CSRF** · C2, C4 · depende de: T04
  Decorador `@requiere_rol(...)` (el helper `es_docente_de_eppa()` pasó a T22) y `CSRFProtect` global (incluye la cabecera `X-CSRFToken` en fetch). Test parametrizado de permisos sobre una tabla de rutas × roles.
- [x] **T06 – Bloqueo por intentos fallidos** · C1 · depende de: T04
  5 intentos fallidos en 15 min por correo → bloqueo temporal con mensaje genérico.

## Bloque 3 · Administración y catálogos

- [x] **T07 – Gestión de usuarios** · S3, C2 · depende de: T05
  `/admin/usuarios`: crear, editar, activar o desactivar, y asignar roles. Importación CSV con vista previa, reporte de errores por fila y contraseñas temporales que se muestran una vez.
- [x] **T07b – Entrar con correo o nombre de usuario; sin jefe de especialidad** · S3, S8, C1 · depende de: T07
  Columna `usuario` opcional (004), login con "Correo o usuario", bloqueo contado por cuenta, campo en `/admin/usuarios` y en `flask crear-admin` (que ahora da admin + profesor). Migraciones 005 y 006 quitan los roles `jefe_especialidad` y `utp`: solo quedan profesor y admin (S8).
- [ ] **T07c – Cambiar mi contraseña** · S3 · depende de: T07b
  `/cuenta/clave`: la persona cambia su contraseña (pide la actual). Las cuentas creadas por CSV deben cambiar la temporal en el primer ingreso.
- [ ] **T08 – Catálogos** · S4 · depende de: T05
  Especialidades (semilla "Formación General" y "Programación"), asignaturas/módulos (tipo EMTP/FG, nivel y `nota_alcance`, editable por el admin; semilla PBD 3°: "solo la parte de programación del OA1") y cursos por año (nivel, letra y especialidad).

## Bloque 4 · Capa de IA

- [ ] **T09 – Servicio de IA intercambiable** · C18 · depende de: T03
  `services/ia.py` con `pedir_ia(mensajes, opciones)` y `Respuesta`. Adaptadores `AnthropicAdapter`, `OpenAICompatAdapter` y `FalsoAdapter` (para tests). La selección se hace por `config.ia_proveedor` y las claves viven solo en `.env`. Test: cambiar el proveedor no toca código fuera de `services/`.
- [ ] **T10 – Streaming SSE** · C15 · depende de: T09
  `pedir_ia_stream` en los tres adaptadores; helper Flask `respuesta_sse(generador)`; `static/js/ia_stream.js` (fetch POST + ReadableStream + CSRF); manejo de timeout y de corte, que marca `estado='cortada'`.
- [ ] **T11 – Límite diario y registro de consumo** · C16, C17 · depende de: T09
  Incremento atómico en `uso_ia`, límite por usuario o global, respuesta 429 amable sin llamar al proveedor y fila en `sugerencia_ia` con modelo, tokens y versiones de prompt.
- [ ] **T12 – Prompts por capas y semillas** · C23 · depende de: T09
  `services/prompts.py` arma: sistema_base → marco_marista → contexto_EMTP/FG → seccion_X → accion → ejemplos, con prompt caching en las capas fijas. `002_semillas.sql`: prompts v1 derivados de `docs/referencia/instrucciones-copiloto-prototipo.md` (incluye contexto_FG genérico), los 15 ítems del autochequeo 2026, ejemplos de EPPA 03 PBD y EPPA 01 SO, `catalogo_opcion` (estrategias, énfasis, rasgos maristas con referencia MEM e instrumentos, tomados del prototipo y del autochequeo) y `guia_marista`. El armado incluye la `nota_alcance` de la asignatura.
- [ ] **T13 – Administración de la IA** · C23, C24 · depende de: T11, T12
  `/admin/ia` (proveedor, modelos y límites), `/admin/prompts` (ver versiones, crear nueva y activar), `/admin/rubrica`, `/admin/ejemplos`, `/admin/opciones` (catálogo de chips) y `/admin/uso`. Test: la clave de API nunca aparece en el HTML o JS servido.

## Bloque 5 · Cargador de programas

- [ ] **T14 – Subida de programas** · C5 · depende de: T08
  `/programas/nuevo`: PDF + tipo + especialidad + versión o año. Se guarda en el volumen `uploads/` con nombre por SHA-256, se registra el número de páginas (pypdf) y se avisa si el archivo está duplicado. Listado con estado y vigencia. Acceso: admin.
- [ ] **T15 – Tramos** · C6 · depende de: T14
  Vista del texto por página; crear un tramo (páginas desde-hasta ≤ 25, asignatura/módulo y etiqueta); validaciones.
- [ ] **T16 – Extracción con IA por tramo** · C7 · depende de: T15, T12
  Plantillas `extraccion_EMTP` y `extraccion_FG`, salida JSON con esquema (tool use) y validación. Estados `extraido`/`error`; se guarda `extraccion_json`. Tests con respuestas falsas de los dos tipos, más una prueba manual con `programa_programación.pdf` y `programa_pensamiento_comp_3°_4°.pdf`.
- [ ] **T17 – Verificación literal** · C8 · depende de: T16
  Normalización y búsqueda de cada texto de OA o AE en el texto fuente del tramo; marca "no encontrado literalmente".
- [ ] **T18 – Revisión editable y aprobación** · C9 · depende de: T17
  Tabla editable (agregar, editar y borrar filas; OA → AE → criterios / indicadores). Aprobación transaccional hacia las tablas definitivas. Un tramo en uso no se reabre: se pide una nueva versión.
- [ ] **T19 – Vigencia** · C10 · depende de: T18
  Marcar un programa como vigente desmarca otras versiones de los mismos módulos; los selectores usan solo el programa vigente o el del plan.

## Bloque 6 · Plan anual

- [ ] **T20 – Plan anual** · C11 · depende de: T18, T08
  Crear un plan (asignatura, programa vigente aprobado, año y cursos) y asignar OA/AE a los períodos 1–4 en una grilla usable en el celular. Lista "mis planes". Test: reproducir el plan 2026 de PBD 3° (OA1 con 3 competencias).

## Bloque 7 · Asistente EPPA

- [ ] **T21 – Crear EPPA desde el plan (sección A)** · C12 · depende de: T20
  `/eppa/nueva?plan=`: período, cursos del plan del mismo nivel y número. Crea la fila del responsable en `eppa_docente`. Lista "mis EPPA" (responsable o codocente).
- [ ] **T22 – Codocencia** · C3, C14b · depende de: T21
  `/eppa/<id>/docentes`: el responsable agrega o quita codocentes/PIE (buscador de usuarios con rol profesor). Permisos: helper `exigir_docente_de_eppa()` (404 si no) y docente de la EPPA vs. responsable.
- [ ] **T23 – Navegación y secciones de texto** · C12 · depende de: T21
  Barra de progreso en el orden A → F → B/C → H → I → D → J → K → G → E/L/M → Revisión, con salto libre entre secciones. Formularios de B, C, D (chips + detalle), E, G (chips de énfasis y de rasgos maristas, sello, aprendizaje de todos y guía rápida marista desplegable), H, L y M, más la guía fija de cada sección. UI basada en `docs/referencia/prototipo-copiloto-eppa.html` (pasos en píldoras, tarjeta por sección y modo oscuro).
- [ ] **T24 – Sección F** · C14 · depende de: T23
  Casillas de OA/AE del plan: primero los del período y, plegados, los de otros períodos (con aviso y `fuera_de_periodo`). Texto oficial no editable; campo F.2.
- [ ] **T25 – Secciones I, J y K enlazadas** · C12 · depende de: T23
  Listas dinámicas: metas parciales; actividades con selector de meta parcial y horas; evaluaciones con propósito, instrumento, actividad y qué se evalúa.
- [ ] **T26 – Autoguardado y conflicto entre codocentes** · C13, C14c · depende de: T23
  Autoguardado con debounce de 5 s y al cambiar de sección; `version_edicion` y aviso de conflicto con las opciones recargar o sobrescribir.
- [ ] **T27 – Botones "Dame ideas" y "Revisa lo que escribí"** · C15, C16, C17 · depende de: T10, T11, T12, T24, T25
  Endpoint SSE por sección y acción, con el contexto de la EPPA (datos, OA oficiales y texto actual). Panel de respuesta en streaming que nunca modifica el formulario, más el estado de límite alcanzado.
- [ ] **T28 – Protección de datos de estudiantes** · riesgo 1 · depende de: T27
  Aviso fijo en "Aprendizaje de todos" y en las actividades; detección de RUT y patrones de nombres antes de enviar a la IA, con advertencia y la opción de editar o enviar igual.

## Bloque 8 · Revisión y cierre

- [ ] **T29 – Chequeos deterministas** · C19 · depende de: T25, T24
  Secciones vacías, actividades sin meta parcial, metas parciales sin actividad, evaluaciones sin actividad, horas ≠ duración y OA de otro período.
- [ ] **T30 – Revisión de alineación con IA** · C19 · depende de: T29, T27
  Prompt `revision_alineacion` con la EPPA completa y el autochequeo activo. Lista por eslabón y puntaje orientativo por ítem, guardados en `revision_json`. Los códigos OA mencionados se cruzan con la BD.
- [ ] **T31 – Cerrar y reabrir** · C20 · depende de: T30, T22
  Solo el responsable; se exigen secciones obligatorias completas y al menos una revisión.

## Bloque 9 · Exportación

- [ ] **T32 – EPPA A–M en texto** · C21 · depende de: T24, T25
  `armar_eppa_a_m()`; vista `/eppa/<id>/exportar` y botón "Copiar EPPA" con los textos oficiales de los OA y todos los docentes y cursos.
- [ ] **T33 – Word oficial relleno** · C22 · depende de: T32
  `services/exportar.py`: ubica los 13 cuadros por título, escribe en las copias DrawingML y VML y recalcula el alto. Tests: el .docx tiene el contenido en ambas copias, se reabre con python-docx y el contenido de EPPA 03 PBD cabe sin cortes (revisión visual manual en Word y LibreOffice).
- [ ] **T34 – Plantilla configurable** · C22b · depende de: T33
  `/admin/plantilla-eppa`: subir o reemplazar el Word, con validación de los 13 títulos; `config.plantilla_eppa_docx`.

## Bloque 10 · Pulido y piloto

- [ ] **T35 – Móvil y accesibilidad** · C26 · depende de: T27, T32
  Revisión a 375 px (secciones, botones de IA y listas de J y K), foco y etiquetas de formularios, contraste azul marino/dorado.
- [~] **T36 – Listo para el VPS (sin desplegar)** · — · depende de: T35
  Dockerfile con gunicorn (`gthread`), volúmenes `uploads/` y BD, script de respaldo `mysqldump` previo a migrar y README de despliegue. Prueba de humo opcional con la IA real (`pytest -m ia_real`). **El despliegue al VPS requiere confirmación explícita.**
  Adelantado el 2026-12-12: `docker-compose.prod.yml` (BD sin puertos, app en 127.0.0.1:18030, usuario de BD propio), Dockerfile con gunicorn y sin root, ProxyFix (`PROXY_SALTOS`), `despliegue/nginx-eppa.conf`, `despliegue/respaldar.sh` y `docs/despliegue.md`; probado en local con Docker. Falta: prueba de humo con la IA real (después de T09) y revisar timeouts de SSE (T10).
- [ ] **T37 – Piloto** · C27 · depende de: T36
  Macarena, 1 docente EMTP y 1 docente de FG: carga y aprobación de programas, plan anual, EPPA completa y exportación. Los hallazgos se registran como tickets nuevos.

## Camino crítico

T01 → T02 → T03 → T04 → T05 → T08 → T14 → T15 → T16 → T17 → T18 → T20 → T21 → T23 → T24/T25 → T27 → T29 → T30 → T32 → T33 → T36 → T37.
La capa de IA (T09–T13) avanza en paralelo después de T03 y debe estar lista antes de T16.
