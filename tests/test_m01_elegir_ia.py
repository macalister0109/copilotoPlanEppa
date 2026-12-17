"""Elegir IA · M01 – IA disponibles, las que se ofrecen, `elegir` y `pedir`/`recibir_respuesta` con la IA elegida."""
import pytest
from test_t09_ia import _config

from app.services import ia


def test_catalogo_de_ia():
    assert list(ia.IAS) == ["groq", "claude", "chatgpt", "gemini"]
    assert [d.nombre for d in ia.IAS.values()] == ["Groq", "Claude", "ChatGPT", "Gemini"]
    assert ia.IAS["groq"].automatica and not any(ia.IAS[x].automatica for x in ("claude", "chatgpt", "gemini"))
    assert ia.IAS["claude"].url == "https://claude.ai/new"
    assert ia.IAS["chatgpt"].url == "https://chatgpt.com/"
    assert ia.IAS["gemini"].url == "https://gemini.google.com/app"


@pytest.mark.parametrize("guardado, leido", [("manual", "claude"), ("claude", "claude"), ("chatgpt", "chatgpt"),
                                             ("gemini", "gemini"), ("groq", "groq"), ("inventado", "claude")])
def test_proveedor_de_lee_los_nombres_nuevos_y_el_antiguo(app, bd, guardado, leido):
    _config(app, "ia_proveedor_ayuda", guardado)
    with app.app_context():
        assert ia.proveedor_de("ideas") == leido


@pytest.mark.parametrize("guardado, ofrecidas", [
    (None, ["groq", "claude", "chatgpt", "gemini"]),
    ("gemini,claude", ["claude", "gemini"]),             # en el orden del catálogo
    ("chatgpt, x ,manual", ["claude", "chatgpt"]),       # «manual» es Claude; lo desconocido se ignora
    ("", ["groq", "claude", "chatgpt", "gemini"]),       # nunca queda sin ninguna
])
def test_ofrecidas(app, bd, guardado, ofrecidas):
    if guardado is not None:
        _config(app, "ia_ofrecidas", guardado)
    with app.app_context():
        assert ia.ofrecidas() == ofrecidas


@pytest.mark.parametrize("valor, elegida", [("chatgpt", "chatgpt"), ("groq", "groq"), ("gemini", "claude"),
                                            ("falso", "claude"), ("", "claude"), (None, "claude"), ("x", "claude")])
def test_elegir_solo_entre_las_ofrecidas(app, bd, valor, elegida):
    _config(app, "ia_ofrecidas", "groq,claude,chatgpt")
    _config(app, "ia_proveedor_ayuda", "claude")
    with app.app_context():
        assert ia.elegir("ideas", valor) == elegida


def test_pedir_con_ia_de_copiar_y_pegar_no_llama_a_groq(app, bd, monkeypatch):
    def no_llamar(*a, **k):
        raise AssertionError("no debía llamar a Groq")
    monkeypatch.setattr(ia.OpenAICompatAdapter, "pedir", no_llamar)
    with app.app_context():  # por defecto «Dame ideas» usa Groq
        r = ia.pedir(ia.armar_pedido("ideas", "hola"), proveedor="chatgpt")
    assert r.manual and r.proveedor == "chatgpt" and r.prompt == "hola" and r.aviso == ""


def test_pedir_con_groq_aunque_el_defecto_sea_copiar(app, bd, monkeypatch):
    monkeypatch.setitem(ia.ADAPTADORES, "groq", ia.FalsoAdapter)
    _config(app, "ia_proveedor_ayuda", "gemini")
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "hola"), proveedor="groq")
    assert not r.manual and r.proveedor == "groq" and "hola" in r.texto


def test_sin_proveedor_usa_el_de_la_accion(app, bd):
    _config(app, "ia_proveedor_ayuda", "gemini")
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "hola"))
    assert r.manual and r.proveedor == "gemini"


@pytest.mark.parametrize("proveedor, registrado", [("chatgpt", "chatgpt"), ("gemini", "gemini"), (None, "claude"),
                                                   ("groq", "claude"), ("x", "claude")])
def test_recibir_respuesta_registra_la_ia(app, bd, proveedor, registrado):
    with app.app_context():
        r = ia.recibir_respuesta(ia.armar_pedido("ideas", "p"), "Tres ideas", proveedor=proveedor)
    assert r.ok and r.proveedor == registrado


def test_nombre_de_la_ia():
    assert ia.nombre_ia("chatgpt") == "ChatGPT" and ia.nombre_ia("manual") == "Claude" and ia.nombre_ia("x") == "la IA"


@pytest.mark.parametrize("proveedor, pegada", [("claude", True), ("chatgpt", True), ("gemini", True), ("manual", True),
                                               ("groq", False), ("falso", False), ("x", False), (None, False)])
def test_es_pegada(proveedor, pegada):
    assert ia.es_pegada(proveedor) is pegada
