# Spec · Copiloto EPPA Marista (MVP)

- **Fecha:** 2026-12-12 · **Estado:** aprobada por Macarena (2026-12-12)
- **Fuentes:** prompt inicial del proyecto, `docs/referencia/instrucciones-copiloto-prototipo.md`, `documentos/` (formato EPPA 2026, autochequeo EPPA 2026, formato plan anual 2026, EPPA reales de PBD, SO, DAW, DBD y ABD, y programas Mineduc).

## 0. Decisiones de la entrevista

| # | Decisión | Estado |
|---|---|---|
| S1 | **F** = F.1 (OA + aprendizajes esperados o competencias; en FG, también OA de habilidades y de actitudes) + F.2 (contenido declarativo relevante). **G. Énfasis colegial** = competencia para el aprendizaje (responsabilidad, autonomía y/o desarrollo del pensamiento) + **sello marista** + "Aprendizaje de todos". | Confirmado: el sello va en el énfasis colegial. |
| S2 | La revisión de alineación usa como pauta el **autochequeo EPPA 2026** (ítems y puntajes en la BD, editables por el admin), además de la cadena OA ↔ meta ↔ metas parciales ↔ actividades ↔ evaluaciones ↔ sello ↔ aprendizaje de todos. Entrega un puntaje **orientativo** y sugerencias, sin reescribir. | Confirmado. |
| S3 | **Cuentas locales** (correo **o nombre de usuario** + contraseña) cargadas por el administrador, de a una o por CSV. Sin autorregistro. | Confirmado; el nombre de usuario se agregó el 2026-12-12 (T07b). |
| S8 | **Uso casi personal:** la app es para Macarena y uno que otro profe, no para facilitar la gestión de UTP. Solo hay dos roles: `profesor` y `admin`. Se eliminan `jefe_especialidad` y `utp`; todo lo que hacían (programas, catálogos, prompts, uso de IA) lo hace `admin`. Se mantienen las cuentas, la codocencia y la importación CSV (sin crecer). | Decidido el 2026-12-12, después de T07. |
| S9 | **IA en modo mixto, sin API de pago.** (a) **Ayuda por sección** ("Dame ideas", "Revisa lo que escribí") → **Groq** (plan gratis, API compatible con OpenAI), respuesta automática en el panel; si Groq falla o se agota la cuota, el panel ofrece **copiar prompt** como respaldo. (b) **Extracción de programas** y **revisión de alineación** → **copiar prompt**: la app arma el prompt (capas de 6.3), el docente lo pega en su cuenta de Claude con **Copiar** y **Abrir Claude**, y pega de vuelta el JSON, que la app valida. El proveedor de cada acción se cambia en `/admin/ia`; la capa sigue siendo intercambiable (un adaptador Anthropic de pago se puede agregar después). | Decidido el 2026-12-12, después de T07b: primero solo copiar prompt; el mismo día, mixto con Groq. |
| S4 | **Codocencia**: una EPPA tiene un docente responsable y cero o más codocentes (incluye PIE), y puede abarcar **varios cursos del mismo nivel**. Cada EPPA se asocia a un **período (1–4)** del plan anual, que equivale a la "fase". **Solo el responsable (el docente de la asignatura) la edita**; los codocentes y PIE la leen y la revisan. | Confirmado; "solo el responsable edita" decidido el 2026-12-13, después de T26. |
| S5 | Los OA de la EPPA salen **solo del plan anual existente**. El asistente muestra primero los del período de la EPPA; los de otros períodos del mismo plan se pueden elegir con un aviso. No se puede crear una EPPA sin plan anual. | Confirmado. |
| S6 | Exportación .docx **rellenando `FORMATO EPPA-2026.docx`** (entra al MVP). La plantilla tiene 13 cuadros de texto de alto fijo (`noAutofit`), cada uno duplicado en DrawingML y VML: se escribe en ambas copias y se ajusta el alto de cada cuadro según el largo del texto. | Confirmado. |
| S7 | "Terminado" = piloto: Macarena + 1 docente EMTP + 1 docente de FG crean cada uno una EPPA completa, con un programa cargado y aprobado por el admin, y la exportan (texto y .docx). | Confirmado. |

## 1. Objetivo

Una app web, principalmente para Macarena y algunos colegas (EMTP y Formación General), que guía a cada docente para planificar una EPPA en el formato Maristas Chile. Usa solo OA de programas aprobados por el admin y una IA que pregunta, ofrece opciones y revisa la coherencia, **sin planificar por el docente**.

## 2. Alcance

### Incluye (MVP)
1. Login con correo o nombre de usuario, y dos roles: `profesor` y `admin` (ver S8). Un usuario puede tener varios roles.
2. Administración: usuarios, especialidades (incluye "Formación General"), asignaturas y módulos.
3. **Cargador de programas**: subida del PDF, definición de tramos por rango de páginas, extracción con IA por tramo (prompt copiado a Claude y JSON pegado de vuelta, S9), revisión en tabla editable, aprobación y control de vigencia por versión o año.
4. **Plan anual** por docente: asignatura o módulo, año, curso(s) y OA (o aprendizajes esperados) distribuidos en 4 períodos.
5. **Asistente EPPA** en el orden A → F → B/C → H → I → D → J → K → G → E/L/M → revisión, con borrador guardado en la BD (autoguardado).
6. En cada sección: guía fija (para qué sirve y preguntas orientadoras), botón **"Dame ideas"** (2–3 opciones) y botón **"Revisa lo que escribí"** (retroalimentación breve con el porqué), con respuesta automática de Groq en un panel junto a la sección y "copiar prompt" como respaldo (S9).
7. **Revisión de alineación** con IA antes de cerrar (S2), con el JSON de la respuesta pegado de vuelta (S9).
8. **Exportación** en orden A–M: texto para copiar (botón "Copiar EPPA") y descarga .docx con el formato oficial del colegio (S6).
11. **Codocencia** (S4): el responsable agrega o quita codocentes; los codocentes y PIE la ven, la revisan y dejan comentarios por sección, pero solo el responsable la edita y pide ayuda a la IA.
9. Capa de IA intercambiable en **modo mixto** (S9): Groq para la ayuda y "copiar prompt" para extracción y revisión, con proveedor por acción en `/admin/ia`, contador diario de llamadas a Groq, registro de respuestas y prompts versionados en la BD.
10. Plantillas de prompt, marco marista, ejemplos de EPPA y pauta de autochequeo **editables en la BD** (por el admin), con versión.

