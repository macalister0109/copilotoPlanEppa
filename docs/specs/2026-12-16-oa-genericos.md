# OA genéricos A–L en los módulos EMTP

## Objetivo
Que cada módulo EMTP tenga disponibles los 12 Objetivos de Aprendizaje Genéricos (A a L, Decreto 452/2013) para
el plan anual y las EPPA, y no solo el OA C, que es el único que la extracción encontró.

## Por qué pasa hoy
En el programa, la tabla de cada módulo solo muestra la **letra** del OA genérico de cada criterio (A, B, H…).
El texto de cada OA genérico está en las páginas 10–11 («Perfil de egreso»), fuera del tramo del módulo. El
único que aparece completo dentro del módulo es el C (en el ejemplo de evaluación). Por eso la IA solo
extrajo «OA C».

## Alcance
**Incluye**
- Catálogo fijo de los 12 OA genéricos en el código, con el texto oficial (iguales para toda la EMTP).
- En el detalle del programa, en cada tramo EMTP **aprobado**: un bloque «OA genéricos» con 12 casillas
  (A a L). Las que el módulo ya tiene salen marcadas. Si no tiene ninguna o solo tiene el C, se proponen
  **las 12 marcadas**. El admin revisa y guarda.
- Guardar agrega como `objetivo` (tipo `OA_generico`, código «OA A», sin AE) las letras marcadas que faltan,
  después de los OA de especialidad. Quitar una letra borra ese objetivo, **solo si ningún plan anual ni EPPA
  lo usa**. Si está en uso, se mantiene y se avisa.
- Al aprobar un tramo EMTP nuevo, se agregan automáticamente las 12 que falten. Así los programas que se suban
  después quedan completos sin pasos extra.
- El OA C que ya existe se reconoce por su letra («OA C», «C», «OA c») y no se duplica. Su texto no se cambia.

**No incluye**
- Asociar cada OA genérico a criterios de evaluación específicos (las letras de la tabla).
- Cambiar los planes anuales ni las EPPA existentes: los OA nuevos aparecen para marcarlos en el plan anual
  (P1 a P4), como hoy el C.
- Formación general (FG): no tiene OA genéricos.

## Modelo de datos
Sin migración: se usan las tablas existentes (`objetivo`, con `tipo = 'OA_generico'`). Solo se insertan filas,
y solo se borran filas de OA genéricos que nadie usa (`DELETE … WHERE id = %s`).

## Rutas y permisos
- `POST /programas/tramos/<id>/oa-genericos` — solo admin; el tramo debe ser EMTP y estar aprobado.
- El bloque se ve en `GET /programas/<id>` (detalle del programa), junto a cada tramo aprobado.

## Decisiones
- **Los 12 por defecto**, como decidió Macarena: el docente elige en el plan anual cuáles trabaja. El admin
  puede desmarcar alguno si no corresponde al módulo.
- **Texto desde el catálogo**, no desde la IA: es fijo por decreto e igual para todas las especialidades. Así
  se evita depender de que el PDF del tramo lo traiga.
- **Sin migración**: el catálogo es constante (como las escalas de notas) y los objetivos ya caben en la tabla.

## Riesgos
- Borrar un OA genérico en uso rompería planes o EPPA: se impide (se revisa dentro de la transacción).
- Doble envío del formulario: se compara por letra antes de insertar, así no se duplica.
- Contenido público del Mineduc (decreto): se puede versionar en el repo.

## Criterios de aceptación
1. El catálogo tiene las 12 letras A–L con el texto oficial del perfil de egreso.
2. En el detalle de un programa EMTP, cada tramo aprobado muestra «OA genéricos» con 12 casillas; las que el
   módulo ya tiene salen marcadas, y si solo tiene el C (o ninguno), salen las 12 marcadas.
3. Guardar agrega como objetivos `OA_generico` las letras marcadas que faltan, con código «OA X», el texto del
   catálogo y orden después de los OA existentes; el OA C existente no se duplica.
4. Desmarcar una letra que no se usa la borra; desmarcar una que está en un plan anual o EPPA no la borra y se
   avisa «OA H: se usa en planes o EPPA, no se quitó».
5. Solo el admin puede guardar (docente → 403); un tramo FG o no aprobado → 404 o aviso, sin cambios.
6. Al aprobar un tramo EMTP, quedan los 12 OA genéricos (sin duplicar los que vinieron en la extracción).
7. En el plan anual del módulo aparecen los nuevos OA genéricos para marcar por período, igual que el C.
8. La página cumple el chequeo de accesibilidad (casillas con etiqueta, grupo con leyenda).

## Tickets
- **G01** – Catálogo A–L y servicio `agregar/quitar` por tramo · CA 1, 3, 4 · —
- **G02** – Bloque y ruta en el detalle del programa (admin) · CA 2, 4, 5, 8 · G01
- **G03** – Al aprobar un tramo EMTP se completan los 12 · CA 6 · G01
- **G04** – Verificación en el plan anual · CA 7 · G01

## Estado
Spec aprobada el 2026-12-16. G01 a G04 hechos con TDD:
- G01: `app/programas/genericos.py` (catálogo, `letra`, `propuesta`, `guardar`, `completar`) · `tests/test_g01_oa_genericos.py`.
- G02: bloque en `programas/detalle.html` y ruta `oa_genericos` · `tests/test_g02_oa_genericos_admin.py`.
- G03: `aprobacion.aprobar` llama a `genericos.completar` en EMTP · `tests/test_g03_aprobar_completa_genericos.py`
  (T18b ajustado: tras aprobar quedan 13 objetivos, no 2).
- G04: sin cambios de código; el plan anual lee los objetivos del programa · `tests/test_g04_plan_anual_genericos.py`.

Nota: un OA genérico con aprendizajes esperados, indicadores o actividades asociadas tampoco se quita
(borrarlo fallaría por las claves foráneas). Se informa igual que uno en uso.
