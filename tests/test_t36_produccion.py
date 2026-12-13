"""T36 (adelantado) – Listo para el VPS: proxy, compose de producción e imagen."""
import re
from pathlib import Path

from app import create_app

RAIZ = Path(__file__).resolve().parent.parent
PROD = (RAIZ / "docker-compose.prod.yml").read_text(encoding="utf-8")


def _esquema_visto(cfg):
    app = create_app(cfg)

    @app.get("/_esquema")
    def _esquema():
        from flask import request
        return f"{request.scheme}|{request.remote_addr}"

    return app.test_client().get(
        "/_esquema", headers={"X-Forwarded-Proto": "https", "X-Forwarded-For": "200.1.2.3"},
        environ_base={"REMOTE_ADDR": "127.0.0.1"},
    ).data.decode()


def test_detras_de_nginx_respeta_https_y_ip_real(bd_test):
    assert _esquema_visto(dict(bd_test, PROXY_SALTOS=1)) == "https|200.1.2.3"


def test_sin_proxy_no_cree_cabeceras_falsificables(bd_test):
    assert _esquema_visto(dict(bd_test, PROXY_SALTOS=0)) == "http|127.0.0.1"


# --- docker-compose.prod.yml ----------------------------------------------------

def _bloque(servicio):
    m = re.search(rf"^  {servicio}:\n((?:    .*\n|\s*\n)+)", PROD, re.M)
    assert m, f"falta el servicio {servicio}"
    return m.group(1)


def test_bd_no_publica_puertos():
    """Docker se salta ufw: un puerto publicado de MariaDB queda abierto a internet."""
    assert "ports:" not in _bloque("bd")


def test_app_escucha_solo_en_localhost():
    puertos = re.findall(r'-\s*"([^"]+)"', _bloque("app").split("ports:")[1].split(":\n")[0])
    assert puertos and all(p.startswith("127.0.0.1:") for p in puertos)


def test_app_no_usa_root_de_la_bd():
    assert "MARIADB_USER" in _bloque("bd")
    assert "DB_ROOT_PASSWORD" not in _bloque("app")


def test_imagen_usa_gunicorn_y_no_root():
    dockerfile = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert "gunicorn" in dockerfile and "flask run" not in dockerfile
    assert re.search(r"^USER\s+(?!root)\w+", dockerfile, re.M)


def test_env_no_entra_a_la_imagen():
    ignorados = (RAIZ / ".dockerignore").read_text(encoding="utf-8").split()
    assert ".env" in ignorados and ".git" in ignorados