### No incluye (después del MVP)
- Panel de cobertura de OA para UTP (el modelo de datos ya lo permite).
- Compartir, reutilizar o duplicar EPPA entre profesores que no son codocentes.
- Edición por codocentes o en tiempo real: solo el responsable edita su EPPA.
- Login con Google.
- Flujo de aprobación de EPPA por UTP (en el MVP la EPPA solo pasa a "cerrada" por el docente).
- Chat libre con el copiloto (solo los botones por sección).
- Streaming de respuestas (Groq responde en 1–2 s) y adaptadores de pago (Anthropic, etc.); la interfaz de `services/ia.py` los permite agregar después (S9).
- Versión corta del prompt para un Proyecto de Claude con las capas fijas como instrucciones del proyecto.
- OCR de PDF escaneados: los programas de prueba traen texto extraíble con pypdf (verificado).
- Datos de estudiantes de cualquier tipo.

## 3. Arquitectura

```
app/
  __init__.py          # create_app(), config desde .env
  db.py                # conexión PyMySQL, helpers query/execute (siempre parametrizados)
  auth/                # blueprint: login, logout, decorador @requiere_rol
  admin/               # usuarios, especialidades, asignaturas, config IA, prompts, uso
  programas/           # cargador, tramos, extracción, revisión, aprobación
  planes/              # plan anual
  eppa/                # asistente, secciones, ayuda IA (copiar prompt), revisión, exportación
  services/
    ia.py              # pedir_ia(mensajes, opciones) / pedir_ia_stream(...)
    proveedores/       # anthropic_adapter.py, openai_compat_adapter.py
    prompts.py         # arma el prompt por capas desde la BD
    pdf.py             # extracción de texto por páginas (pypdf)
    exportar.py        # texto A–M y .docx (relleno de la plantilla oficial con lxml)
  templates/, static/  # Jinja + Bootstrap 5, JS mínimo para copiar prompt y autoguardado
migrations/            # 001_inicial.sql, 002_semillas.sql ... + runner simple
tests/                 # pytest, BD de test separada (copiloto_test)
docker-compose.yml     # app + mariadb (dev y futuro VPS)
```

**Decisiones de arquitectura**
- **PyMySQL con SQL explícito y parametrizado**, sin ORM. Es el estilo de Macarena, y el requisito "consultas parametrizadas" es auditable con grep. Las migraciones son archivos `.sql` numerados, con una tabla `schema_version` y un comando `flask db-migrate`.
- **Jinja + Bootstrap 5**, sin framework SPA: mobile-first, con poca complejidad y fácil de mantener. Colores: azul marino `#0B2545` y dorado `#C9A227` (ajustables por variable CSS), con modo claro y oscuro como el prototipo.
- **CSRF** con Flask-WTF (`CSRFProtect`) en todos los POST, incluidas las llamadas fetch (cabecera `X-CSRFToken`).
- **Contraseñas** con hash de `werkzeug.security`, sesión con Flask-Login, cookie `Secure`/`HttpOnly`/`SameSite=Lax` y límite de intentos de login.
- **IA en modo mixto** (S9): el servidor llama a Groq solo para la ayuda por sección (petición simple, sin streaming, timeout 30 s); para extracción y revisión solo arma prompts y valida el JSON pegado. Gunicorn con workers `gthread`, para que una espera a Groq no bloquee la app.
- **Archivos PDF** guardados fuera de `static/` (volumen Docker `uploads/`), con nombre por SHA-256 y servidos solo al admin.

## 4. Modelo de datos

Cambios respecto del borrador del prompt:
- `config_marco` se **unifica** en `prompt_plantilla` (clave `marco_marista`). Así, marco, system prompt e instrucciones por sección comparten el mismo versionado.
- Las secciones I, J y K se guardan como **filas** (metas parciales, actividades y evaluaciones enlazadas), no como texto libre. Así la revisión de alineación puede verificar que cada actividad apunte a una meta parcial y cada evaluación a una actividad.
- Se agregan `programa_tramo` (extracción por tramos), `rubrica_item` (autochequeo), `ejemplo_eppa` (ejemplos por sección) y `usuario_rol` (roles múltiples).
- Codocencia y cursos (S4): catálogo `curso` (nivel + letra + año, lo carga el admin) y tablas puente `eppa_docente` y `eppa_curso`. `eppa.profesor_id` pasa a llamarse `responsable_id`, y `plan_anual_curso` reemplaza el texto libre de cursos.
- El estado de aprobación vive en el **tramo**: el copiloto solo usa objetivos de tramos `aprobado` en programas `vigente`.

