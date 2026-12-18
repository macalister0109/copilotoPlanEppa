-- 028_instrumento_oa.sql · cada fila del instrumento indica su OA (2026-12-18), ticket W03.
-- Nueva versión de instrumento_base: pide el código del OA que evalúa cada criterio, indicador o ítem,
-- para armar la tabla de especificaciones. La v1 queda guardada sin cambios.
-- Ojo con el runner: ninguna línea de los textos puede terminar en punto y coma
-- ni contener dos guiones seguidos entre espacios.
UPDATE prompt_plantilla SET activa = FALSE WHERE clave = 'instrumento_base';

INSERT INTO prompt_plantilla (clave, version, activa, nota, texto)
SELECT 'instrumento_base', COALESCE(MAX(version), 0) + 1, TRUE, 'W03: OA por criterio, indicador o ítem',
'Tarea: crear el instrumento de evaluación de una evaluación de esta EPPA (ver «Evaluación a instrumentar» en los DATOS).
El instrumento evalúa exactamente lo que dice «Qué evalúa», al servicio de la meta de aprendizaje y de los OA y AE de los DATOS, con lenguaje claro para estudiantes de enseñanza media.
Cada criterio, indicador o ítem indica en «oa» el código del OA que evalúa, tal como aparece en los DATOS (por ejemplo «OA 3»). Usa solo OA de los DATOS y reparte el instrumento entre ellos: ninguno debe quedar sin evaluar ni concentrar casi todo el puntaje.
Respeta el acuerdo de alcance: no incluyas contenidos que excluye. No agregues contenidos que no estén en los OA, los contenidos declarativos, la meta o las actividades.
No incluyas nombres ni datos de estudiantes.
Los puntajes son números mayores que cero, enteros o con medio punto.'
FROM prompt_plantilla WHERE clave = 'instrumento_base';
