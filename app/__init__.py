"""Copiloto EPPA Marista: fábrica de la aplicación."""
import os

from dotenv import load_dotenv
from flask import Flask


def _config_desde_entorno():
    return {
        "SECRET_KEY": os.environ.get("SECRET_KEY"),
        "DB_HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "DB_PORT": int(os.environ.get("DB_PORT", "3306")),
        "DB_USER": os.environ.get("DB_USER", "root"),
        "DB_PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "DB_NAME": os.environ.get("DB_NAME", "copiloto_dev"),
        # Cuántos proxies hay delante (nginx en el VPS = 1). En 0 no se confía en X-Forwarded-*.
        "PROXY_SALTOS": int(os.environ.get("PROXY_SALTOS", "0")),
        # IA automática (Groq, API compatible con OpenAI). La clave vive solo en .env.
        "OPENAI_COMPAT_API_KEY": os.environ.get("OPENAI_COMPAT_API_KEY", ""),
        "OPENAI_COMPAT_BASE_URL": os.environ.get("OPENAI_COMPAT_BASE_URL", ""),
        # Modelo de Groq: se cambia en .env, sin tocar código ni la BD.
        "GROQ_MODEL": os.environ.get("GROQ_MODEL") or "openai/gpt-oss-120b",
        # Opcional: modelo propio para «Dame ideas» (Groq cuenta la cuota por modelo). Vacío: GROQ_MODEL.
        "GROQ_MODEL_IDEAS": os.environ.get("GROQ_MODEL_IDEAS", ""),
        # Razonamiento de los modelos gpt-oss en «Dame ideas» y «Revisa lo que escribí» (low, medium, high).
        # «low» gasta muchos menos tokens de la cuota de Groq. Vacío: el del modelo.
        "GROQ_RAZONAMIENTO": os.environ.get("GROQ_RAZONAMIENTO", "low"),
        # Segundos que se espera a Groq (IA01). La alineación arma la respuesta más larga: tiene el suyo. Tope:
        # 110 s, porque gunicorn y nginx cortan a los 120.
        "IA_TIMEOUT": _segundos("IA_TIMEOUT", 30),
        "IA_TIMEOUT_ALINEACION": _segundos("IA_TIMEOUT_ALINEACION", 90),
    }


def _segundos(nombre, defecto, tope=110):
    valor = (os.environ.get(nombre) or "").strip()
    return min(int(valor), tope) if valor.isdigit() and int(valor) > 0 else defecto


def create_app(config=None):
    """Crea la app. `config` sobrescribe lo leído desde .env (lo usan los tests)."""
    load_dotenv()
    app = Flask(__name__)
    app.config.update(_config_desde_entorno())
    app.config.update(
        # PDFs de programas (T14). En Docker es el volumen montado en /srv/app/uploads.
        UPLOAD_DIR=os.environ.get("UPLOAD_DIR")
        or os.path.join(os.path.dirname(app.root_path), "uploads"),
        MAX_CONTENT_LENGTH=25 * 1024 * 1024,  # = client_max_body_size de nginx; más grande: 413
    )
    if config:
        app.config.update(config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Falta SECRET_KEY: defínela en .env (ver .env.example).")

    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # En producción (https) va en 1; en desarrollo local por http, COOKIE_SEGURA=0 en .env.
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SEGURA", "1") == "1"
        and not app.config.get("TESTING"),
    )

    saltos = int(app.config.get("PROXY_SALTOS") or 0)
    if saltos:
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=saltos, x_proto=saltos, x_host=saltos)

    from . import db

    db.init_app(app)

    from flask_wtf.csrf import CSRFProtect

    CSRFProtect(app)

    from . import auth, errores
    from .admin import bp as admin_bp
    from .eppa import bp as eppa_bp
    from .panel import bp as panel_bp
    from .planes import bp as planes_bp
    from .programas import bp as programas_bp
    from .salud import bp as salud_bp

    auth.init_app(app)
    errores.init_app(app)
    from .services.formato import md_seguro

    from . import horas
    from .services import prompts

    app.jinja_env.filters["md_seguro"] = md_seguro
    app.jinja_env.filters["horas"] = horas.texto
    app.jinja_env.filters["insumos"] = prompts.insumos  # R01: la parte DATOS de un prompt
    from .services.ia import IAS

    app.jinja_env.globals["IAS"] = IAS
    app.register_blueprint(admin_bp)
    app.register_blueprint(eppa_bp)
    app.register_blueprint(panel_bp)
    app.register_blueprint(planes_bp)
    app.register_blueprint(programas_bp)
    app.register_blueprint(salud_bp)

    from .migraciones import comando_migrar

    app.cli.add_command(comando_migrar)

    from .semillas_colegio import comando_cargar_semillas

    app.cli.add_command(comando_cargar_semillas)
    return app