```sql
-- 001_inicial.sql  (MariaDB 10.6+, utf8mb4)

CREATE TABLE rol (
  id TINYINT UNSIGNED PRIMARY KEY,
  codigo VARCHAR(30) NOT NULL UNIQUE          -- profesor, admin (jefe_especialidad y utp se quitaron en 005 y 006, ver S8)
);

CREATE TABLE especialidad (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(120) NOT NULL UNIQUE,        -- incluye 'Formación General'
  activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE usuario (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(150) NOT NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  limite_ia_diario SMALLINT UNSIGNED NULL,    -- NULL = usa el límite global
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE usuario_rol (
  usuario_id INT UNSIGNED NOT NULL,
  rol_id TINYINT UNSIGNED NOT NULL,
  especialidad_id INT UNSIGNED NULL,          -- sin uso desde S8 (siempre NULL)
  PRIMARY KEY (usuario_id, rol_id),
  FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  FOREIGN KEY (rol_id) REFERENCES rol(id),
  FOREIGN KEY (especialidad_id) REFERENCES especialidad(id)
);

CREATE TABLE asignatura_modulo (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  especialidad_id INT UNSIGNED NOT NULL,
  nombre VARCHAR(150) NOT NULL,
  tipo ENUM('EMTP','FG') NOT NULL,
  nivel VARCHAR(30) NOT NULL,                 -- '3° medio', '4° medio', '3° y 4° medio'
  horas_anuales SMALLINT UNSIGNED NULL,
  nota_alcance TEXT NULL,                     -- acuerdos que la IA debe respetar; ej. PBD 3°:
                                              -- "solo la parte de programación del OA1; BD se ve en 4°"
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_asig (especialidad_id, nombre, nivel),
  FOREIGN KEY (especialidad_id) REFERENCES especialidad(id)
);

CREATE TABLE programa (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  titulo VARCHAR(200) NOT NULL,
  tipo ENUM('EMTP','FG') NOT NULL,
  especialidad_id INT UNSIGNED NOT NULL,
  version VARCHAR(60) NOT NULL,               -- ej. 'Decreto 954/2015' o '2019'
  anio_vigencia_desde SMALLINT UNSIGNED NOT NULL,
  vigente BOOLEAN NOT NULL DEFAULT FALSE,
  pdf_ruta VARCHAR(255) NOT NULL,
  pdf_sha256 CHAR(64) NOT NULL,
  pdf_paginas SMALLINT UNSIGNED NOT NULL,
  subido_por INT UNSIGNED NOT NULL,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_prog_pdf (pdf_sha256),
  FOREIGN KEY (especialidad_id) REFERENCES especialidad(id),
  FOREIGN KEY (subido_por) REFERENCES usuario(id)
);

-- Un PDF EMTP trae varios módulos; uno FG, varias unidades.
-- Cada tramo = rango de páginas asociado a una asignatura/módulo.
CREATE TABLE programa_tramo (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  programa_id INT UNSIGNED NOT NULL,
  asignatura_modulo_id INT UNSIGNED NOT NULL,
  etiqueta VARCHAR(150) NOT NULL,             -- 'Módulo 3: Programación de BD', 'Unidad 1'
  pagina_desde SMALLINT UNSIGNED NOT NULL,
  pagina_hasta SMALLINT UNSIGNED NOT NULL,
  estado ENUM('pendiente','extraido','aprobado','error') NOT NULL DEFAULT 'pendiente',
  extraccion_json JSON NULL,                  -- salida cruda de la IA (auditoría)
  prompt_plantilla_id INT UNSIGNED NULL,
  error TEXT NULL,
  aprobado_por INT UNSIGNED NULL,
  aprobado_en DATETIME NULL,
  CHECK (pagina_hasta >= pagina_desde),
  FOREIGN KEY (programa_id) REFERENCES programa(id),
  FOREIGN KEY (asignatura_modulo_id) REFERENCES asignatura_modulo(id),
  FOREIGN KEY (aprobado_por) REFERENCES usuario(id)
);

CREATE TABLE objetivo (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  tramo_id INT UNSIGNED NOT NULL,
  asignatura_modulo_id INT UNSIGNED NOT NULL,
  codigo VARCHAR(30) NOT NULL,                -- 'OA 1', 'OA g', 'OA 4'
  tipo ENUM('OA','OA_habilidad','OA_actitud','OA_generico') NOT NULL,
  texto TEXT NOT NULL,
  unidad VARCHAR(150) NULL,
  orden SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  FOREIGN KEY (tramo_id) REFERENCES programa_tramo(id),
  FOREIGN KEY (asignatura_modulo_id) REFERENCES asignatura_modulo(id)
);

CREATE TABLE aprendizaje_esperado (           -- EMTP (en el plan anual: "competencias")
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  objetivo_id INT UNSIGNED NOT NULL,
  codigo VARCHAR(30) NOT NULL,                -- 'AE 1.4'
  texto TEXT NOT NULL,
  orden SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  FOREIGN KEY (objetivo_id) REFERENCES objetivo(id)
);

CREATE TABLE criterio_evaluacion (            -- EMTP
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  aprendizaje_esperado_id INT UNSIGNED NOT NULL,
  codigo VARCHAR(30) NULL,
  texto TEXT NOT NULL,
  FOREIGN KEY (aprendizaje_esperado_id) REFERENCES aprendizaje_esperado(id)
);

CREATE TABLE indicador (                      -- FG
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  objetivo_id INT UNSIGNED NOT NULL,
  texto TEXT NOT NULL,
  FOREIGN KEY (objetivo_id) REFERENCES objetivo(id)
);

CREATE TABLE actividad_sugerida (             -- ambos tipos, opcional
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  tramo_id INT UNSIGNED NOT NULL,
  objetivo_id INT UNSIGNED NULL,
  titulo VARCHAR(200) NOT NULL,
  resumen TEXT NULL,
  FOREIGN KEY (tramo_id) REFERENCES programa_tramo(id),
  FOREIGN KEY (objetivo_id) REFERENCES objetivo(id)
);

CREATE TABLE curso (                         -- lo carga el admin cada año
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  anio SMALLINT UNSIGNED NOT NULL,
  nivel TINYINT UNSIGNED NOT NULL,            -- 1..4 (medio)
  letra VARCHAR(3) NOT NULL,                  -- 'F'
  especialidad_id INT UNSIGNED NULL,          -- NULL en cursos sin especialidad
  UNIQUE KEY uq_curso (anio, nivel, letra),
  FOREIGN KEY (especialidad_id) REFERENCES especialidad(id)
);

CREATE TABLE plan_anual (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  profesor_id INT UNSIGNED NOT NULL,
  asignatura_modulo_id INT UNSIGNED NOT NULL,
  programa_id INT UNSIGNED NOT NULL,
  anio SMALLINT UNSIGNED NOT NULL,
  actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_plan (profesor_id, asignatura_modulo_id, anio),
  FOREIGN KEY (profesor_id) REFERENCES usuario(id),
  FOREIGN KEY (asignatura_modulo_id) REFERENCES asignatura_modulo(id),
  FOREIGN KEY (programa_id) REFERENCES programa(id)
);

CREATE TABLE plan_anual_curso (
  plan_anual_id INT UNSIGNED NOT NULL,
  curso_id INT UNSIGNED NOT NULL,
  PRIMARY KEY (plan_anual_id, curso_id),
  FOREIGN KEY (plan_anual_id) REFERENCES plan_anual(id) ON DELETE CASCADE,
  FOREIGN KEY (curso_id) REFERENCES curso(id)
);

CREATE TABLE plan_anual_oa (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  plan_anual_id INT UNSIGNED NOT NULL,
  periodo TINYINT UNSIGNED NOT NULL,
  objetivo_id INT UNSIGNED NOT NULL,
  aprendizaje_esperado_id INT UNSIGNED NULL,
  CHECK (periodo BETWEEN 1 AND 4),
  UNIQUE KEY uq_plan_oa (plan_anual_id, periodo, objetivo_id, aprendizaje_esperado_id),
  FOREIGN KEY (plan_anual_id) REFERENCES plan_anual(id) ON DELETE CASCADE,
  FOREIGN KEY (objetivo_id) REFERENCES objetivo(id),
  FOREIGN KEY (aprendizaje_esperado_id) REFERENCES aprendizaje_esperado(id)
);

CREATE TABLE eppa (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  responsable_id INT UNSIGNED NOT NULL,       -- dueño del plan anual del que nace
  asignatura_modulo_id INT UNSIGNED NOT NULL,
  plan_anual_id INT UNSIGNED NOT NULL,        -- S5: sin plan no hay EPPA
  anio SMALLINT UNSIGNED NOT NULL,
  periodo TINYINT UNSIGNED NOT NULL,          -- A: fase/período 1-4
  numero SMALLINT UNSIGNED NULL,              -- 'EPPA 03'
  estado ENUM('borrador','cerrada') NOT NULL DEFAULT 'borrador',
  seccion_actual CHAR(1) NOT NULL DEFAULT 'A',
  titulo VARCHAR(200) NULL,                   -- B
  duracion_horas SMALLINT UNSIGNED NULL,      -- C (horas pedagógicas)
  estrategias_sel JSON NULL,                  -- D: opciones elegidas de catalogo_opcion('estrategia')
  estrategia TEXT NULL,                       -- D: cómo se aplica (ej. "ABP: el Kiosquito...")
  descripcion TEXT NULL,                      -- E
  contenido_declarativo TEXT NULL,            -- F.2
  enfasis_sel JSON NULL,                      -- G: catalogo_opcion('enfasis')
  enfasis_detalle TEXT NULL,                  -- G: cómo se trabaja la competencia
  rasgos_sel JSON NULL,                       -- G: catalogo_opcion('rasgo_marista')
  sello_marista TEXT NULL,                    -- G: cómo se viven los rasgos en la unidad
  aprendizaje_de_todos TEXT NULL,             -- G
  meta TEXT NULL,                             -- H
  tarea_autentica TEXT NULL,                  -- H
  materiales TEXT NULL,                       -- L
  anexos TEXT NULL,                           -- M
  revision_json JSON NULL,                    -- última revisión de alineación
  revision_puntaje DECIMAL(4,1) NULL,
  revision_en DATETIME NULL,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  actualizado_por INT UNSIGNED NULL,
  version_edicion INT UNSIGNED NOT NULL DEFAULT 1,  -- bloqueo optimista entre codocentes
  CHECK (periodo BETWEEN 1 AND 4),
  FOREIGN KEY (responsable_id) REFERENCES usuario(id),
  FOREIGN KEY (actualizado_por) REFERENCES usuario(id),
  FOREIGN KEY (asignatura_modulo_id) REFERENCES asignatura_modulo(id),
  FOREIGN KEY (plan_anual_id) REFERENCES plan_anual(id)
);

CREATE TABLE eppa_docente (                   -- A: incluye al responsable
  eppa_id INT UNSIGNED NOT NULL,
  usuario_id INT UNSIGNED NOT NULL,
  rol_eppa ENUM('responsable','codocente','pie') NOT NULL,
  PRIMARY KEY (eppa_id, usuario_id),
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (usuario_id) REFERENCES usuario(id)
);

CREATE TABLE eppa_curso (                     -- A: uno o más cursos del mismo nivel
  eppa_id INT UNSIGNED NOT NULL,
  curso_id INT UNSIGNED NOT NULL,
  PRIMARY KEY (eppa_id, curso_id),
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (curso_id) REFERENCES curso(id)
);

CREATE TABLE eppa_oa (                        -- F.1
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  objetivo_id INT UNSIGNED NOT NULL,
  aprendizaje_esperado_id INT UNSIGNED NULL,
  fuera_de_periodo BOOLEAN NOT NULL DEFAULT FALSE, -- S5: está en el plan, pero en otro período
  UNIQUE KEY uq_eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id),
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (objetivo_id) REFERENCES objetivo(id),
  FOREIGN KEY (aprendizaje_esperado_id) REFERENCES aprendizaje_esperado(id)
);

CREATE TABLE eppa_meta_parcial (              -- I
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  orden TINYINT UNSIGNED NOT NULL,
  texto TEXT NOT NULL,
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE
);

CREATE TABLE eppa_actividad (                 -- J
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  orden TINYINT UNSIGNED NOT NULL,
  meta_parcial_id INT UNSIGNED NULL,
  descripcion TEXT NOT NULL,
  horas SMALLINT UNSIGNED NULL,
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (meta_parcial_id) REFERENCES eppa_meta_parcial(id) ON DELETE SET NULL
);

CREATE TABLE eppa_evaluacion (                -- K
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  actividad_id INT UNSIGNED NULL,
  proposito ENUM('diagnostica','formativa','sumativa') NOT NULL,
  instrumento VARCHAR(100) NOT NULL,          -- lista de cotejo, rúbrica, pauta de observación...
  que_evalua TEXT NULL,
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (actividad_id) REFERENCES eppa_actividad(id) ON DELETE SET NULL
);

CREATE TABLE prompt_plantilla (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  clave VARCHAR(60) NOT NULL,                 -- 'sistema_base','marco_marista','contexto_EMTP',
                                              -- 'contexto_FG','seccion_H','accion_ideas',
                                              -- 'accion_revisar','revision_alineacion',
                                              -- 'extraccion_EMTP','extraccion_FG'
  version SMALLINT UNSIGNED NOT NULL,
  texto MEDIUMTEXT NOT NULL,
  activa BOOLEAN NOT NULL DEFAULT FALSE,      -- una activa por clave (validado en la app)
  nota VARCHAR(255) NULL,
  creado_por INT UNSIGNED NOT NULL,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_prompt (clave, version),
  FOREIGN KEY (creado_por) REFERENCES usuario(id)
);

CREATE TABLE rubrica_item (                   -- autochequeo EPPA (S2)
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  version SMALLINT UNSIGNED NOT NULL,
  seccion CHAR(2) NOT NULL,                   -- 'A','F1','F2','H1','K2'...
  descripcion TEXT NOT NULL,
  puntaje_max DECIMAL(3,1) NOT NULL,
  activa BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE catalogo_opcion (                -- chips de selección, editables por el admin
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  tipo ENUM('estrategia','enfasis','rasgo_marista','instrumento') NOT NULL,
  texto VARCHAR(120) NOT NULL,
  detalle TEXT NULL,                          -- rasgo_marista: descripción + referencia MEM
  orden SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE KEY uq_opcion (tipo, texto)
);

CREATE TABLE ejemplo_eppa (                   -- ejemplos de estilo por sección
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  tipo ENUM('EMTP','FG') NOT NULL,
  seccion CHAR(1) NOT NULL,
  texto TEXT NOT NULL,
  fuente VARCHAR(150) NULL,                   -- 'EPPA 03 PBD 2026'
  activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE sugerencia_ia (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  usuario_id INT UNSIGNED NOT NULL,
  eppa_id INT UNSIGNED NULL,
  tramo_id INT UNSIGNED NULL,
  seccion CHAR(1) NULL,
  accion ENUM('ideas','revisar','alineacion','extraccion') NOT NULL,
  prompt_versiones JSON NOT NULL,             -- {"sistema_base":3,"marco_marista":2,"seccion_H":1,...}
  proveedor VARCHAR(30) NOT NULL,
  modelo VARCHAR(60) NOT NULL,
  respuesta MEDIUMTEXT NULL,
  tokens_entrada INT UNSIGNED NULL,
  tokens_salida INT UNSIGNED NULL,
  estado ENUM('ok','error','cortada') NOT NULL,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_usuario_fecha (usuario_id, creado_en),
  FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE SET NULL,
  FOREIGN KEY (tramo_id) REFERENCES programa_tramo(id) ON DELETE SET NULL
);

CREATE TABLE uso_ia (                         -- agregado diario, para el límite rápido
  usuario_id INT UNSIGNED NOT NULL,
  fecha DATE NOT NULL,
  llamadas SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  tokens_entrada INT UNSIGNED NOT NULL DEFAULT 0,
  tokens_salida INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (usuario_id, fecha),
  FOREIGN KEY (usuario_id) REFERENCES usuario(id)
);

CREATE TABLE config (                         -- clave/valor no secreto
  clave VARCHAR(60) PRIMARY KEY,              -- 'ia_proveedor','ia_modelo_ayuda','ia_modelo_extraccion',
                                              -- 'ia_limite_diario_default','ia_max_tokens_respuesta',
                                              -- 'plantilla_eppa_docx' (ruta del Word oficial vigente)
  valor VARCHAR(255) NOT NULL
);
```

