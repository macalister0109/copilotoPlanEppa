"""EPPA del profesor: mis EPPA, crear desde un plan anual (T21) y editar sus secciones (T23).

Para quien no es docente de la EPPA se responde 404. Los codocentes se gestionan en T22.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..permisos import requiere_rol
from . import docentes as doc
from . import listas
from . import modelo as m
from . import oa as f_oa
from . import secciones as sec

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


def exigir_docente_de_eppa(eppa_id):
    """La EPPA si el usuario es uno de sus docentes; si no, 404 (no revela qué ids existen)."""
    eppa = m.obtener(eppa_id, current_user.id)
    if eppa is None:
        abort(404)
    return eppa


def exigir_responsable(eppa_id):
    """Como exigir_docente_de_eppa, pero además debe ser el responsable (403 si es codocente/PIE)."""
    eppa = exigir_docente_de_eppa(eppa_id)
    if eppa["rol_eppa"] != "responsable":
        abort(403)
    return eppa


@bp.get("/<int:eppa_id>/docentes")
@requiere_rol("profesor")
def docentes(eppa_id):
    eppa = exigir_responsable(eppa_id)
    q = (request.args.get("q") or "").strip()[:100]
    corta = bool(q) and len(q) < doc.MIN_BUSQUEDA
    return render_template("eppa/docentes.html", eppa=eppa, docentes=doc.listar(eppa_id), q=q,
                           corta=corta, resultados=doc.buscar(eppa_id, q) if q and not corta else [],
                           roles=m.ROLES, agregables=doc.ROLES_AGREGABLES)


@bp.post("/<int:eppa_id>/docentes")
@requiere_rol("profesor")
def cambiar_docentes(eppa_id):
    eppa = exigir_responsable(eppa_id)
    if eppa["estado"] != "borrador":
        abort(409)
    accion = request.form.get("accion")
    usuario_id = request.form.get("usuario_id", type=int)
    if accion == "agregar":
        if not doc.agregar(eppa_id, usuario_id, request.form.get("rol")):
            abort(400)
        flash("Docente agregado: ya puede ver y editar esta EPPA.", "success")
    elif accion == "quitar":
        if not doc.quitar(eppa_id, usuario_id):
            abort(400)
        flash("Docente quitado de la EPPA.", "success")
    else:
        abort(400)
    return redirect(url_for("eppa.docentes", eppa_id=eppa_id))


def _seccion_o_404(slug):
    seccion = sec.POR_SLUG.get(slug)
    if seccion is None:
        abort(404)
    return seccion


@bp.get("/<int:eppa_id>")
@requiere_rol("profesor")
def ver(eppa_id):
    eppa = exigir_docente_de_eppa(eppa_id)
    seccion = sec.POR_LETRA.get(eppa["seccion_actual"], sec.SECCIONES[0])
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=seccion.slug))


def _render_seccion(eppa, seccion, valores=None, errores=(), status=200, oa_marcados=None,
                    filas_lista=None):
    valores = eppa if valores is None else valores
    extra = {}
    if seccion.slug in listas.LISTAS:
        lista = listas.LISTAS[seccion.slug]
        if filas_lista is None:
            filas_lista = listas.filas(lista, eppa["id"])
            if not filas_lista or request.args.get("agregar"):
                filas_lista = [*filas_lista, {"id": None}]
        extra = {"filas": filas_lista, "op": listas.opciones(lista, eppa),
                 "horas_total": listas.horas_resumen(eppa["id"]) if seccion.slug == "j" else None}
    if seccion.slug == "f":
        del_periodo, otros = f_oa.separar(f_oa.opciones(eppa), eppa["periodo"])
        marcados = f_oa.elegidos(eppa["id"]) if oa_marcados is None else oa_marcados
        extra = {"oa_periodo": del_periodo, "oa_otros": otros, "oa_marcados": marcados,
                 # Si ya eligió alguno de otro período, ese bloque se muestra abierto.
                 "oa_otros_abiertos": any(f["valor"] in marcados for g in otros for f in g["filas"])}
    html = render_template(
        "eppa/seccion.html", eppa=eppa, seccion=seccion, secciones=sec.SECCIONES,
        completas=sec.completas(eppa), valores=valores, errores=errores,
        opciones=sec.opciones(seccion, eppa), lista=sec.lista_json,
        anterior=sec.anterior(seccion), siguiente=sec.siguiente(seccion),
        docentes=m.docentes(eppa["id"]) if seccion.slug == "a" else [], roles=m.ROLES,
        guia=sec.guia_marista() if seccion.slug == "g" else [], **extra,
    )
    return html, status


@bp.get("/<int:eppa_id>/<slug>")
@requiere_rol("profesor")
def seccion(eppa_id, slug):
    eppa = exigir_docente_de_eppa(eppa_id)
    return _render_seccion(eppa, _seccion_o_404(slug))


@bp.post("/<int:eppa_id>/<slug>")
@requiere_rol("profesor")
def guardar_seccion(eppa_id, slug):
    eppa = exigir_docente_de_eppa(eppa_id)
    seccion = _seccion_o_404(slug)
    if eppa["estado"] != "borrador":
        return _cerrada(eppa, seccion)
    if seccion.slug == "f":
        return _guardar_f(eppa, seccion)
    if seccion.slug in listas.LISTAS:
        return _guardar_lista(eppa, seccion)
    if not seccion.campos:  # A es informativa; la revisión tiene su propio formulario (T29)
        abort(404)
    try:
        valores, errores = sec.leer(seccion, request.form, sec.opciones(seccion, eppa))
    except sec.OpcionInvalida:
        abort(400)
    if errores:
        return _render_seccion(eppa, seccion, {**eppa, **valores}, errores)
    if not sec.guardar(seccion, eppa_id, valores, current_user.id):
        return _cerrada(eppa, seccion)
    return _despues_de_guardar(eppa_id, seccion)


def _cerrada(eppa, seccion):
    return _render_seccion(eppa, seccion, errores=["La EPPA está cerrada: no se puede editar."],
                           status=409)


def _guardar_f(eppa, seccion):
    opciones_plan = f_oa.opciones(eppa)
    try:
        marcados = f_oa.leer(request.form, opciones_plan)
    except ValueError:
        abort(400)
    valores, errores = sec.leer(seccion, request.form, {})
    if errores:
        return _render_seccion(eppa, seccion, {**eppa, **valores}, errores, oa_marcados=marcados)
    fuera = f_oa.guardar(eppa, marcados, opciones_plan, valores["contenido_declarativo"],
                         current_user.id)
    if fuera is None:
        return _cerrada(eppa, seccion)
    if fuera:
        flash(f"Elegiste {', '.join(fuera)} de otro período de tu plan: quedan marcados "
              f"como fuera de período (lo verás en la revisión).", "warning")
    return _despues_de_guardar(eppa["id"], seccion)


def _guardar_lista(eppa, seccion):
    lista = listas.LISTAS[seccion.slug]
    try:
        leidas, errores = listas.leer(lista, request.form, eppa, listas.opciones(lista, eppa))
    except listas.FormularioInvalido:
        abort(400)
    if errores:
        return _render_seccion(eppa, seccion, errores=errores, filas_lista=leidas or [{"id": None}])
    if not listas.guardar(lista, eppa, leidas, current_user.id):
        return _cerrada(eppa, seccion)
    if request.form.get("accion") == "agregar":
        flash("Guardado. Completa la fila nueva.", "success")
        return redirect(url_for("eppa.seccion", eppa_id=eppa["id"], slug=seccion.slug, agregar=1)
                        + "#fila-nueva")
    return _despues_de_guardar(eppa["id"], seccion)


def _despues_de_guardar(eppa_id, seccion):
    destino = sec.siguiente(seccion) if request.form.get("seguir") else seccion
    flash("Guardado.", "success")
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=destino.slug))
