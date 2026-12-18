# Profesores por especialidad: cada docente ve solo sus módulos y cursos

## Objetivo
Asignar a cada profesor una o más especialidades. Así, en «Nuevo plan anual», ve solo las asignaturas y los
cursos que le corresponden, no los de colegas de otras especialidades. Al buscar codocentes, ve a los profesores de
su especialidad y a los PIE.

## Alcance
**Incluye**
- **Asignación por el admin:**
  - En la ficha del usuario (crear y editar), casillas con las especialidades activas. Un profesor puede tener
    una o varias.
  - En la importación por CSV, una columna opcional `especialidades` con los nombres separados por `|`, por
    ejemplo `Programación|Formación General`.
  - En el listado de usuarios se ven las especialidades de cada uno.
- **Nueva especialidad «PIE»**, que crea la migración. Se asigna a los docentes PIE.
- **«Nuevo plan anual»:**
  - Asignaturas: solo las de las especialidades del profesor, y que además tengan un programa vigente, como hoy.
  - Cursos: solo los del año que pertenecen a sus especialidades. Quien tiene «Formación General» ve todos los
    cursos del año.
  - Sin especialidad asignada: no ve asignaturas ni cursos, sino el aviso «Aún no tienes una especialidad
    asignada: pídesela al administrador».
  - Al guardar, el servidor rechaza una asignatura o un curso fuera de lo permitido, aunque se manipule el
    formulario.
- **El admin ve todo, con un selector «Ver como»:**
  - Por defecto, el admin ve todas las asignaturas y los cursos, y en la búsqueda de codocentes a todos los
    profesores, como hoy.
  - En la barra superior tiene un selector «Ver como: Admin (todo) / Profesor de Programación / Profesor de
    Formación General / …», con las especialidades activas. Al elegir una, «Nuevo plan anual» y la búsqueda de
    codocentes se filtran como para un profesor de esa especialidad. Esto le sirve para probar sin mezclar todo.
  - La elección se guarda en la sesión y se mantiene hasta volver a «Admin (todo)» o cerrar la sesión.
  - Solo cambia lo que ve en esas dos pantallas: no le quita permisos de admin, no cambia sus especialidades y
    no se registra en ninguna tabla.
- **Buscar codocentes y PIE en una EPPA:** salen solo los profesores activos que comparten una especialidad con la
  asignatura de la EPPA, más los que tienen la especialidad «PIE». Agregar a alguien fuera de esa lista se
  rechaza.

**No incluye**
- Ocultar planes anuales o EPPA ya creados: si a un profesor le cambian la especialidad, sigue viendo y editando
  lo suyo.
- Filtrar «Programas de estudio» y las pantallas de administración. El admin ve todo.
- Filtrar las EPPA: su asignatura y sus cursos vienen del plan anual, así que ya quedan filtrados.
- Un rol de jefe de especialidad. Se quitó en S8.

## Modelo de datos
Migración `023_profesor_especialidad.sql`:
```sql
CREATE TABLE usuario_especialidad (
  usuario_id INT UNSIGNED NOT NULL,
  especialidad_id INT UNSIGNED NOT NULL,
  PRIMARY KEY (usuario_id, especialidad_id),
  FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  FOREIGN KEY (especialidad_id) REFERENCES especialidad(id)
);

-- Cómo se comporta cada especialidad, sin depender de su nombre, que el admin puede cambiar.
ALTER TABLE especialidad
  ADD COLUMN clase ENUM('especialidad', 'formacion_general', 'pie') NOT NULL DEFAULT 'especialidad';

UPDATE especialidad SET clase = 'formacion_general' WHERE nombre = 'Formación General';
INSERT IGNORE INTO especialidad (nombre, clase) VALUES ('PIE', 'pie');
UPDATE especialidad SET clase = 'pie' WHERE nombre = 'PIE';
```
La migración no asigna especialidades a nadie. Tras desplegar, el admin debe asignarlas antes de que los
profesores creen planes nuevos.

## Rutas y permisos
| Ruta | Cambio | Quién |
|---|---|---|
| `POST /admin/vista` (campos `especialidad_id`, vacío = todo, y `volver`) | guarda «Ver como» en la sesión y vuelve a la página anterior | admin; 403 para otros |
| `GET/POST /admin/usuarios/nuevo` y `/admin/usuarios/<id>` | casillas `especialidades` | admin |
| `POST /admin/usuarios/importar` | columna opcional `especialidades` | admin |
| `GET /planes/nuevo`, `POST /planes/nuevo` | asignaturas y cursos filtrados; validación en el servidor | profesor |
| `GET /eppa/<id>/docentes?q=`, `POST …/agregar` | búsqueda filtrada; validación al agregar | responsable |

