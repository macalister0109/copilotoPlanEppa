-- 022_horas_decimales.sql · horas con decimales (2026-12-16), ticket D01.
-- La duración de la EPPA (sección C) y las horas de cada actividad (sección J) aceptan hasta 2 decimales,
-- como las horas de cada fase. Las horas enteras ya guardadas se conservan (12 pasa a 12.00).
ALTER TABLE eppa MODIFY duracion_horas DECIMAL(5,2) NULL;
ALTER TABLE eppa_actividad MODIFY horas DECIMAL(5,2) NULL;
