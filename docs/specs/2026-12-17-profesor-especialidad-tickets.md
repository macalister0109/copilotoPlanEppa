# Tickets · Profesores por especialidad

Spec: `2026-12-17-profesor-especialidad.md`. Criterios numerados como en la spec (C1 a C13).

- [x] **P01 – Migración 023 y consultas base** · C1 · depende de: —
  - `023_profesor_especialidad.sql`: tabla `usuario_especialidad`, columna `especialidad.clase`, FG marcada y
    PIE creada.
  - En `app/especialidades.py`:
    - `especialidades_de(usuario_id)`;
    - `asignar(cur, usuario_id, ids)`, que reemplaza las especialidades del usuario;
    - `filtro_vista(usuario)` → `None` (ver todo) o un conjunto de `especialidad_id`, según el rol, las
      especialidades del usuario y la sesión del admin.
- [x] **P02 – Especialidades en la ficha del usuario** · C2 · depende de: P01
  - Casillas al crear y editar, validación de ids y especialidades guardadas en la misma transacción.
  - Las especialidades se muestran en el listado.
- [x] **P03 – Columna `especialidades` en el CSV** · C3 · depende de: P01
  - Columna opcional con los nombres separados por `|`, sin distinguir mayúsculas ni tildes.
  - Un nombre desconocido marca error en la fila.
  - La ayuda de la importación menciona la columna.
- [x] **P04 – «Nuevo plan anual» filtrado** · C4–C9 · depende de: P01
  - `asignaturas_disponibles(especialidades)` y `cursos_del_anio(anio, especialidades)`. Quien tiene FG ve
    todos los cursos.
  - Aviso para el profesor sin especialidad.
  - `validar_nuevo` rechaza la asignatura o el curso fuera del filtro.
  - Los planes existentes no cambian.
- [x] **P05 – «Ver como» del admin** · C11, C12 · depende de: P04
  - `POST /admin/vista` guarda `especialidad_id` en la sesión (solo admin, con CSRF).
  - Selector en la barra superior con «Admin (todo)» y las especialidades activas, accesible y sin JS (botón
    «Cambiar»).
  - `filtro_vista` usa la sesión.
- [x] **P06 – Búsqueda de codocentes y PIE filtrada** · C10, C12 · depende de: P01, P05
  - `buscar` y `buscar_profesor_disponible` filtran por la especialidad de la asignatura de la EPPA más PIE.
  - El admin ve a todos, salvo que use «Ver como».
- [x] **P07 – Review, bitácora y pasos de despliegue** · C13 · depende de: P01–P06
  - La suite completa en verde y la revisión contra los criterios.
  - En `docs/despliegue.md`, el paso posterior al despliegue: revisar que cada curso tenga especialidad y
    asignar especialidades a los profesores.
