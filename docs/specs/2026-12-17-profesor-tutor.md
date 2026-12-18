# Profesor tutor: planificar Orientación de su curso

## Objetivo
Que un profesor tutor, de especialidad o de Formación General, pueda crear el plan anual y las EPPA de
Orientación de su curso, sin ver las demás asignaturas de Formación General.

## Alcance
**Incluye**
- **Asignatura de Orientación:** en Catálogos → Asignaturas, una casilla nueva «Orientación (la planifican los
  tutores)». El admin crea Orientación por nivel (1° a 4° medio) y carga su programa como cualquier otro.
- **Tutor de un curso:**
  - En la ficha del usuario, el admin marca «Tutor de» con casillas de los cursos del año actual y de los
    siguientes.
  - Cada curso tiene un solo tutor. Si el curso ya tiene otro, el formulario lo avisa y no guarda.
  - El tutor se ve en Catálogos → Cursos y en el listado de usuarios.
- **«Nuevo plan anual» del tutor:**
  - Además de lo de sus especialidades, ve las asignaturas de Orientación del nivel de los cursos que tutora en
    el año del plan. Por ejemplo, el tutor de 3° F 2026 ve «Orientación · 3° medio».
  - Al elegir Orientación, solo puede marcar los cursos que tutora de ese nivel. El servidor lo valida.
  - Un tutor sin especialidad igual ve su Orientación. El aviso de «sin especialidad» solo aparece si además no
    es tutor de ningún curso de ese año.
- **Orientación solo para tutores:** los profesores de Formación General no ven Orientación por su especialidad,
  solo si son tutores. El admin la ve siempre. Con «Ver como», el admin ve lo de la especialidad elegida, sin
  Orientación.

**No incluye**
- Cotutores: un curso tiene un solo tutor.
- Cambios en las EPPA: una EPPA de Orientación nace de su plan anual, como cualquier otra.
- Quitar planes existentes: si cambia el tutor, el plan sigue siendo de quien lo creó.
- Cargar el programa de Orientación: lo hace Macarena en «Programas de estudio».

## Modelo de datos
Migración `024_profesor_tutor.sql`:
```sql
ALTER TABLE curso
  ADD COLUMN tutor_id INT UNSIGNED NULL,
  ADD CONSTRAINT fk_curso_tutor FOREIGN KEY (tutor_id) REFERENCES usuario(id);

ALTER TABLE asignatura_modulo
  ADD COLUMN orientacion BOOLEAN NOT NULL DEFAULT FALSE;
```
- Un solo tutor por curso: la columna está en `curso`, así que no hace falta una tabla aparte.
- **Nivel:** una asignatura de Orientación de «3° medio» corresponde a los cursos con `nivel = 3`. Una de
  «3° y 4° medio» corresponde a los de nivel 3 y 4.

## Rutas y permisos
| Ruta | Cambio | Quién |
|---|---|---|
| `GET/POST /admin/asignaturas` y `/admin/asignaturas/<id>` | casilla `orientacion` | admin |
| `GET/POST /admin/usuarios` y `/admin/usuarios/<id>` | casillas `tutor_de` (ids de cursos) | admin |
| `GET /admin/cursos` | columna «Tutor» (solo lectura) | admin |
| `GET/POST /planes/nuevo` | Orientación y cursos tutorados; validación | profesor |

## Decisiones
- **Tutor por curso**, no una casilla sí/no (Macarena, 2026-12-17). Así el tutor ve solo su curso.
- **Orientación del nivel del curso** (Macarena).
- **Un tutor por curso** (Macarena).
- **El programa de Orientación lo carga Macarena:** el tutor necesita un programa vigente con OA aprobados para
  crear el plan, como en cualquier asignatura.
- **Orientación se marca con una casilla y no por el nombre,** para que no dependa de cómo se escriba.
- **La asignación se hace en la ficha del usuario**, junto a las especialidades, porque Catálogos → Cursos no
  tiene edición.
- **«Ver como» no simula tutorías ajenas:** para revisar lo que ve otro tutor, el admin tiene que entrar con su
  cuenta. Pero si el admin también es tutor, con «Ver como» ve además la Orientación de sus propios cursos
  (corrección del 2026-12-17, pedida por Macarena, que es admin, profesora de Programación y tutora).

## Riesgos
- **Sin programa de Orientación cargado,** el tutor no ve nada nuevo. Hay que cargarlo antes de avisarles.
- **Al cambiar de año,** el admin tiene que marcar los tutores de los cursos nuevos.
- **Desactivar a un tutor** deja su curso con un `tutor_id` que apunta a un usuario inactivo. Se puede marcar
  otro tutor.
- **Migración no destructiva:** solo agrega columnas que aceptan NULL o tienen un valor por defecto.

## Criterios de aceptación
1. La migración 024 agrega `curso.tutor_id` (NULL, con FK a usuario) y `asignatura_modulo.orientacion`
   (FALSE por defecto).
2. El admin marca y desmarca «Orientación» en una asignatura, y la marca se ve al volver a abrirla.
3. El admin marca a un profesor como tutor de 3° F 2026 en su ficha: se guarda, se ve al volver a abrir la ficha
   y aparece en Catálogos → Cursos y en el listado de usuarios. Al desmarcarlo, el curso queda sin tutor.
4. Si el curso ya tiene otro tutor, el formulario muestra «3° F 2026 ya tiene tutor: <nombre>» y no guarda.
5. Un profesor de Programación que es tutor de 3° F ve, en «Nuevo plan anual» de 2026, sus asignaturas de
   Programación y además «Orientación · 3° medio». No ve Orientación de otros niveles ni otras asignaturas FG.
6. Un profesor de Formación General que no es tutor no ve Orientación. Si es tutor, la ve.
7. Un tutor sin especialidades ve su Orientación y no ve el aviso de «sin especialidad».
8. Un plan de Orientación se crea solo con los cursos que el profesor tutora de ese nivel. Un POST con otro
   curso, o con Orientación de otro nivel, se rechaza.
9. El admin, sin «Ver como», ve todas las asignaturas de Orientación.
10. La suite completa sigue en verde.