**`002_semillas.sql`:** roles, especialidad "Formación General" y "Programación", ítems del autochequeo 2026 (los 15 ítems del docx, A a M, 26 pts en total; M sin puntaje), prompts v1 (derivados de `instrucciones-copiloto-prototipo.md`), ejemplos de sección tomados de EPPA 03 PBD y EPPA 01 SO, y la config por defecto. El primer admin se crea con `flask crear-admin` (contraseña por consola, nunca en la semilla).

## 5. Rutas y permisos

`P` = profesor · `A` = admin (los roles jefe de especialidad y UTP se quitaron, ver S8). Toda ruta exige login salvo `/auth/login`. Si un usuario intenta abrir un recurso ajeno, recibe **404** (no 403), para no revelar qué ids existen.

| Método | Ruta | Qué hace | Roles |
|---|---|---|---|
| GET/POST | `/auth/login`, POST `/auth/logout` | sesión | todos |
| GET | `/` | panel: mis EPPA, mis planes, accesos según rol | todos |
| GET/POST | `/admin/usuarios`, `/admin/usuarios/<id>`, POST `/admin/usuarios/importar` (CSV) | gestión de usuarios y roles | A |
| GET/POST | `/admin/especialidades`, `/admin/asignaturas`, `/admin/cursos` | catálogos | A |
| GET/POST | `/admin/plantilla-eppa` | subir o reemplazar el Word oficial (se valida que tenga los 13 cuadros) | A |
| GET/POST | `/admin/ia` | proveedor por acción (Groq / copiar prompt), modelo y límite diario | A |
| GET | `/admin/uso` | llamadas a Groq y respuestas pegadas por usuario y día | A |
| GET/POST | `/admin/prompts`, `/admin/prompts/<clave>/nueva`, POST `/admin/prompts/<id>/activar` | versiones de prompts y marco | A |
| GET/POST | `/admin/rubrica`, `/admin/ejemplos`, `/admin/opciones` | autochequeo, ejemplos y catálogo de chips | A |
| GET | `/programas/` | lista con estado y vigencia | A |
| GET/POST | `/programas/nuevo` | subir PDF + tipo + versión | A |
| GET | `/programas/<id>` | detalle y tramos; vista de texto por página | A |
| POST | `/programas/<id>/tramos` | crear tramo (páginas + asignatura/módulo) | A |
| GET/POST | `/programas/tramos/<t>/extraer` | GET: prompt de extracción para copiar · POST: JSON pegado, validado | A |
| GET/POST | `/programas/tramos/<t>/revisar` | tabla editable de lo extraído | A |
| POST | `/programas/tramos/<t>/aprobar` | guarda en tablas definitivas | A |
| POST | `/programas/<id>/vigencia` | marcar vigente (desmarca otras versiones de los mismos módulos) | A |
| GET | `/planes/` | mis planes | P |
| GET/POST | `/planes/nuevo`, `/planes/<id>` | crear/editar plan (OA × período) | P (dueño) |
| GET | `/eppa/` | EPPA donde soy responsable o codocente | P |
| GET/POST | `/eppa/nueva?plan=<id>` | A: datos iniciales, desde uno de mis planes | P (dueño del plan) |
| GET/POST | `/eppa/<id>/docentes` | agregar o quitar codocentes/PIE | P (**responsable**) |
| GET/POST | `/eppa/<id>/<seccion>` | GET: ver sección · POST: guardar | GET: P (docente de la EPPA) · POST: P (**responsable**) |
| POST | `/eppa/<id>/autoguardar` | guardado parcial (JSON, con `version_edicion`) | P (**responsable**) |
| POST | `/eppa/<id>/ia/<seccion>/<accion>` | `ideas`/`revisar`: responde con Groq (o el prompt para copiar si falla); con `respuesta`, guarda lo pegado | P (**responsable**) |
| GET/POST | `/eppa/<id>/revision` | revisión de alineación: chequeos deterministas + prompt para copiar · POST: JSON pegado | P (docente de la EPPA) |
| POST | `/eppa/<id>/cerrar`, `/eppa/<id>/reabrir` | cambio de estado | P (**responsable**) |
| GET | `/eppa/<id>/exportar` | vista A–M + "Copiar EPPA" | P (docente de la EPPA) |
| GET | `/eppa/<id>/exportar.docx` | descarga en el formato oficial | P (docente de la EPPA) |

