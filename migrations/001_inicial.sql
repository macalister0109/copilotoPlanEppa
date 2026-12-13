-- 001_inicial.sql · esquema inicial del Copiloto EPPA (spec 2026-12-12, sección 4)
-- MariaDB 10.6+ / utf8mb4. Generado desde la spec; los cambios posteriores van en migraciones nuevas.


CREATE TABLE rol (
  id TINYINT UNSIGNED PRIMARY KEY,
  codigo VARCHAR(30) NOT NULL UNIQUE          -- profesor, jefe_especialidad, utp, admin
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
  especialidad_id INT UNSIGNED NULL,          -- alcance del jefe_especialidad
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

CREATE TABLE catalogo_opcion (                -- chips de selección, editables por UTP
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
