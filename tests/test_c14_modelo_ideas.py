"""Correcciones IA · C14 – «Dame ideas» con su propio modelo de Groq (GROQ_MODEL_IDEAS).

Groq cuenta los límites por modelo: con un modelo propio, las ideas no gastan la cuota de las revisiones.
Sin GROQ_MODEL_IDEAS, todo usa GROQ_MODEL (como antes).
"""
import pytest
from conftest import login
from test_t09_ia import groq  # noqa: F401  (Groq falso en un servidor local)

from app.services import ia


@pytest.fixture
def modelos(monkeypatch):
    """Fija los modelos antes de crear la app (pedir esta fixture antes de `app`/`groq`)."""
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    monkeypatch.setenv("GROQ_MODEL_IDEAS", "openai/gpt-oss-20b")


def _modelo_usado(app, groq, accion):  # noqa: F811
    with app.app_context():
        ia.pedir(ia.armar_pedido(accion, "x"))
    return groq.ultima["cuerpo"]["model"]


def test_ideas_usa_su_modelo_y_revisar_el_general(modelos, groq, app):  # noqa: F811
    assert _modelo_usado(app, groq, "ideas") == "openai/gpt-oss-20b"
    assert _modelo_usado(app, groq, "revisar") == "openai/gpt-oss-120b"


def test_sin_modelo_de_ideas_se_usa_el_general(monkeypatch, groq, app):  # noqa: F811
    app.config.update(GROQ_MODEL="llama-3.3-70b-versatile", GROQ_MODEL_IDEAS="")
    assert _modelo_usado(app, groq, "ideas") == "llama-3.3-70b-versatile"


def test_admin_muestra_ambos_modelos(modelos, app, client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    html = client.get("/admin/ia").get_data(as_text=True)
    assert "openai/gpt-oss-120b" in html and "openai/gpt-oss-20b" in html and "GROQ_MODEL_IDEAS" in html