## Decisiones
- **Varias especialidades por profesor** (Macarena, 2026-12-17), para quien enseña en más de una.
- **Cursos de sus especialidades, de cualquier nivel** (Macarena). No se filtra por el nivel de la asignatura.
- **Formación General ve todos los cursos**, porque esos profesores hacen clases en cursos de todas las
  especialidades. Las asignaturas sí se filtran: solo ven las FG.
- **Sin especialidad, no ve nada y recibe un aviso** (Macarena). Es más estricto desde el primer día.
- **PIE como especialidad** con `clase = 'pie'`. Siempre aparecen en la búsqueda de codocentes.
- **`especialidad.clase` en vez del nombre:** si el admin renombra «Formación General», el comportamiento se mantiene.
- **El admin ve todo, pero puede filtrar** (Macarena): es quien prueba la app. El selector «Ver como» le permite
  verla como un profesor de una especialidad sin tener que asignarse especialidades. Las especialidades que
  tenga asignadas no cambian lo que ve como admin.
- **Cursos sin especialidad**, con `curso.especialidad_id` NULL: solo los ven los profesores de Formación General.

## Riesgos
- **Profesores sin especialidad tras desplegar:** nadie podrá crear planes anuales nuevos hasta que el admin
  asigne las especialidades. Hay que asignarlas el mismo día del despliegue, por la ficha o con el CSV.
- **Cursos sin especialidad cargada:** los profesores EMTP no los verán. Antes de desplegar, hay que revisar en
  Catálogos → Cursos que cada curso del año tenga su especialidad.
- **Sin migración destructiva:** solo crea una tabla, agrega una columna con valor por defecto e inserta una
  fila con `INSERT IGNORE`.
- **Sin datos de estudiantes involucrados.**

## Criterios de aceptación
1. La migración 023 crea `usuario_especialidad`, agrega `especialidad.clase`, marca «Formación General» como
   `formacion_general` y crea «PIE» con `clase = 'pie'`. Se puede correr dos veces sin errores.
2. El admin marca una o varias especialidades al crear o editar un usuario. Se guardan, se ven al volver a
   abrir la ficha y se muestran en el listado. Si se envía una especialidad inexistente, el formulario muestra
   un error.
3. El CSV con la columna `especialidades` (`A|B`) asigna esas especialidades. Un nombre desconocido marca la
   fila con el error «especialidad desconocida: X» y la fila no se importa. Un CSV sin esa columna se importa
   como hoy.
4. En «Nuevo plan anual», un profesor de Programación ve solo las asignaturas de Programación con un programa
   vigente, y solo los cursos del año de la especialidad Programación.
5. Un profesor con Programación y Construcciones metálicas ve las asignaturas y los cursos de las dos.
6. Un profesor de Formación General ve solo las asignaturas de FG, pero todos los cursos del año, incluidos
   los que no tienen especialidad.
7. Un profesor sin especialidades ve el aviso «Aún no tienes una especialidad asignada…» y no ve asignaturas
   ni cursos.
8. Un POST a `/planes/nuevo` con una asignatura o un curso de otra especialidad se rechaza con un mensaje y no
   crea el plan.
9. Un plan anual creado antes de cambiar la especialidad del profesor sigue visible y editable para él.
10. Al buscar codocentes en una EPPA de Programación, salen los profesores con Programación y los de PIE, pero
    no los de otra especialidad. Agregar por POST a un profesor fuera de esa lista se rechaza.
11. El admin, sin «Ver como», ve todas las asignaturas con un programa vigente, todos los cursos del año y a
    todos los profesores en la búsqueda de codocentes.
12. Con «Ver como: Profesor de Programación», el admin ve exactamente lo mismo que un profesor de Programación
    (criterios 4 y 10). Al volver a «Admin (todo)», ve todo otra vez. Un profesor que hace POST a `/admin/vista` recibe
    403. Un `especialidad_id` inexistente no cambia la vista.
13. Las consultas nuevas son parametrizadas y la suite completa sigue en verde.
