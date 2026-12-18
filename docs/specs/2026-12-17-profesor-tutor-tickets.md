# Tickets · Profesor tutor

Spec: `2026-12-17-profesor-tutor.md`. Criterios numerados como en la spec (C1 a C10).

- [x] **U01 – Migración 024 y casilla «Orientación» en asignaturas** · C1, C2 · depende de: —
  - `024_profesor_tutor.sql`: `curso.tutor_id` y `asignatura_modulo.orientacion`.
  - Casilla en el formulario de asignaturas (crear y editar). El listado muestra «Orientación».
- [x] **U02 – «Tutor de» en la ficha del usuario** · C3, C4 · depende de: U01
  - Casillas con los cursos del año actual y de los siguientes, más los que ya tutora.
  - Validación: ids válidos, y un curso que ya tiene otro tutor da error con su nombre.
  - Se guarda en la misma transacción que el resto de la ficha.
  - El tutor se muestra en Catálogos → Cursos y en el listado de usuarios.
- [x] **U03 – Orientación en «Nuevo plan anual»** · C5–C9 · depende de: U01, U02
  - El filtro suma las tutorías del año del plan.
  - Las asignaturas de Orientación salen solo por tutoría (nunca por especialidad), salvo para el admin sin
    «Ver como».
  - Los cursos tutorados se suman a la lista de cursos.
  - Con Orientación, solo se aceptan cursos tutorados de ese nivel.
  - El aviso de «sin especialidad» no aparece si el profesor tutora algún curso ese año.
- [x] **U04 – Review, despliegue y bitácora** · C10 · depende de: U01–U03
  - La suite completa en verde y la revisión contra los criterios.
  - En `docs/despliegue.md`, los pasos posteriores a la migración 024: marcar Orientación, cargar el programa
    y asignar los tutores.
