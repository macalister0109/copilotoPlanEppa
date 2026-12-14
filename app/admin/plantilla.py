"""Plantilla EPPA (T34, solo admin): subir o reemplazar el Word oficial que se rellena al exportar."""
import os
import re

from flask import abort, flash, redirect, render_template, request, send_file, url_for

from ..permisos import requiere_rol
from ..services import exportar
from . import bp

MIMETYPE_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _nombre_seguro(nombre):
    """Solo el nombre (sin carpetas del equipo de quien sube) y sin caracteres de control."""
    nombre = os.path.basename((nombre or "").replace("\\", "/"))
    return re.sub(r"[\x00-\x1f]", "", nombre).strip() or "FORMATO EPPA.docx"


@bp.get("/plantilla-eppa")
@requiere_rol("admin")
def plantilla_eppa():
    return render_template("admin/plantilla_eppa.html", plantilla=exportar.datos_plantilla(),
                           titulos=exportar.CUADROS)


@bp.post("/plantilla-eppa")
@requiere_rol("admin")
def subir_plantilla_eppa():
    archivo = request.files.get("archivo")
    if not archivo or not archivo.filename:
        flash("Elige el archivo Word con el formato EPPA.", "warning")
        return redirect(url_for("admin.plantilla_eppa"))
    nombre = _nombre_seguro(archivo.filename)
    if not nombre.lower().endswith(".docx"):
        flash("El archivo debe ser un Word (.docx). Si lo tienes en .doc o .pdf, ábrelo en Word y "
              "guárdalo como .docx.", "danger")
        return redirect(url_for("admin.plantilla_eppa"))
    try:
        exportar.instalar_plantilla(archivo.read(), nombre)
    except exportar.PlantillaInvalida as e:
        flash(f"{e} La plantilla vigente no cambió.", "danger")
        return redirect(url_for("admin.plantilla_eppa"))
    flash(f"Plantilla EPPA actualizada: {nombre}. Las próximas descargas en Word la usarán.", "success")
    return redirect(url_for("admin.plantilla_eppa"))


@bp.get("/plantilla-eppa/descargar")
@requiere_rol("admin")
def descargar_plantilla_eppa():
    datos = exportar.datos_plantilla()
    if datos is None:
        abort(404)
    return send_file(datos["ruta"], as_attachment=True, download_name=datos["nombre"],
                     mimetype=MIMETYPE_DOCX)
