"""Programas de estudio (solo admin): subida del PDF y listado (T14), detalle con
texto por página y tramos (T15), extracción con IA por tramo (T16, T17) y revisión
editable, aprobación y reapertura (T18a, T18b) y vigencia (T19).
"""
import json

import pymysql
from flask import (Blueprint, abort, flash, jsonify, redirect, render_template, request,
                   url_for)
from flask_login import current_user

from ..admin.modelo_catalogos import TIPOS, listar_especialidades
from ..permisos import requiere_rol
from ..services import ia
from ..services.prompts import FaltaPlantilla
from . import aprobacion as ap
from . import extraccion as ex
from . import genericos as gen
from . import modelo as m
from . import revision as rev
from . import vigencia as vig
from .verificacion import verificar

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
    tramos = m.listar_tramos(programa["id"])
    if programa["tipo"] == "EMTP":
        for t in tramos:
            if t["estado"] == "aprobado":
                t["genericos"] = gen.letras_actuales(t["id"])
                t["genericos_propuesta"] = gen.propuesta(t["id"])
    return render_template(
        "programas/detalle.html", programa=programa, pagina=pagina,
        texto=m.texto_paginas(programa, pagina), tramos=tramos,
        asignaturas=m.asignaturas_para_tramo(), form=form or {}, errores=errores,
        max_paginas=m.MAX_PAGINAS_TRAMO, catalogo_genericos=gen.CATALOGO,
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


# --- Extracción con IA por tramo (T16) ----------------------------------------------

APROBADO = "Este tramo ya está aprobado: para cambiarlo hay que crear una nueva versión del programa."


def _tramo_o_404(tramo_id):
    tramo = ex.obtener_tramo(tramo_id)
    if tramo is None:
        abort(404)
    return tramo


def _volver(tramo):
    return redirect(url_for("programas.detalle", programa_id=tramo["programa_id"]))


@bp.get("/tramos/<int:tramo_id>/extraer")
@requiere_rol("admin")
def extraer(tramo_id):
    tramo = _tramo_o_404(tramo_id)
    if tramo["estado"] == "aprobado":
        flash(APROBADO, "warning")
        return _volver(tramo)
    try:
        pedido = ex.armar_pedido(tramo)
    except FaltaPlantilla as exc:
        flash(str(exc), "danger")
        return _volver(tramo)
    if pedido is None:
        flash("No se encuentra el archivo PDF en el servidor: vuelve a subir el programa.", "danger")
        return _volver(tramo)
    pedido.contexto = {"usuario_id": current_user.id, "tramo_id": tramo["id"]}
    respuesta = ia.pedir(pedido)
    if not respuesta.manual:  # proveedor automático: se guarda sin pegar nada
        respuesta = ex.guardar(tramo, pedido, respuesta)
    return render_template("programas/extraer.html", tramo=tramo, respuesta=respuesta)


@bp.post("/tramos/<int:tramo_id>/extraer")
@requiere_rol("admin")
def guardar_extraccion(tramo_id):
    tramo = _tramo_o_404(tramo_id)
    quiere_json = request.accept_mimetypes.best == "application/json"
    if tramo["estado"] == "aprobado":
        respuesta = ia.Respuesta(ok=False, proveedor="claude", errores=[APROBADO])
    else:
        pedido = ex.pedido_para_respuesta(tramo)
        pedido.contexto = {"usuario_id": current_user.id, "tramo_id": tramo["id"]}
        respuesta = ex.guardar(tramo, pedido,
                               ia.recibir_respuesta(pedido, request.form.get("respuesta"),
                                                    proveedor=request.form.get("ia")))
    if quiere_json:
        return jsonify(respuesta.a_json())
    if respuesta.ok:
        flash(respuesta.texto, "success")
    else:
        flash("No se pudo guardar la extracción: " + " ".join(respuesta.errores), "danger")
    return _volver(tramo)


# --- Revisión editable (T18a) -------------------------------------------------------------

TIPOS_OA = {"EMTP": ("OA", "OA_generico"), "FG": ("OA", "OA_habilidad", "OA_actitud")}


def _tramo_revisable(tramo_id):
    """(tramo, None) si se puede revisar; (None, redirección con aviso) si no."""
    tramo = _tramo_o_404(tramo_id)
    if tramo["estado"] == "aprobado":
        flash(APROBADO, "warning")
        return None, _volver(tramo)
    if tramo["estado"] != "extraido" or not tramo["extraccion_json"]:
        flash("Primero extrae el tramo con IA: todavía no hay nada que revisar.", "warning")
        return None, _volver(tramo)
    return tramo, None


def _render_revision(tramo, datos, errores=(), sin_guardar=False, codigo=200):
    fuente = ex.texto_del_tramo(tramo)
    faltan = {f["ruta"] for f in verificar(datos, fuente)} if fuente is not None else set()
    return render_template(
        "programas/revisar.html", tramo=tramo, datos=datos, faltan=faltan, errores=errores,
        sin_guardar=sin_guardar, tipos_oa=TIPOS_OA[tramo["tipo"]],
    ), codigo


@bp.get("/tramos/<int:tramo_id>/revisar")
@requiere_rol("admin")
def revisar(tramo_id):
    tramo, salida = _tramo_revisable(tramo_id)
    if salida:
        return salida
    return _render_revision(tramo, json.loads(tramo["extraccion_json"]))


@bp.post("/tramos/<int:tramo_id>/revisar")
@requiere_rol("admin")
def guardar_revision(tramo_id):
    tramo, salida = _tramo_revisable(tramo_id)
    if salida:
        return salida
    datos = rev.datos_desde_formulario(request.form, tramo["tipo"])
    accion = request.form.get("accion", "")
    if accion == "guardar":
        datos = rev.quitar_vacios(datos)
        errores = ia.validar_esquema(datos, ex.ESQUEMAS[tramo["tipo"]])
        if errores:
            return _render_revision(tramo, datos, errores=errores, sin_guardar=True)
        flash(f"Cambios guardados. {ex.guardar_revision(tramo, datos)}", "success")
        return redirect(url_for("programas.revisar", tramo_id=tramo_id))
    try:
        datos = rev.aplicar(datos, accion, tramo["tipo"])
    except ValueError:
        abort(400)
    return _render_revision(tramo, datos, sin_guardar=True)


# --- Aprobación y reapertura (T18b) -----------------------------------------------------

@bp.post("/tramos/<int:tramo_id>/aprobar")
@requiere_rol("admin")
def aprobar(tramo_id):
    tramo = _tramo_o_404(tramo_id)
    if tramo["estado"] == "aprobado":
        flash(APROBADO, "warning")
        return _volver(tramo)
    if tramo["estado"] != "extraido" or not tramo["extraccion_json"]:
        flash("Primero extrae y revisa el tramo: todavía no hay nada que aprobar.", "warning")
        return _volver(tramo)
    datos = json.loads(tramo["extraccion_json"])
    errores = ia.validar_esquema(datos, ex.ESQUEMAS[tramo["tipo"]])
    if errores:
        flash("No se puede aprobar: " + " ".join(errores) + " Corrígelo en Revisar.", "danger")
        return _volver(tramo)
    faltan = json.loads(tramo["no_encontrados"]) if tramo["no_encontrados"] else []
    if faltan and not request.form.get("confirmar"):
        n = len(faltan)
        flash(f"Hay {n} texto{'s' if n != 1 else ''} que no aparece{'n' if n != 1 else ''} "
              "literalmente en el PDF: confirma que revisaste esos textos marcando la casilla "
              "antes de aprobar.", "warning")
        return _volver(tramo)
    try:
        ap.aprobar(tramo, datos, current_user.id)
    except ap.NoSePuede as exc:
        flash(str(exc), "warning")
        return _volver(tramo)
    flash(f"Tramo aprobado: {ex.resumen(datos, tramo['tipo'])}. "
          "Ya se puede usar en planes anuales y EPPA.", "success")
    return _volver(tramo)


@bp.post("/tramos/<int:tramo_id>/reabrir")
@requiere_rol("admin")
def reabrir(tramo_id):
    tramo = _tramo_o_404(tramo_id)
    try:
        ap.reabrir(tramo)
    except ap.NoSePuede as exc:
        flash(str(exc), "warning")
        return _volver(tramo)
    flash("Tramo reabierto: puedes revisarlo y aprobarlo de nuevo.", "success")
    return _volver(tramo)


# --- OA genéricos A–L de los módulos EMTP ----------------------------------------------------

def _enumerar(letras):
    return letras[0] if len(letras) == 1 else ", ".join(letras[:-1]) + " y " + letras[-1]


@bp.post("/tramos/<int:tramo_id>/oa-genericos")
@requiere_rol("admin")
def oa_genericos(tramo_id):
    tramo = _tramo_o_404(tramo_id)
    if tramo["tipo"] != "EMTP" or tramo["estado"] != "aprobado":
        flash("Solo los módulos EMTP aprobados tienen OA genéricos.", "warning")
        return _volver(tramo)
    r = gen.guardar(tramo, request.form.getlist("letras"))
    cambios = []
    if r["agregadas"]:
        cambios.append("se agregaron " + _enumerar(r["agregadas"]))
    if r["quitadas"]:
        cambios.append("se quitaron " + _enumerar(r["quitadas"]))
    if cambios:
        flash(f"OA genéricos guardados: {'; '.join(cambios)}.", "success")
    elif not r["en_uso"]:
        flash("OA genéricos sin cambios.", "info")
    if r["en_uso"]:
        varios = len(r["en_uso"]) > 1
        flash(f"{', '.join('OA ' + x for x in r['en_uso'])}: "
              f"{'se usan' if varios else 'se usa'} en planes o EPPA, "
              f"no se {'quitaron' if varios else 'quitó'}.", "warning")
    return _volver(tramo)


# --- Vigencia (T19) ----------------------------------------------------------------------

@bp.post("/<int:programa_id>/vigencia")
@requiere_rol("admin")
def vigencia(programa_id):
    programa = _programa_o_404(programa_id)
    accion = request.form.get("accion")
    if accion == "marcar":
        try:
            desmarcados, huerfanos = vig.marcar_vigente(programa_id)
        except vig.NoSePuede as exc:
            flash(str(exc), "warning")
            return redirect(url_for("programas.detalle", programa_id=programa_id))
        mensaje = f"Programa vigente: {programa['titulo']}."
        if desmarcados:
            mensaje += f" Se quitó la vigencia a: {', '.join(desmarcados)}."
        if huerfanos:
            mensaje += f" Ojo, quedan sin programa vigente: {', '.join(huerfanos)}."
        flash(mensaje, "warning" if huerfanos else "success")
    elif accion == "desmarcar":
        vig.quitar_vigencia(programa_id)
        flash(f"Se quitó la vigencia a: {programa['titulo']}.", "success")
    else:
        abort(400)
    return redirect(url_for("programas.detalle", programa_id=programa_id))
