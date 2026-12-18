"""Planes anuales del profesor (T20): crear, listar y distribuir OA/AE en los 4 períodos.

Un plan solo lo ve su dueño: para cualquier otro responde 404 (no revela qué ids existen).
"""
import io

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, session, url_for
from flask_login import current_user

from .. import tutorias
from ..especialidades import filtro_vista
from ..permisos import requiere_rol
from ..services import plan_anual_word as paw
from . import modelo as m


def _filtro():
    """Filtro por especialidad del usuario (el admin ve todo, salvo «Ver como», P05)."""
    return filtro_vista(current_user, session.get("ver_como"))


def _tutorias(anio):
    """Cursos que el usuario tutora ese año (U03). El admin sin «Ver como» ya ve toda la
    Orientación; con «Ver como» ve además la de los cursos que él mismo tutora."""
    if current_user.tiene_rol("admin") and not session.get("ver_como"):
        return []
    return tutorias.del_anio(current_user.id, anio)

bp = Blueprint("planes", __name__, url_prefix="/planes")


@bp.get("")
@requiere_rol("profesor")
def listado():
    planes = m.listar(current_user.id)
    return render_template("planes/listado.html", planes=planes, grupos=m.grupos_word(planes),
                           hay_plantilla=paw.PLANTILLA.hay())


def _render_nuevo(datos=None, errores=()):
    datos = datos or {}
    anio = datos.get("anio") or request.args.get("anio", type=int) or m.anio_por_defecto()
    if not isinstance(anio, int):
        anio = m.anio_por_defecto()
    filtro = _filtro()
    tutorados = _tutorias(anio)
    return render_template(
        "planes/nuevo.html", anio=anio, asignaturas=m.asignaturas_disponibles(filtro, tutorados),
        cursos=m.cursos_del_anio(anio, filtro, tutorados), form=datos, errores=errores,
        sin_especialidad=filtro is not None and not filtro.especialidades and not tutorados,
        sin_programa=m.sin_programa(filtro),
        aviso_sin_especialidad=m.SIN_ESPECIALIDAD,
    )


@bp.get("/nuevo")
@requiere_rol("profesor")
def nuevo():
    return _render_nuevo()


@bp.post("/nuevo")
@requiere_rol("profesor")
def crear():
    datos, errores = m.validar_nuevo(request.form, current_user.id, _filtro(), _tutorias)
    if errores:
        return _render_nuevo(datos, errores)
    plan_id = m.crear(datos, current_user.id)
    flash("Plan creado: ahora marca en qué período trabajarás cada OA o competencia.", "success")
    return redirect(url_for("planes.ver", plan_id=plan_id))


def _plan_o_404(plan_id):
    plan = m.obtener(plan_id, current_user.id)
    if plan is None:
        abort(404)
    return plan


@bp.get("/<int:plan_id>")
@requiere_rol("profesor")
def ver(plan_id):
    plan = _plan_o_404(plan_id)
    return render_template("planes/plan.html", plan=plan, grilla=m.filas(plan),
                           marcadas=m.asignaciones(plan_id), periodos=m.PERIODOS,
                           cursos=m.cursos_texto(plan_id), niveles_word=m.niveles(plan_id, plan["nivel"]),
                           hay_plantilla=paw.PLANTILLA.hay())


@bp.post("/<int:plan_id>")
@requiere_rol("profesor")
def guardar(plan_id):
    plan = _plan_o_404(plan_id)
    try:
        marcadas = m.leer_casillas(request.form, m.casillas_validas(m.filas(plan)))
    except ValueError:
        abort(400)
    m.guardar(plan_id, marcadas)
    flash("Plan guardado.", "success")
    return redirect(url_for("planes.ver", plan_id=plan_id))


@bp.get("/word/<int:anio>/<int:nivel>")
@requiere_rol("profesor")
def descargar_word(anio, nivel):
    """W06: los planes del profesor de ese año y nivel en el Word del colegio, uno tras otro."""
    planes = m.para_word(current_user.id, anio, nivel)
    if not planes:
        abort(404)
    plantilla = paw.PLANTILLA.actual()
    if plantilla is None:
        flash("Aún no hay una plantilla del plan anual en Word: pide al administrador que la suba.", "warning")
        return redirect(url_for("planes.listado"))
    nombre_nivel = paw.NIVELES.get(nivel, f"{nivel}° Medio")
    bloques = [{"profesor": current_user.nombre, "asignatura": p["asignatura"],
                "filas": paw.filas_de_plan(p["grilla"], p["marcadas"], nombre_nivel)} for p in planes]
    try:
        contenido = paw.armar(plantilla, anio, bloques)
    except paw.PlantillaInvalida as e:
        flash(f"No se pudo armar el Word: {e} Avisa al administrador.", "danger")
        return redirect(url_for("planes.listado"))
    # send_file pone filename= en ASCII y filename*=UTF-8'' con el «°».
    return send_file(io.BytesIO(contenido), as_attachment=True, mimetype=paw.MIME,
                     download_name=f"Plan anual {anio} - {nivel}° medio.docx")
