"""Mi cuenta (T07c): cambiar la contraseña en /cuenta/clave.

Si la contraseña es temporal (la puso el admin o vino de la importación CSV), la persona no
puede usar la app hasta cambiarla: toda página la lleva aquí, salvo cerrar sesión."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .modelo import (
    cambiar_clave,
    clave_bloqueo,
    clave_correcta,
    esta_bloqueado,
    registrar_fallo,
)

bp = Blueprint("cuenta", __name__, url_prefix="/cuenta")

MIN_PASSWORD = 10
# Lo que sí se puede abrir con una contraseña temporal.
_PERMITIDOS = {"cuenta.clave", "auth.logout", "static", "salud.salud"}


def exigir_cambio_de_clave():
    if (current_user.is_authenticated and current_user.debe_cambiar_clave
            and request.endpoint not in _PERMITIDOS):
        return redirect(url_for("cuenta.clave"))
    return None


def _validar(form):
    actual, nueva, repetir = (form.get(c, "") for c in ("actual", "nueva", "repetir"))
    errores = []
    if not clave_correcta(current_user.id, actual):
        registrar_fallo(clave_bloqueo(current_user.email))
        return actual, nueva, ["La contraseña actual no es correcta."]
    if len(nueva) < MIN_PASSWORD:
        errores.append(f"La contraseña nueva debe tener al menos {MIN_PASSWORD} caracteres.")
    elif nueva != repetir:
        errores.append("Las contraseñas nuevas no coinciden.")
    elif nueva == actual:
        errores.append("La contraseña nueva debe ser distinta de la actual.")
    return actual, nueva, errores


@bp.route("/clave", methods=["GET", "POST"])
@login_required
def clave():
    errores, codigo = [], 200
    if request.method == "POST":
        if esta_bloqueado(clave_bloqueo(current_user.email)):
            flash("Demasiados intentos fallidos. Espera 15 minutos e intenta de nuevo.", "warning")
            return render_template("cuenta/clave.html", errores=[], min_password=MIN_PASSWORD), 429
        _, nueva, errores = _validar(request.form)
        if not errores:
            cambiar_clave(current_user.id, nueva)
            flash("Contraseña cambiada.", "success")
            return redirect(url_for("panel.inicio"))
        codigo = 422
    return render_template("cuenta/clave.html", errores=errores, min_password=MIN_PASSWORD), codigo