"Docente de la EPPA" = cualquier fila de `eppa_docente` (puede ver, revisar y exportar); "responsable" = quien la edita. El rol `profesor` se puede combinar con los demás: Macarena, por ejemplo, será `admin` + `profesor`. Un codocente o docente PIE de otra especialidad necesita al menos el rol `profesor`.

## 6. Flujos clave

### 6.1 Cargador de programas
1. El admin sube el PDF con tipo (EMTP/FG), especialidad, título y versión o año. El sistema guarda el archivo, el SHA-256 y el número de páginas, y rechaza duplicados.
2. Ve el texto extraído por página (pypdf) para ubicar módulos y unidades, y crea **tramos**: rango de páginas + asignatura/módulo (que puede crear ahí mismo) + etiqueta. Límite: **≤ 25 páginas por tramo**.
3. Al pulsar "Extraer", se envía el texto del tramo con la plantilla `extraccion_EMTP` o `extraccion_FG`, y se pide **JSON con esquema** (tool use / salida estructurada). Se valida contra el esquema; si falla, el tramo queda en `error` con el mensaje.
   - EMTP: `{modulo, objetivos:[{codigo, tipo, texto, aprendizajes_esperados:[{codigo, texto, criterios:[...]}]}], sugerencias:[...]}`.
   - FG: `{asignatura, nivel, unidad, objetivos:[{codigo, tipo: OA|OA_habilidad|OA_actitud, texto, indicadores:[...]}], actividades_sugeridas:[{titulo, resumen}]}`.
