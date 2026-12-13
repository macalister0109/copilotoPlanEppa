-- 012_registro_ia.sql · registro de respuestas y contador diario de la IA (T11).
-- La sección del asistente es un slug de hasta 10 letras ('bc', 'elm', 'revision'), no una letra.
ALTER TABLE sugerencia_ia MODIFY seccion VARCHAR(10) NULL;
-- Límite diario global de consultas automáticas (Groq) por docente; usuario.limite_ia_diario lo reemplaza.
INSERT IGNORE INTO config (clave, valor) VALUES ('ia_limite_diario_default', '40');
