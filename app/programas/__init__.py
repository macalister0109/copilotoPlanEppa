"""Programas de estudio (solo admin): subida del PDF y listado (T14), detalle con
texto por página y tramos (T15). La extracción y la aprobación llegan en T16–T19.
"""
import pymysql
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..admin.modelo_catalogos import TIPOS, listar_especialidades
from ..permisos import requiere_rol
from . import modelo as m

bp = Blueprint("programas", __name__, url_prefix="/programas")

FORM_VACIO = {"titulo": "", "tipo": "EMTP", "especialidad_id": None, "version": "",
              "anio_vigencia_desde": ""}


@bp.get("")
@requiere_rol("admin")
def listado():
    return render_template("programas/listado.html", programas=m.listar_programas())


def _render_nuevo(form=None, errores=(), duplicado=None):
    return render_template(
        "programas/nuevo.html", form=form or FORM_VACIO, errores=errores, duplicado=duplicado,
        tipos=TIPOS, especialidades=listar_especialidades(solo_activas=True),
    )


@bp.get("/nuevo")
@requiere_rol("admin")
def nuevo():
    return _render_nuevo()


@bp.post("/nuevo")
@requiere_rol("admin")
def subir():
    datos, errores = m.validar(request.form)
    archivo = request.files.get("pdf")
    contenido = archivo.read() if archivo and archivo.filename else b""
    if not contenido:
        errores.append("Elige el archivo PDF del programa.")
    if errores:
        return _render_nuevo(datos, errores)

    try:
        paginas = m.contar_paginas(contenido)
    except m.PdfInvalido as exc:
        return _render_nuevo(datos, [str(exc)])

    sha = m.sha256(contenido)
    existente = m.buscar_por_hash(sha)
    if existente:
        return _render_nuevo(datos, duplicado=existente)

    ruta = m.guardar_archivo(contenido, sha)
    try:
        m.crear(datos, ruta, sha, paginas, current_user.id)
    except pymysql.err.IntegrityError:
        # Otra subida del mismo archivo ganó la carrera: el archivo en disco es el mismo.
        return _render_nuevo(datos, duplicado=m.buscar_por_hash(sha))
    flash(f"Programa subido: {datos['titulo']} ({paginas} páginas).", "success")
    return redirect(url_for("programas.listado"))


# --- Detalle y tramos (T15) -------------------------------------------------------

def _programa_o_404(programa_id):
    programa = m.obtener_programa(programa_id)
    if programa is None:
        abort(404)
    return programa


def _render_detalle(programa, form=None, errores=()):
    total = programa["pdf_paginas"]
    pagina = request.args.get("pagina", type=int) or 1
    if not 1 <= pagina <= total:
        pagina = 1
    return render_template(
        "programas/detalle.html", programa=programa, pagina=pagina,
        texto=m.texto_paginas(programa, pagina), tramos=m.listar_tramos(programa["id"]),
        asignaturas=m.asignaturas_para_tramo(), form=form or {}, errores=errores,
        max_paginas=m.MAX_PAGINAS_TRAMO,
    )


@bp.get("/<int:programa_id>")
@requiere_rol("admin")
def detalle(programa_id):
    return _render_detalle(_programa_o_404(programa_id))


@bp.post("/<int:programa_id>/tramos")
@requiere_rol("admin")
def crear_tramo(programa_id):
    programa = _programa_o_404(programa_id)
    datos, errores = m.validar_tramo(request.form, programa["pdf_paginas"])
    if errores:
        return _render_detalle(programa, form=request.form, errores=errores)
    m.crear_tramo(programa_id, datos)
    flash(f"Tramo creado: {datos['etiqueta']} (págs. {datos['pagina_desde']}–"
          f"{datos['pagina_hasta']}).", "success")
    return redirect(url_for("programas.detalle", programa_id=programa_id))
