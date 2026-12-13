"""Páginas de error en español, sin detalles internos."""
from flask import render_template
from flask_wtf.csrf import CSRFError

MENSAJES = {
    400: ("Solicitud no válida", "Revisa los datos e intenta de nuevo."),
    403: ("No tienes permiso", "Tu rol no permite entrar a esta sección."),
    404: ("No encontramos esta página", "Puede que el enlace esté mal o que no tengas acceso."),
    405: ("Acción no permitida", "Esta acción no se puede hacer de esa forma."),
    413: ("Archivo demasiado grande", "El máximo es 25 MB. Vuelve atrás y elige otro archivo."),
    429: ("Demasiados intentos", "Espera unos minutos e intenta de nuevo."),
    500: ("Algo salió mal", "Ya quedó registrado. Intenta de nuevo en un momento."),
}


def _pagina(codigo, detalle=None):
    titulo, texto = MENSAJES[codigo]
    return render_template("errores/error.html", codigo=codigo, titulo=titulo,
                           texto=detalle or texto), codigo


def init_app(app):
    for codigo in MENSAJES:
        app.register_error_handler(codigo, lambda e, c=codigo: _pagina(c))
    app.register_error_handler(
        CSRFError,
        lambda e: _pagina(400, "La sesión del formulario expiró. Recarga la página e intenta de nuevo."),
    )
