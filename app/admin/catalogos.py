"""Vistas de catálogos (solo admin): especialidades, asignaturas/módulos y cursos."""
from flask import abort, flash, redirect, render_template, request, url_for

from ..permisos import requiere_rol
from . import bp
from . import modelo_catalogos as m

# --- Especialidades ------------------------------------------------------------


def _render_especialidades(form=None, errores=()):
    return render_template(
        "admin/especialidades.html", especialidades=m.listar_especialidades(),
        form=form or {"nombre": ""}, errores=errores,
    )


@bp.get("/especialidades")
@requiere_rol("admin")
def especialidades():
    return _render_especialidades()


@bp.post("/especialidades")
@requiere_rol("admin")
def crear_especialidad():
    datos, errores = m.validar_especialidad(request.form)
    if errores:
        return _render_especialidades(form=datos, errores=errores)
    m.crear_especialidad(datos)
    flash(f"Especialidad creada: {datos['nombre']}", "success")
    return redirect(url_for("admin.especialidades"))


@bp.post("/especialidades/<int:especialidad_id>")
@requiere_rol("admin")
def editar_especialidad(especialidad_id):
    if m.obtener_especialidad(especialidad_id) is None:
        abort(404)
    datos, errores = m.validar_especialidad(request.form, especialidad_id=especialidad_id)
    if errores:
        return _render_especialidades(errores=errores)
    m.actualizar_especialidad(especialidad_id, datos)
    flash(f"Especialidad actualizada: {datos['nombre']}", "success")
    return redirect(url_for("admin.especialidades"))


# --- Asignaturas / módulos -------------------------------------------------------

FORM_ASIGNATURA = {"nombre": "", "tipo": "EMTP", "nivel": "3° medio", "especialidad_id": None,
                   "horas_anuales": None, "nota_alcance": "", "activo": True, "orientacion": False,
                   "horas_fase1": None, "horas_fase2": None, "horas_fase3": None, "horas_fase4": None}


def _opciones():
    return {"tipos": m.TIPOS, "niveles": m.NIVELES_ASIGNATURA,
            "especialidades": m.listar_especialidades(solo_activas=True)}


def _render_asignaturas(form=None, errores=()):
    return render_template(
        "admin/asignaturas.html", asignaturas=m.listar_asignaturas(),
        form=form or FORM_ASIGNATURA, errores=errores, **_opciones(),
    )


@bp.get("/asignaturas")
@requiere_rol("admin")
def asignaturas():
    return _render_asignaturas()


@bp.post("/asignaturas")
@requiere_rol("admin")
def crear_asignatura():
    datos, errores = m.validar_asignatura(request.form)
    if errores:
        return _render_asignaturas(form=datos, errores=errores)
    m.crear_asignatura(datos)
    flash(f"Asignatura creada: {datos['nombre']}", "success")
    return redirect(url_for("admin.asignaturas"))


@bp.route("/asignaturas/<int:asignatura_id>", methods=["GET", "POST"])
@requiere_rol("admin")
def editar_asignatura(asignatura_id):
    asignatura = m.obtener_asignatura(asignatura_id)
    if asignatura is None:
        abort(404)
    form, errores = asignatura, []
    if request.method == "POST":
        form, errores = m.validar_asignatura(request.form, asignatura_id=asignatura_id)
        if not errores:
            m.actualizar_asignatura(asignatura_id, form)
            flash(f"Asignatura actualizada: {form['nombre']}", "success")
            return redirect(url_for("admin.asignaturas"))
    return render_template("admin/asignatura_editar.html", asignatura=asignatura, form=form,
                           errores=errores, **_opciones())


# --- Cursos ----------------------------------------------------------------------


def _anio_pedido():
    anio = m.entero(request.args.get("anio"), 2020, 2100)
    return anio or m.anio_actual()


def _render_cursos(anio, form=None, errores=()):
    return render_template(
        "admin/cursos.html", anio=anio, cursos=m.listar_cursos(anio),
        form=form or {"anio": anio, "nivel": 3, "letra": "", "especialidad_id": None},
        errores=errores, niveles=m.NIVELES_CURSO,
        especialidades=m.listar_especialidades(solo_activas=True),
    )


@bp.get("/cursos")
@requiere_rol("admin")
def cursos():
    return _render_cursos(_anio_pedido())


@bp.post("/cursos")
@requiere_rol("admin")
def crear_curso():
    datos, errores = m.validar_curso(request.form)
    if errores:
        return _render_cursos(datos["anio"] or m.anio_actual(), form=datos, errores=errores)
    m.crear_curso(datos)
    flash(f"Curso creado: {datos['nivel']}° {datos['letra']} {datos['anio']}", "success")
    return redirect(url_for("admin.cursos", anio=datos["anio"]))


@bp.post("/cursos/<int:curso_id>/borrar")
@requiere_rol("admin")
def borrar_curso(curso_id):
    curso = m.obtener_curso(curso_id)
    if curso is None:
        abort(404)
    if curso["en_uso"]:
        flash("Ese curso ya está en un plan anual o en una EPPA: no se puede borrar.", "warning")
    else:
        m.borrar_curso(curso_id)
        flash("Curso borrado.", "success")
    return redirect(url_for("admin.cursos", anio=curso["anio"]))
