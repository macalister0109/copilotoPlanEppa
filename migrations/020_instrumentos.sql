-- 020_instrumentos.sql · instrumentos de evaluación (2026-12-15), ticket I01.
-- Un instrumento por evaluación de K (rúbrica, rúbrica de presentaciones, pauta de cotejo, escala de
-- apreciación o prueba escrita), con su contenido en JSON y el % de exigencia para la escala de notas.
-- La acción de IA «instrumento» usa su propio proveedor (ia_proveedor_instrumento, por defecto manual).
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.
CREATE TABLE eppa_instrumento (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  evaluacion_id INT UNSIGNED NOT NULL UNIQUE,
  tipo ENUM('rubrica','rubrica_presentacion','pauta_cotejo','escala_apreciacion','prueba') NOT NULL,
  titulo VARCHAR(200) NOT NULL,
  contenido JSON NOT NULL,
  exigencia TINYINT UNSIGNED NOT NULL DEFAULT 60,
  actualizado_por INT UNSIGNED NULL,
  actualizado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (evaluacion_id) REFERENCES eppa_evaluacion(id) ON DELETE CASCADE,
  FOREIGN KEY (actualizado_por) REFERENCES usuario(id) ON DELETE SET NULL
);

ALTER TABLE sugerencia_ia
  MODIFY accion ENUM('ideas','revisar','alineacion','extraccion','instrumento') NOT NULL;

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto) VALUES
('instrumento_base', 1, TRUE, 'I01: instrumentos de evaluación',
'Tarea: crear el instrumento de evaluación de una evaluación de esta EPPA (ver «Evaluación a instrumentar» en los DATOS).
El instrumento evalúa exactamente lo que dice «Qué evalúa», al servicio de la meta de aprendizaje y de los OA y AE de los DATOS, con lenguaje claro para estudiantes de enseñanza media.
Respeta el acuerdo de alcance: no incluyas contenidos que excluye. No agregues contenidos que no estén en los OA, los contenidos declarativos, la meta o las actividades.
No incluyas nombres ni datos de estudiantes.
Los puntajes son números mayores que cero, enteros o con medio punto.'),
('instrumento_rubrica', 1, TRUE, 'I01',
'Rúbrica analítica: entre 4 y 6 criterios, cada uno con un descriptor por nivel de desempeño. Usa 4 niveles, de mayor a menor: Logrado (4 puntos), Mayormente logrado (3), Parcialmente logrado (2) y Por lograr (1), salvo que «Qué evalúa» pida otra cosa.
Cada descriptor es observable y describe la calidad del desempeño en ese nivel. No repitas el mismo texto cambiando solo un adverbio.'),
('instrumento_rubrica_presentacion', 1, TRUE, 'I01',
'Rúbrica de presentación oral: entre 4 y 6 criterios propios de una exposición (dominio del tema, claridad y organización, uso del lenguaje técnico, apoyo visual, manejo del tiempo y de las preguntas, y trabajo en equipo si es grupal), adaptados a lo que se presenta en esta evaluación.
Usa 4 niveles, de mayor a menor: Logrado (4 puntos), Mayormente logrado (3), Parcialmente logrado (2) y Por lograr (1). Cada descriptor es observable.'),
('instrumento_pauta_cotejo', 1, TRUE, 'I01',
'Pauta de cotejo: entre 6 y 12 indicadores observables, cada uno redactado como una conducta o una característica del producto que se marca Sí o No (por ejemplo: «El diagrama de flujo tiene un único inicio y un único fin»). Cada indicador vale 1 o 2 puntos según su importancia.'),
('instrumento_escala_apreciacion', 1, TRUE, 'I01',
'Escala de apreciación: entre 6 y 12 indicadores observables y una escala de 4 niveles de frecuencia o calidad, de mayor a menor (por ejemplo: Siempre 3, Generalmente 2, A veces 1, Nunca 0, aunque el nivel más bajo puede valer 0).'),
('instrumento_prueba', 1, TRUE, 'I01',
'Prueba escrita: entre 10 y 20 ítems, con los tipos que mejor sirvan a «Qué evalúa»: seleccion_multiple (4 opciones, una correcta, distractores plausibles), verdadero_falso, completacion y desarrollo.
Cada ítem indica el indicador que evalúa, su respuesta correcta y su puntaje.
En completación, marca cada espacio en blanco con ____ (cuatro guiones bajos) dentro del enunciado y entrega una respuesta por espacio, en el mismo orden.
En verdadero o falso, la respuesta es Verdadero o Falso. En desarrollo, las respuestas son los elementos que debe tener una respuesta completa.
Las instrucciones dicen el tiempo estimado y cómo responder.');
