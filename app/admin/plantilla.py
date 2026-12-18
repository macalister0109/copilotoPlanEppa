"""Plantillas Word (solo admin): la EPPA (T34) y el plan anual (W06a). Subir, reemplazar y descargar la vigente."""
import os
import re

from flask import abort, flash, redirect, render_template, request, send_file, url_for

from ..permisos import requiere_rol
from ..services import exportar
from ..services import plan_anual_word as paw
from . import bp

MIMETYPE_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _nombre_seguro(nombre, por_defecto="FORMATO EPPA.docx"):
    """Solo el nombre (sin carpetas del equipo de quien sube) y sin caracteres de control."""
    nombre = os.path.basename((nombre or "").replace("\\", "/"))
    return re.sub(r"[\x00-\x1f]", "", nombre).strip() or por_defecto


def _recibir(plantilla, error, que, vista):
    """Sube un Word como plantilla `plantilla` (services/plantillas.Plantilla). Devuelve (nombre, None) si quedó
    instalada, o (None, respuesta) con el flash del problema. `error`: la excepción de su validación; `que`: su
    nombre en los mensajes."""
    archivo = request.files.get("archivo")
    if not archivo or not archivo.filename:
        flash(f"Elige el archivo Word con {que}.", "warning")
        return None, redirect(url_for(vista))
    nombre = _nombre_seguro(archivo.filename, plantilla.nombre_por_defecto)
    if not nombre.lower().endswith(".docx"):
        flash("El archivo debe ser un Word (.docx). Si lo tienes en .doc o .pdf, ábrelo en Word y "
              "guárdalo como .docx.", "danger")
        return None, redirect(url_for(vista))
    try:
        plantilla.instalar(archivo.read(), nombre)
    except error as e:
        flash(f"{e} La plantilla vigente no cambió.", "danger")
        return None, redirect(url_for(vista))
    return nombre, None


def _descargar(plantilla):
    datos = plantilla.datos()
    if datos is None:
        abort(404)
    return send_file(datos["ruta"], as_attachment=True, download_name=datos["nombre"], mimetype=MIMETYPE_DOCX)


@bp.get("/plantilla-eppa")
@requiere_rol("admin")
def plantilla_eppa():
    return render_template("admin/plantilla_eppa.html", plantilla=exportar.datos_plantilla(),
                           titulos=exportar.CUADROS)


@bp.post("/plantilla-eppa")
@requiere_rol("admin")
def subir_plantilla_eppa():
    nombre, problema = _recibir(exportar.PLANTILLA, exportar.PlantillaInvalida, "el formato EPPA",
                                "admin.plantilla_eppa")
    if problema:
        return problema
    flash(f"Plantilla EPPA actualizada: {nombre}. Las próximas descargas en Word la usarán.", "success")
    return redirect(url_for("admin.plantilla_eppa"))


@bp.get("/plantilla-eppa/descargar")
@requiere_rol("admin")
def descargar_plantilla_eppa():
    return _descargar(exportar.PLANTILLA)


# --- Plantilla del plan anual (W06a) --------------------------------------------------------------

@bp.get("/plantilla-plan-anual")
@requiere_rol("admin")
def plantilla_plan_anual():
    return render_template("admin/plantilla_plan_anual.html", plantilla=paw.PLANTILLA.datos())


@bp.post("/plantilla-plan-anual")
@requiere_rol("admin")
def subir_plantilla_plan_anual():
    nombre, problema = _recibir(paw.PLANTILLA, paw.PlantillaInvalida, "el formato del plan anual",
                                "admin.plantilla_plan_anual")
    if problema:
        return problema
    flash(f"Plantilla del plan anual actualizada: {nombre}. Las próximas descargas en Word la usarán.", "success")
    return redirect(url_for("admin.plantilla_plan_anual"))


@bp.get("/plantilla-plan-anual/descargar")
@requiere_rol("admin")
def descargar_plantilla_plan_anual():
    return _descargar(paw.PLANTILLA)
