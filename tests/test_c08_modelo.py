"""Correcciones IA · T08 – Modelo configurable en .env (GROQ_MODEL) y trazabilidad de cada sugerencia."""
import json

import pytest
from test_t09_ia import _config, groq  # noqa: F401  (Groq falso en un servidor local)

from app import create_app
from app.db import consultar_uno
from app.services import ia, prompts


@pytest.fixture
def modelo_env(monkeypatch):
    """Fija GROQ_MODEL antes de crear la app (pedir esta fixture antes de `app`/`groq`)."""
    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    return "llama-3.3-70b-versatile"


def test_groq_model_cambia_el_modelo_de_la_llamada(modelo_env, groq, app):  # noqa: F811
    assert app.config["GROQ_MODEL"] == modelo_env
    with app.app_context():
        ia.pedir(ia.armar_pedido("ideas", "x"))
    assert groq.ultima["cuerpo"]["model"] == modelo_env


def test_la_tabla_config_ya_no_manda(modelo_env, groq, app):  # noqa: F811
    _config(app, "ia_modelo", "otro-modelo")
    with app.app_context():
        ia.pedir(ia.armar_pedido("ideas", "x"))
    assert groq.ultima["cuerpo"]["model"] == modelo_env


def test_modelo_por_defecto(monkeypatch, bd_test):
    monkeypatch.setenv("GROQ_MODEL", "")
    assert create_app(bd_test).config["GROQ_MODEL"] == "openai/gpt-oss-120b"


def test_admin_muestra_el_modelo_sin_editarlo(modelo_env, app, client, crear_usuario):
    from conftest import login
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    html = client.get("/admin/ia").get_data(as_text=True)
    assert modelo_env in html and "GROQ_MODEL" in html
    assert 'name="ia_modelo"' not in html


def test_sugerencia_guarda_modelo_y_version_del_armado(groq, app, crear_usuario):  # noqa: F811
    uid = crear_usuario(email="p@colegio.cl")
    with app.app_context():
        pedido = ia.armar_pedido("ideas", "x", versiones={"sistema_base": 1})
        pedido.contexto = {"usuario_id": uid}
        ia.pedir(pedido)
        fila = consultar_uno("SELECT modelo, prompt_versiones FROM sugerencia_ia")
    assert fila["modelo"] == "openai/gpt-oss-120b"
    assert json.loads(fila["prompt_versiones"])["armado"] == prompts.VERSION_ARMADO