4. **Verificación anti-invención:** cada `texto` de OA o AE extraído se busca (normalizado: espacios, guiones, mayúsculas) en el texto fuente del tramo. Lo que no aparece se marca en rojo en la tabla como "no encontrado literalmente en el PDF".
5. La tabla editable permite corregir, agregar o borrar filas. Al aprobar, se escribe en `objetivo`/`aprendizaje_esperado`/... dentro de **una transacción** y el tramo pasa a `aprobado`. Reabrir un tramo aprobado que ya está en uso (en planes o EPPA) no borra filas: crea una nueva versión del programa.

### 6.2 Asistente EPPA
- **Referencia de UI:** el prototipo validado (`docs/referencia/prototipo-copiloto-eppa.html`). Se reutiliza su estructura: banda superior con pasos en "píldoras" (marcadas cuando están completas), tarjeta por sección con etiqueta, "para qué sirve" y pregunta orientadora, chips para opciones, botones de IA diferenciados por color, panel de respuesta, vista previa en la revisión y soporte de modo oscuro. Los colores pasan a azul marino y dorado.
- **Chips desde `catalogo_opcion`** (semillas tomadas del prototipo y del autochequeo):
  - D: las 8 estrategias del prototipo.
  - G, énfasis: responsabilidad, autonomía y desarrollo del pensamiento (las del autochequeo), más formación en valores, trabajo colaborativo y servicio a la comunidad (las del prototipo).
  - G, rasgos maristas: los 5 rasgos + solidaridad.
  - K: instrumentos (lista de cotejo, rúbrica, pauta de observación, de desarrollo, estructurada).
- **Guía rápida del estilo marista** en G (desplegable): cada rasgo con su referencia MEM, descripción y ejemplo para el aula, más los principios de fondo, tal como en el prototipo. Sale de `catalogo_opcion.detalle` y de `prompt_plantilla 'guia_marista'`, con ejemplos para el aula **por tipo** (EMTP/FG).
- Pantalla por sección: a la izquierda (arriba en el celular), la guía fija ("para qué sirve" y preguntas orientadoras, desde `prompt_plantilla seccion_X`); en el centro, el formulario; abajo, los botones de IA y el panel "copiar prompt" (con el cuadro para pegar la respuesta). Una barra de progreso muestra el orden A → F → B/C → H → I → D → J → K → G → E/L/M → Revisión, con navegación libre entre secciones.
- La EPPA se crea **desde un plan anual** del responsable: hereda la asignatura y el programa, y el docente elige el período y uno o más cursos del plan, todos del mismo nivel.
- En A, el responsable agrega codocentes o docentes PIE (buscador de usuarios con rol `profesor`). En la exportación, "NOMBRE PROFESOR" lista a todos, con el responsable primero.
- Autoguardado cada 5 s tras dejar de escribir, y al cambiar de sección. Cada guardado envía `version_edicion`; si el mismo responsable guardó antes desde otra pestaña o dispositivo, la app avisa y ofrece recargar o sobrescribir.
- La respuesta de la IA **nunca se escribe sola en el formulario**: el docente copia lo que quiera. Esto refleja el principio pedagógico.
- En F, el docente elige con casillas los OA/AE del plan anual (S5): primero los del período y, en una sección plegada, los de otros períodos del mismo plan (con aviso). El texto oficial viene de la BD y no se puede editar en la EPPA.
- En I, J y K: listas dinámicas (agregar, quitar, ordenar). Cada actividad tiene un selector "meta parcial", y cada evaluación, un selector "actividad".

### 6.3 Capa de IA

**Prompt por capas** (`services/prompts.py`), todas leídas desde `prompt_plantilla` activa:

1. `sistema_base`: rol, principio pedagógico y reglas:
   - No inventar OA, códigos, textos oficiales ni citas.
   - Citar artículos de la MEM o del Modelo **solo si aparecen en el texto del marco** entregado.
   - No forzar contenido religioso.
   - No pedir ni repetir nombres o datos de estudiantes.
   - Estilo: español de Chile, cercano y profesional, en texto plano sin markdown, con guiones para listas, máx. ~150 palabras (200 en la revisión de alineación). Es la regla del prototipo, que funcionó.
   - Respetar la `nota_alcance` de la asignatura/módulo: no marcar como desalineado lo que el acuerdo de alcance excluye.
2. `marco_marista`: el marco editable (hoy, el bloque MARCO MARISTA del prototipo).
3. `contexto_EMTP` o `contexto_FG`: perfil de estudiantes y ejemplos de cómo llevar los rasgos maristas al aula. El prototipo trae los ejemplos de Programación; para FG se redactan ejemplos genéricos y Macarena los ajusta.
4. `seccion_X`: qué hace la sección y criterios del autochequeo para esa sección.
5. `accion_ideas` (2–3 opciones distintas, cada una con su porqué) o `accion_revisar` (qué está bien, qué falta según el autochequeo, una pregunta para mejorar).
6. Ejemplos activos de `ejemplo_eppa` para esa sección y ese tipo (máx. 2).

Después de las capas van los **datos**: la EPPA hasta ahora (resumen estructurado), los textos oficiales de los OA/AE elegidos (desde la BD), los OA del período según el plan y el texto actual de la sección. En modo "copiar prompt" todo se une en **un solo texto** con dos partes marcadas, `INSTRUCCIONES` (capas 1–6) y `DATOS`, listo para pegar en Claude.

