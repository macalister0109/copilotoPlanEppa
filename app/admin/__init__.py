"""Administración: usuarios, catálogos y configuración (se completa en T07, T08 y T13)."""
from flask import Blueprint, render_template

from ..permisos import requiere_rol

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("/")
@requiere_rol("admin")
def inicio():
    return render_template("admin/inicio.html")


from . import catalogos, contenido_ia, glosario, ia, plan_especialidad, plantilla, prompts, usuarios, vista  # noqa: E402,F401  (registran las rutas en bp)
