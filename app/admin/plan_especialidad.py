"""Plan anual por especialidad (W07): grilla de solo lectura para el admin.

Filas: módulos o asignaturas activas de la especialidad con un programa vigente (Orientación queda fuera: va
por tutoría). Columnas: períodos 1 a 4, con los OA y AE que marcan los planes del año, su profesor y sus cursos.
Debajo, lo del programa vigente que ningún plan del año marca en ningún período («Sin cubrir en <año>»).
Solo lee `plan_anual` y `plan_anual_oa`: nunca muestra EPPA.
"""
from flask import render_template, request, session

from ..db import consultar
from ..permisos import requiere_rol
from ..planes import modelo as planes_m
from ..programas.vigencia import programa_vigente
from . import bp
from .vista import CLAVE_SESION


def modulos(especialidad_id):
    return consultar(
        "SELECT DISTINCT a.id, a.nombre, a.nivel FROM asignatura_modulo a "
        "JOIN programa_tramo t ON t.asignatura_modulo_id = a.id AND t.estado = 'aprobado' "
        "JOIN programa p ON p.id = t.programa_id AND p.vigente "
        "WHERE a.activo AND NOT a.orientacion AND a.especialidad_id = %s ORDER BY a.nombre, a.nivel",
        (especialidad_id,))


def _codigo(oa, ae=None):
    return f"{oa} – {ae}" if ae else oa


def _sin_cubrir(asignatura_id, marcadas):
    """Lo del programa vigente que no está en `marcadas` {(objetivo_id, ae_id o 0)}: los AE de cada OA o, si el
    OA no tiene AE, el propio OA (las mismas casillas del plan)."""
    grilla = planes_m.filas({"asignatura_modulo_id": asignatura_id, "programa_id": programa_vigente(asignatura_id)})
    faltan = []
    for fila in grilla:
        oa = fila["oa"]
        if fila["aes"]:
            faltan += [{"codigo": _codigo(oa["codigo"], ae["codigo"]), "texto": ae["texto"]}
                       for ae in fila["aes"] if (oa["id"], ae["id"]) not in marcadas]
        elif (oa["id"], 0) not in marcadas:
            faltan.append({"codigo": oa["codigo"], "texto": oa["texto"]})
    return faltan


def grilla(especialidad_id, anio):
    filas = []
    for a in modulos(especialidad_id):
        planes = consultar(
            "SELECT pa.id, u.nombre AS profesor FROM plan_anual pa JOIN usuario u ON u.id = pa.profesor_id "
            "WHERE pa.asignatura_modulo_id = %s AND pa.anio = %s ORDER BY u.nombre, pa.id", (a["id"], anio))
        marcas = consultar(
            "SELECT po.plan_anual_id, po.periodo, po.objetivo_id, po.aprendizaje_esperado_id, "
            "o.codigo AS oa, ae.codigo AS ae FROM plan_anual_oa po "
            "JOIN plan_anual pa ON pa.id = po.plan_anual_id JOIN objetivo o ON o.id = po.objetivo_id "
            "LEFT JOIN aprendizaje_esperado ae ON ae.id = po.aprendizaje_esperado_id "
            "WHERE pa.asignatura_modulo_id = %s AND pa.anio = %s "
            "ORDER BY o.orden, o.id, ae.orden, ae.id", (a["id"], anio))
        periodos = {n: [] for n in planes_m.PERIODOS}
        for p in planes:
            cursos = planes_m.cursos_texto(p["id"])
            for n in periodos:
                codigos = [_codigo(m["oa"], m["ae"]) for m in marcas
                           if m["plan_anual_id"] == p["id"] and m["periodo"] == n]
                if codigos:
                    periodos[n].append({"profesor": p["profesor"], "cursos": cursos, "codigos": codigos})
        marcadas = {(m["objetivo_id"], m["aprendizaje_esperado_id"] or 0) for m in marcas}
        filas.append({**a, "planes": len(planes), "periodos": periodos,
                      "sin_cubrir": _sin_cubrir(a["id"], marcadas)})
    return filas


def _anios(actual):
    filas = consultar("SELECT anio FROM plan_anual UNION SELECT anio FROM curso")
    return sorted({actual, planes_m.anio_por_defecto()} | {f["anio"] for f in filas}, reverse=True)


@bp.get("/plan-especialidad")
@requiere_rol("admin")
def plan_especialidad():
    especialidades = consultar("SELECT id, nombre FROM especialidad WHERE activo AND clase <> 'pie' "
                               "ORDER BY nombre")
    ids = [e["id"] for e in especialidades]
    elegida = request.args.get("especialidad", type=int)
    if elegida not in ids:  # por defecto, la de «Ver como» (P05)
        elegida = session.get(CLAVE_SESION) if session.get(CLAVE_SESION) in ids else (ids[0] if ids else None)
    anio = request.args.get("anio", type=int)
    if anio is None or not 2000 <= anio <= 2100:
        anio = planes_m.anio_por_defecto()
    return render_template("admin/plan_especialidad.html", especialidades=especialidades, elegida=elegida,
                           anio=anio, anios=_anios(anio), periodos=planes_m.PERIODOS,
                           filas=grilla(elegida, anio) if elegida else [])
