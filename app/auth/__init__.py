"""Autenticación: login, logout y comando `flask crear-admin`."""
from urllib.parse import urlsplit

import click
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask.cli import with_appcontext
from flask_login import LoginManager, current_user, login_required, login_user, logout_user

from .modelo import (
    clave_bloqueo,
    crear_usuario,
    esta_bloqueado,
    limpiar_fallos,
    normalizar_email,
    obtener_usuario,
    registrar_fallo,
    verificar_credenciales,
)

bp = Blueprint("auth", __name__, url_prefix="/auth")
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Inicia sesión para continuar."
login_manager.login_message_category = "info"

MENSAJE_ERROR = "Usuario o contraseña incorrectos."


@login_manager.user_loader
def _cargar_usuario(usuario_id):
    usuario = obtener_usuario(int(usuario_id))
    return usuario if usuario and usuario.is_active else None


def _destino_seguro(destino):
    """Solo rutas internas relativas: evita redirecciones abiertas."""
    if not destino:
        return url_for("panel.inicio")
    partes = urlsplit(destino)
    if partes.scheme or partes.netloc or not destino.startswith("/") or destino.startswith("//"):
        return url_for("panel.inicio")
    return destino


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("panel.inicio"))
    identificador = ""
    if request.method == "POST":
        identificador = normalizar_email(request.form.get("identificador", ""))
        clave = clave_bloqueo(identificador)
        if esta_bloqueado(clave):
            flash("Demasiados intentos fallidos. Espera 15 minutos e intenta de nuevo.", "warning")
            return render_template("auth/login.html", identificador=identificador), 429
        usuario = verificar_credenciales(identificador, request.form.get("password", ""))
        if usuario:
            limpiar_fallos(clave)
            login_user(usuario)
            return redirect(_destino_seguro(request.args.get("next")))
        registrar_fallo(clave)
        flash(MENSAJE_ERROR, "danger")
    return render_template("auth/login.html", identificador=identificador)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    session.pop("ver_como", None)  # «Ver como» del admin (P05)
    flash("Sesión cerrada.", "info")
    return redirect(url_for("auth.login"))


@click.command("crear-admin")
@click.option("--nombre", prompt="Nombre")
@click.option("--email", prompt="Correo")
@click.option("--usuario", prompt="Nombre de usuario (Enter para omitir)", default="", show_default=False)
@click.password_option("--password", prompt="Contraseña", confirmation_prompt="Repite la contraseña")
@with_appcontext
def comando_crear_admin(nombre, email, usuario, password):
    """Crea un usuario administrador (la contraseña se pide por consola)."""
    if len(password) < 10:
        raise click.UsageError("La contraseña debe tener al menos 10 caracteres.")
    crear_usuario(nombre=nombre, email=email, usuario=usuario or None, password=password,
                  roles=("admin", "profesor"))
    click.echo(f"Administrador creado: {normalizar_email(email)}")


def init_app(app):
    from . import cuenta

    login_manager.init_app(app)
    app.register_blueprint(bp)
    app.register_blueprint(cuenta.bp)
    app.before_request(cuenta.exigir_cambio_de_clave)
    app.cli.add_command(comando_crear_admin)