**Otros detalles de la capa de IA**
- **Interfaz** (`services/ia.py`): `armar_pedido(accion, contexto) -> Pedido(prompt, accion, esquema, prompt_versiones)`, `recibir_respuesta(pedido, texto) -> Respuesta(texto, datos, errores)` y, para adaptadores automáticos, `pedir(pedido) -> Respuesta(texto, tokens_entrada, tokens_salida, modelo)`. Adaptadores: `OpenAICompatAdapter` (Groq: `OPENAI_COMPAT_BASE_URL=https://api.groq.com/openai/v1`, key en `OPENAI_COMPAT_API_KEY`, solo en `.env`), `ManualAdapter` (copiar prompt) y `FalsoAdapter` (tests). El proveedor de cada acción está en `config` (`ia_proveedor_ayuda='groq'`, `ia_proveedor_extraccion='manual'`, `ia_proveedor_revision='manual'`) y el modelo de Groq en `config.ia_modelo` (se confirma con la doc de Groq al implementar).
- **Groq en la ayuda:** petición sin streaming con timeout de 30 s. Si falla (timeout, error, cuota agotada o sin key), el panel muestra un mensaje claro y el prompt listo para copiar a Claude; el borrador nunca se pierde.
- **Contador diario:** antes de llamar a Groq se compara `uso_ia` con `usuario.limite_ia_diario` o con el global (por defecto 40 llamadas/día). Al llegar al límite no se llama a Groq y se ofrece copiar el prompt. Incremento atómico (`INSERT ... ON DUPLICATE KEY UPDATE`). Protege la cuota gratis de la key.
- **Panel "copiar prompt"** (`static/js/copiar_prompt.js`): muestra el prompt en un cuadro de solo lectura con **Copiar** (portapapeles; si el navegador no lo permite, selecciona el texto) y **Abrir Claude** (`https://claude.ai/new`, en otra pestaña). Debajo, un cuadro "Pega aquí la respuesta de Claude" que se guarda por fetch (con CSRF) y se muestra junto a la sección, **sin modificar el formulario**.
- **Respuestas en JSON** (extracción y revisión de alineación): el prompt pide responder solo con JSON según un esquema. Al pegar, la app saca el JSON aunque venga dentro de un bloque ```json o con texto alrededor, lo valida contra el esquema y, si falla, muestra qué está mal para volver a pedirlo o corregirlo. Nada se guarda en tablas definitivas sin pasar la validación.
- **Registro:** cada respuesta (de Groq o pegada) crea una fila en `sugerencia_ia` con el proveedor (`groq` o `manual`), las versiones de cada capa usada (`prompt_versiones`) y el texto; las de Groq guardan además modelo y tokens.
- **Datos de estudiantes:** antes de enviar a Groq o de mostrar el prompt se aplica la detección de T28 (RUT, nombres), porque el texto sale hacia Groq o hacia la cuenta de Claude del docente.

### 6.4 Revisión de alineación y exportación
- La revisión envía la EPPA completa + los ítems del autochequeo activo. Devuelve una lista breve por eslabón (✓ / ⚠ + pregunta) y un puntaje orientativo por ítem, que se guarda en `revision_json`. Antes de llamar a la IA corren **chequeos deterministas** sin costo: secciones vacías, actividades sin meta parcial, metas parciales sin actividad, evaluaciones sin actividad, suma de horas de actividades ≠ duración y OA de otro período.
- "Cerrar" exige que no haya secciones obligatorias vacías y que se haya corrido al menos una revisión; no exige puntaje mínimo.
- La exportación de texto y la .docx salen de la **misma función** `armar_eppa_a_m(eppa_id)`, que garantiza el orden A–M.
- **Relleno del Word oficial** (`services/exportar.py`):
  1. Abre la plantilla configurada (zip) y parsea `word/document.xml` con lxml.
  2. Ubica los 13 cuadros por el **título que los precede** ("Datos", "B - Título", "Duración", ..., "Anexos Pedagógicos"), no por posición, para tolerar pequeños cambios en la plantilla.
  3. En cada cuadro reemplaza los párrafos de **ambas** copias (`wps:txbx` y `v:textbox`), conservando el estilo del primer párrafo. I, J y K van como lista numerada; F lista primero los OA y luego F.2.
  4. Recalcula el alto (`wp:extent cy`, `a:ext cy` y `style="height:..."` del VML) según la cantidad estimada de líneas, con un mínimo igual al alto original.
  5. Escribe un nuevo zip en memoria y lo entrega como `EPPA <numero> - <asignatura> - <período>.docx`.
- Si la plantilla no tiene los 13 títulos esperados, la subida se rechaza; si ocurre al exportar, se informa el error y se ofrece la vista de texto.

## 7. Decisiones (y por qué)

1. **Solo botones por sección, sin chat libre.** Calza con el prototipo validado, acota el costo y mantiene el principio de "no planifica por ti".
2. **La IA nunca rellena campos.** La autoría queda en el docente, y cualquier texto con apoyo de IA en la EPPA pasó por una decisión consciente de quien la firma.
3. **Los OA siempre vienen de la BD, nunca de la IA.** La IA solo puede *referirse* a OA que se le entregan; la extracción pasa por la verificación literal (6.1.4) y por revisión humana.
4. **Los PDF maristas no se envían a la IA.** Solo va el marco resumido con números de artículo, curado por el colegio. Evita costo y citas inventadas.
5. **Prompts en la BD con versión** (en vez de `config_marco` aparte), para que el colegio ajuste el tono sin desplegar y cada sugerencia sea trazable.
6. **I, J y K como filas enlazadas.** Permite chequeos de alineación deterministas y baratos antes de llamar a la IA.
7. **PyMySQL + SQL a mano + migraciones .sql.** Es el estilo de la autora y es fácil de auditar.
8. **Extracción por tramo (≤ 25 páginas) con copiar y pegar.** Sin cola de tareas ni esperas en el servidor: el tramo cabe en un mensaje de Claude y el JSON vuelve validado.
9. **Modo mixto (S9).** Costo cero: Groq gratis da respuestas inmediatas en la ayuda corta; la extracción y la revisión, que son largas (superan el tope de ~8.000 tokens por minuto del plan gratis de Groq) y donde más importa la calidad, van a Claude con la cuenta que el docente ya tiene, a cambio de un paso manual.

## 8. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| **Datos de estudiantes**: en "Aprendizaje de todos" el docente podría escribir nombres o diagnósticos (PIE), que además viajarían al proveedor de IA. | Aviso visible en el campo ("describe grupos o necesidades, no nombres"), instrucción en el prompt de no pedirlos ni repetirlos y detección simple de patrones (RUT, "el alumno X") con advertencia antes de enviar. La app no tiene tablas de estudiantes. |
| La IA inventa OA o citas maristas. | Decisiones 3 y 4 y regla en `sistema_base`. En la revisión, los códigos OA de la respuesta se cruzan contra la BD y se marcan si no existen. |
| Extracción mala por tablas complejas (los programas EMTP traen tablas AE/criterios). | Tramos chicos, verificación literal, tabla editable y aprobación humana obligatoria. Plan B: el admin agrega o pega filas a mano en la misma tabla. |
| Costo y cuota de la IA. | Groq gratis + cuenta de Claude del docente: costo cero (S9). Contador diario por usuario para no agotar la cuota de la key; al agotarse, respaldo con copiar prompt. |
| Datos enviados a Groq. | Solo el texto de la sección y los OA (sin datos de estudiantes, T28). Revisar la política de datos de Groq antes de sumar colegas. |
| La respuesta pegada no es el JSON esperado (otra cosa, cortada o con otro formato). | Extracción tolerante del JSON, validación contra el esquema con errores claros y posibilidad de pegar de nuevo; nada llega a tablas definitivas sin validar. El prompt incluye el esquema y un ejemplo. |
| "Copiar" no funciona en algunos navegadores (el portapapeles exige HTTPS). | En el VPS hay HTTPS; si falla, el botón selecciona el texto para copiarlo con Ctrl+C o el menú del celular. |
| Mezclar programas antiguos con vigentes. | `programa.vigente` + versión; el plan anual y la EPPA guardan `programa_id`; el selector de OA solo muestra el programa del plan. |
| Plantilla oficial con cuadros de alto fijo: el texto largo puede cortarse o los cuadros pueden superponerse. | Recálculo del alto (6.4), prueba con las EPPA reales más largas (EPPA 03 PBD) y revisión visual en Word y LibreOffice como criterio de aceptación. Si el colegio cambia la plantilla, la subida la valida. |
| El responsable edita la misma EPPA en dos pestañas o dispositivos. | Bloqueo optimista con `version_edicion` y aviso. Los codocentes no editan. |
| Un codocente queda con acceso a una EPPA después de dejar el curso. | Solo el responsable gestiona a los docentes; el admin puede desactivar usuarios. |
| Reabrir tramos aprobados rompe planes y EPPA existentes. | No se borran objetivos en uso; los cambios crean una nueva versión. |
| Prompt injection desde el texto del PDF. | El texto del PDF va como dato delimitado en la parte `DATOS`; la respuesta pegada se valida con esquema JSON y pasa por la verificación literal; la extracción solo la hace el admin. |
| Migraciones sobre la BD real. | Solo migraciones aditivas en el MVP; respaldo `mysqldump` antes de migrar en el VPS (guardrail de la skill). |

## 9. Criterios de aceptación

**Autenticación y roles**
1. Un usuario inactivo o con contraseña incorrecta no puede entrar; tras 5 intentos fallidos en 15 min, el login se bloquea temporalmente para esa cuenta (cuenta igual si se alterna correo y nombre de usuario).
2. Cada ruta de la tabla 5 responde 302 a login sin sesión, y 403 o 404 con un rol sin permiso (hay un test parametrizado que recorre la tabla).
3. Un profesor no puede ver, editar, exportar ni pedir IA sobre una EPPA donde no es docente, ni sobre el plan de otro profesor (404).
4. Todo POST sin token CSRF válido es rechazado (400).

**Programas**
5. El admin sube un PDF, que se guarda con versión, tipo, SHA-256 y número de páginas; subir el mismo PDF dos veces muestra un aviso.
6. Se puede crear un tramo de ≤ 25 páginas y ver su texto antes de extraer.
7. La extracción de un tramo de `programa_programación.pdf` (prompt copiado a Claude y JSON pegado) produce OA con sus AE y criterios en la tabla editable; la de un tramo de `programa_pensamiento_comp_3°_4°.pdf`, OA, OA de habilidades (ej. "OA g") y actitudes.
8. Los textos extraídos que no aparecen literalmente en el PDF se marcan.
9. Nada extraído aparece en planes ni en EPPA hasta que el tramo se aprueba; la aprobación es transaccional.
10. Solo un programa queda vigente por asignatura/módulo; el selector de OA nunca mezcla versiones.

**Plan anual**
11. Un profesor crea un plan para una asignatura con programa aprobado y asigna OA/AE a los períodos 1–4. Puede reproducir el plan anual 2026 de PBD 3° (OA1 con 3 competencias distribuidas).

**Asistente EPPA**
12. Un profesor crea una EPPA **desde su plan anual** (no hay otra forma de crearla), con uno o más cursos del mismo nivel. Recorre las secciones en el orden A → F → B/C → H → I → D → J → K → G → E/L/M y puede saltar entre ellas.
13. El borrador sobrevive a cerrar el navegador y a entrar desde otro dispositivo (está en la BD).
14. En F solo aparecen OA/AE del plan anual: primero los del período; elegir uno de otro período muestra el aviso y lo marca `fuera_de_periodo`. Un OA que no está en el plan no se puede agregar.
14b. El responsable agrega un codocente y un docente PIE: ambos ven la EPPA en su lista y la leen, pero no pueden guardar cambios. Solo el responsable la edita, pide ayuda a la IA, la cierra, la reabre y gestiona docentes.
14c. Si el responsable guarda la misma EPPA desde dos pestañas a partir de la misma versión, la segunda recibe el aviso de conflicto y no sobrescribe sin confirmar.
15. "Dame ideas" devuelve 2–3 opciones y "Revisa lo que escribí" retroalimentación, desde Groq, en un panel junto a la sección que nunca modifica el formulario. Si Groq falla o se llega al límite diario, el panel muestra el prompt con Copiar y Abrir Claude.
15b. Al llegar al límite diario no se llama a Groq.
16. Cada respuesta queda en `sugerencia_ia` con el proveedor y las versiones de prompt usadas (y modelo y tokens si es de Groq).
17. Una respuesta pegada que no es el JSON esperado (extracción o revisión) se rechaza con un mensaje que dice qué falta, y no se guarda nada en tablas definitivas.
18. Cambiar `config.ia_proveedor` a otro adaptador (el falso, en los tests) no requiere tocar código fuera de `services/`.

**Revisión, cierre y exportación**
19. La revisión muestra primero los chequeos deterministas y luego, al pegar el JSON de Claude, la lista por eslabón y por ítem del autochequeo; queda guardada.
20. No se puede cerrar una EPPA con secciones obligatorias vacías o sin revisión.
21. "Copiar EPPA" copia el texto con las secciones A–M en orden y con los textos oficiales de los OA.
22. El .docx descargado es `FORMATO EPPA-2026.docx` relleno: los 13 cuadros tienen su contenido en las dos copias (DrawingML y VML), "NOMBRE PROFESOR" incluye a todos los docentes y "CURSO" a todos los cursos. Abre sin errores en Word y LibreOffice, y con el contenido de EPPA 03 PBD ningún texto queda cortado.
22b. Subir como plantilla un Word sin los 13 títulos esperados se rechaza con un mensaje claro.

**Configuración**
23. El admin crea una nueva versión del marco marista, la activa, y la siguiente sugerencia usa esa versión (se ve en `sugerencia_ia`).
24. Ninguna clave de API aparece en el código, en las plantillas ni en las respuestas al navegador (test que busca la clave en el HTML/JS servido).

**Calidad**
25. `pytest` pasa contra la BD de test `copiloto_test`, sin llamadas reales a la IA (adaptador falso).
26. La interfaz se puede usar a 375 px de ancho (las secciones, los botones de IA y las listas de J/K funcionan sin scroll horizontal).

**Piloto (S7)**
27. Tres docentes (Macarena, 1 EMTP y 1 FG) completan y exportan una EPPA real cada uno.
