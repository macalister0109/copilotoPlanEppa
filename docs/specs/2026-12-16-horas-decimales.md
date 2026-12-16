# Horas con decimales en la duración y en las actividades

## Objetivo
Que la duración de la EPPA (sección C) y las horas de cada actividad (sección J) acepten decimales, como las
horas de cada fase (HF) de la planilla del colegio: 12, 12,5 o 12,75.

## Alcance
**Incluye**
- Duración (B/C) y horas de cada actividad (J): número mayor que 0 y hasta 200, con **hasta 2 decimales**,
  escrito con coma o punto («12,5» o «12.5»). Más de 2 decimales, 0, negativos o texto muestran un error:
  - «Revisa la duración: un número mayor que 0 y hasta 200, con hasta 2 decimales (ej.: 12 o 12,5).»
  - «Actividad 2: revisa las horas (un número mayor que 0 y hasta 200, con hasta 2 decimales).»
- Las horas se muestran siempre con coma y sin ceros de más («12,5», no «12.50»; «12», no «12.00»): en los
  formularios, el resumen de J, los chequeos, el avance por fase de «Mis EPPA», el aviso de la fase (y su
  script), los prompts de IA y las exportaciones (texto, Word y EPA).
- Las sumas (actividades frente a duración; EPPA de una fase frente a la HF) usan los decimales.
- La ayuda del campo pasa a «Ej.: 12 o 12,5». El teclado del celular ofrece decimales (`inputmode="decimal"`).

**No incluye**
- Horas anuales de la asignatura (admin): siguen enteras.
- Minutos u otras unidades: siguen siendo horas pedagógicas.

## Modelo de datos
Migración `022_horas_decimales.sql`:
```sql
ALTER TABLE eppa MODIFY duracion_horas DECIMAL(5,2) NULL;
ALTER TABLE eppa_actividad MODIFY horas DECIMAL(5,2) NULL;
```
Las horas enteras ya guardadas se convierten sin pérdida (12 → 12.00). No borra datos.

## Rutas y permisos
Sin cambios.

## Decisiones
- **Hasta 2 decimales, también en J** (decisión de Macarena): igual que las HF, y así el chequeo «las
  actividades suman X h y la duración es Y h» puede cuadrar con una duración decimal.
- Más de 2 decimales da error en vez de redondear: la docente ve qué se guardará.
- Un solo módulo para leer y mostrar horas (`app/horas.py`, con un filtro Jinja `horas`), para que todas las
  pantallas y exportaciones muestren lo mismo.

## Riesgos
- Migración sobre datos reales: es solo ampliar el tipo (sin pérdida), pero se respalda antes, como siempre.
- Algún lugar que siga mostrando «12.50»: los tests revisan cada pantalla y exportación con 12,5.

## Criterios de aceptación
1. La migración 022 cambia las dos columnas a `DECIMAL(5,2)` y conserva los valores existentes.
2. B/C guarda «12,5», «12.5» y «12»; rechaza «0», «-3», «12,555», «abc» y «201» con el mensaje de arriba.
3. J guarda horas «1,5» por actividad con las mismas reglas y mensaje por actividad.
4. Con duración 12,5 y actividades 4,5 + 8, no hay aviso de diferencia; con 4 + 8, el aviso dice
   «Las actividades suman 12 h y la duración (C) es de 12,5 h.».
5. Se muestra «12,5» (nunca «12.50») en el formulario de C, el resumen de J, «Mis EPPA», el aviso de la fase,
   los prompts de IA y las exportaciones de texto, Word y EPA.
6. El aviso de la fase y su script aceptan «12,5» al escribir: «Con 12,5 h, quedarían … h».
7. Las páginas pasan el chequeo de accesibilidad.

## Tickets
- **D01** – Migración 022 y `app/horas.py` (leer y mostrar, filtro Jinja) · CA 1 · —
- **D02** – Duración (B/C) con decimales: validación, formulario, aviso de la fase y script · CA 2, 6, 7 · D01
- **D03** – Horas de actividades (J) con decimales y chequeo actividades frente a duración · CA 3, 4 · D01
- **D04** – Mostrar con coma en «Mis EPPA», prompts de IA y exportaciones · CA 5 · D01

## Estado
Spec aprobada el 2026-12-16. D01 a D04 hechos con TDD:
- D01: `migrations/022_horas_decimales.sql`, `app/horas.py` (`leer`, `texto`) y filtro Jinja `horas` ·
  `tests/test_d01_horas_decimales.py`.
- D02: campo de tipo `horas` en B/C, `fases` con decimales, aviso y `eppa_fase.js` con coma o punto ·
  `tests/test_d02_duracion_decimal.py`.
- D03: horas de J con `horas.leer`, resumen «Suman … h» y chequeo con coma · `tests/test_d03_actividades_decimales.py`.
- D04: prompts (`ayuda_ia.datos`), exportación de texto/Word (`exportar`) y EPA (`exportar_epa`) con coma ·
  `tests/test_d04_mostrar_horas.py`.
- Nota: las secciones responden 200 (no 422) cuando hay errores de validación, como antes.
