# Aviso de horas de la fase en la duración de la EPPA

## Objetivo
Que la docente, al escribir la duración de una EPPA (sección B/C), vea cuántas horas le quedan en la fase
de esa EPPA, sin tener que ir a «Mis EPPA» y hacer la resta.

## Alcance
**Incluye**
- Bajo «Duración (horas pedagógicas)», un aviso con las horas de la fase (el período de la EPPA = HF1 a HF4
  de la asignatura), lo que suman las **otras** EPPA del mismo plan anual y período, y lo que le queda a esta:
  > Fase 1: 44,57 h. Tus otras EPPA de esta fase suman 20 h: a esta le quedan hasta 24,57 h.
- Una segunda línea que reacciona a lo escrito, con el mismo margen de ±2 h de «Mis EPPA»:
  - «Con 12 h, quedarían 12,57 h por planificar en la fase.»
  - «Con 24 h, cubres la fase.»
  - «Con 30 h, te pasarías 5,43 h de la fase.»
- Se recalcula **mientras escribes** (JavaScript en un archivo estático). Sin JavaScript, la segunda línea
  sale calculada con la duración guardada.
- Casos especiales:
  - Sin HF para esa fase: «El admin aún no define las horas de la fase 1 de esta asignatura.»
  - Las otras EPPA ya cubren o pasan la fase: «Tus otras EPPA de esta fase ya suman 46 h de 44,57 h.»
  - EPPA sin duración en la fase: no suman (igual que en «Mis EPPA»).
- Codocentes: se cuenta el plan anual de la EPPA (el de la responsable), así el aviso es el mismo para todos.

**No incluye**
- Bloquear o validar la duración según la fase: es solo un aviso.
- Cambios en «Mis EPPA».

## Modelo de datos
Sin migración. Lee `eppa` (plan_anual_id, periodo, duracion_horas) y `asignatura_modulo` (horas_fase1–4).

## Rutas y permisos
Sin rutas nuevas: el aviso se arma en la vista de la sección B/C (`/eppa/<id>/bc`), con los permisos que ya tiene.

## Decisiones
- **Horas para esta EPPA** (decisión de Macarena): se descuentan las otras EPPA de la fase, para que el número
  sirva directo para elegir la duración.
- **Mientras escribes** (decisión de Macarena): el servidor entrega HF y la suma de las otras EPPA en atributos
  `data-`; el script solo resta. La lógica de estados (±2 h) es la misma de `fases.estado`.
- El aviso va con `aria-live="polite"` y unido al campo con `aria-describedby`, para lectores de pantalla.

## Riesgos
- Que el script y el servidor calculen distinto: el texto inicial lo arma el servidor y los tests lo fijan;
  el script replica las mismas frases.
- Ninguno sobre datos: solo lectura.

## Criterios de aceptación
1. En B/C de una EPPA del período 1, con HF1 = 44,57 y otras EPPA del período que suman 20 h, se lee
   «Fase 1: 44,57 h. Tus otras EPPA de esta fase suman 20 h: a esta le quedan hasta 24,57 h.».
2. Con la duración guardada, la segunda línea dice «quedarían …», «cubres la fase» o «te pasarías …» según ±2 h.
3. No cuentan las EPPA de otros períodos ni de otros planes; las sin duración no suman.
4. Sin HF: el aviso lo dice. Sin otras EPPA: «Es la primera EPPA de esta fase: le quedan hasta 44,57 h.».
5. Al escribir en el campo, la segunda línea cambia sin guardar (script estático, sin inline).
6. Un codocente ve el mismo aviso.
7. La página pasa el chequeo de accesibilidad.

## Tickets
- **A01** – `fases.para_eppa(eppa)`: HF, suma de las otras EPPA y textos · CA 1–4, 6 · —
- **A02** – Aviso en la sección B/C con `aria-live` y datos para el script · CA 1, 2, 7 · A01
- **A03** – Script que recalcula mientras escribes · CA 5 · A02

## Estado
Spec aprobada el 2026-12-16. A01 a A03 hechos con TDD:
- A01: `fases.linea` y `fases.para_eppa` en `app/eppa/fases.py` · `tests/test_a01_horas_para_eppa.py`.
- A02: aviso bajo «Duración» en `eppa/seccion.html` (solo en B/C), con `aria-describedby` y `aria-live` ·
  `tests/test_a02_aviso_bc.py`.
- A03: `app/static/js/eppa_fase.js`; el test lo ejecuta con Node y compara sus frases con `fases.linea`
  (se omite si no hay Node) · `tests/test_a03_script_fase.py`.
