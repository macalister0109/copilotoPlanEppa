"""«Ver como» del admin (P05): ver «Nuevo plan anual» y la búsqueda de codocentes como un profesor
de una especialidad. Se guarda solo en la sesión; no cambia permisos ni especialidades."""
from flask import redirect, request, session
from flask_login import current_user

from ..auth import _destino_seguro
from ..db import consultar, consultar_uno
from ..permisos import requiere_rol
from . import bp

CLAVE_SESION = "ver_como"


@bp.post("/vista")
@requiere_rol("admin")
def cambiar_vista():
    valor = (request.form.get("especialidad_id") or "").strip()
    if not valor:
        session.pop(CLAVE_SESION, None)
    elif valor.isdigit() and consultar_uno("SELECT id FROM especialidad WHERE id = %s AND activo", (int(valor),)):
        session[CLAVE_SESION] = int(valor)
    return redirect(_destino_seguro(request.form.get("volver")))


@bp.app_context_processor
def _selector_vista():
    """Datos del selector de la barra superior, solo para el admin."""
    if not (current_user and current_user.is_authenticated and current_user.tiene_rol("admin")):
        return {}
    return {"vista_especialidades": consultar("SELECT id, nombre FROM especialidad WHERE activo ORDER BY nombre"),
            "vista_actual": session.get(CLAVE_SESION)}
