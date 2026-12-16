# Horas por fase: aviso de fase cubierta

## Objetivo
Que cada docente vea, en «Mis EPPA», cuántas horas pedagógicas lleva planificadas en cada fase (1 a 4) de cada
plan anual frente a las horas que tiene esa fase (HF1 a HF4), y un aviso cuando una fase queda cubierta para
seguir con la siguiente.

## Alcance
**Incluye**
- HF1 a HF4 por asignatura o módulo, en horas pedagógicas, ingresadas por el admin en Administración →
  Catálogos → Asignaturas (como la planilla del colegio; se aceptan decimales con coma, p. ej. 44,57).
- En «Mis EPPA», un bloque «Avance por fase» por cada plan anual del docente: una barra por fase con
  «Fase 1: 40 de 44,6 h» y su estado, más un aviso con lo que sigue.

**No incluye**
- Calcular las HF desde las horas semanales o el calendario (la planilla tiene diferencias por asignatura).
- Avisos en la sección B/C o al crear una EPPA (se pueden agregar después).
- HF por año: si cambia el calendario, el admin actualiza las HF de la asignatura.

## Estados de una fase
Con H = suma de la duración (sección C) de las EPPA del plan anual en esa fase y HF = horas de la fase, con un
margen de ±2 h (las EPPA tienen horas enteras y las HF decimales):

| Estado | Cuándo | Se ve |
|---|---|---|
| Sin horas definidas | la asignatura no tiene esa HF | «Fase 3: 12 h (sin horas definidas por el admin)» |
| Pendiente | H < HF − 2 | barra parcial y «faltan N h» |
| Cubierta | HF − 2 ≤ H ≤ HF + 2 | barra completa, «✓ cubierta» |
| Excedida | H > HF + 2 | barra completa en ámbar, «te pasaste N h» |

Aviso del plan: «Fase 1 cubierta: puedes seguir con la fase 2» (la primera fase pendiente). Si todas están
cubiertas: «Las 4 fases están cubiertas». Si una fase está excedida, se avisa también.
Las EPPA sin duración no suman y se cuentan aparte («2 EPPA sin duración»).

## Modelo de datos
Migración `021_horas_por_fase.sql`:
```sql
ALTER TABLE asignatura_modulo
  ADD COLUMN horas_fase1 DECIMAL(6,2) NULL AFTER horas_anuales,
  ADD COLUMN horas_fase2 DECIMAL(6,2) NULL AFTER horas_fase1,
  ADD COLUMN horas_fase3 DECIMAL(6,2) NULL AFTER horas_fase2,
  ADD COLUMN horas_fase4 DECIMAL(6,2) NULL AFTER horas_fase3
```

## Rutas y permisos
- Administración → Catálogos → Asignaturas (crear y editar): cuatro campos nuevos, solo admin.
- `GET /eppa` (Mis EPPA): el bloque de avance, solo de los planes anuales del propio docente.

## Decisiones
- **HF por asignatura, en el admin**, como pidió Macarena: las usan todos los docentes de esa asignatura.
- **Horas pedagógicas**, igual que la duración de la EPPA: se comparan directo.
- **«Cubierta» = las horas alcanzan la HF**, con margen de ±2 h; no exige que las EPPA estén cerradas.
- **Por plan anual**: cada plan (asignatura, año y cursos) suma solo sus EPPA. Las EPPA donde el docente es
  codocente no entran en su avance (son del plan de otro docente).

## Riesgos
- Migración aditiva (columnas NULL). Respaldar antes en el VPS.
- Si las HF no se cargan, el bloque muestra «sin horas definidas» (no falla).

## Criterios de aceptación
1. El admin guarda HF1 a HF4 de una asignatura, con coma o punto decimal; vacías quedan sin definir; negativas
   o texto muestran un error.
2. «Mis EPPA» muestra, por plan anual del docente, las 4 fases con horas planificadas y HF.
3. Los estados siguen la tabla de arriba (con ±2 h).
4. El aviso dice cuál es la siguiente fase pendiente o que todas están cubiertas.
5. Las EPPA sin duración no suman y se informan; las de otros planes no entran.

## Tickets
- **H01** – Migración 021 y HF en el admin de asignaturas · 1 · –
- **H02** – Servicio de avance por fase (sumas, estados, aviso) · 3, 4, 5 · H01
- **H03** – Bloque «Avance por fase» en Mis EPPA · 2 · H02

## Estado
- H01 hecho: `migrations/021_horas_por_fase.sql`; HF1 a HF4 en el formulario y el listado de asignaturas del admin
  (coma o punto decimal, mayor que 0 y menor que 1000) · `tests/test_h01_horas_fase_admin.py`.
- H02 hecho: `app/eppa/fases.py` (sumas por plan anual y fase, estados con ±2 h, aviso de la fase que sigue,
  excesos, EPPA sin duración) · `tests/test_h02_avance_fases.py`.
- H03 hecho: bloque «Avance por fase» en `eppa/listado.html`, con barra accesible por fase ·
  `tests/test_h03_mis_eppa_fases.py`.
- Despliegue: respaldar, rebuild y `flask db-migrate` (aplica la 021). Después, cargar HF1 a HF4 de cada asignatura
  en Administración → Catálogos → Asignaturas.
