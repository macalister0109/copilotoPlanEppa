"""EPPA del profesor (T21): mis EPPA, crear desde un plan anual y ver la sección A.

Las secciones B–M llegan en T23; los codocentes, en T22.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..permisos import requiere_rol
from . import modelo as m

bp = Blueprint("eppa", __name__, url_prefix="/eppa")


@bp.get("")
@requiere_rol("profesor")
def listado():
    return render_template("eppa/listado.html", eppas=m.listar(current_user.id), roles=m.ROLES)


def _plan_o_404():
    plan_id = request.args.get("plan", type=int)
    plan = m.plan_del_profesor(plan_id, current_user.id) if plan_id else None
    if plan is None:
        abort(404)
    return plan


def _render_nueva(plan, datos=None, errores=()):
    datos = datos or {"numero": m.siguiente_numero(plan["id"]), "cursos": []}
    return render_template("eppa/nueva.html", plan=plan, form=datos, errores=errores,
                           cursos=m.cursos_del_plan(plan["id"]), periodos=m.PERIODOS,
                           oa_por_periodo=m.oa_por_periodo(plan["id"]))


@bp.get("/nueva")
@requiere_rol("profesor")
def nueva():
    if "plan" not in request.args:
        return render_template("eppa/elegir_plan.html",
                               planes=m.planes_del_profesor(current_user.id))
    return _render_nueva(_plan_o_404())


@bp.post("/nueva")
@requiere_rol("profesor")
def crear():
    plan = _plan_o_404()
    datos, errores = m.validar_nueva(request.form, plan)
    if errores:
        return _render_nueva(plan, datos, errores)
    eppa_id = m.crear(datos, plan, current_user.id)
    flash("EPPA creada. Sigue con los OA de la unidad (sección F).", "success")
    return redirect(url_for("eppa.ver", eppa_id=eppa_id))


@bp.get("/<int:eppa_id>")
@requiere_rol("profesor")
def ver(eppa_id):
    eppa = m.obtener(eppa_id, current_user.id)
    if eppa is None:
        abort(404)
    return render_template("eppa/eppa.html", eppa=eppa, docentes=m.docentes(eppa_id),
                           roles=m.ROLES)
