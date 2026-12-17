"""Elegir IA · M04 – Selector «Responde:» en «Dame ideas» y «Revisa lo que escribí»."""
import re

import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config, _pedir, _sugerencias
from test_t35_accesibilidad import problemas

from app.services import ia


def _radios(html):
    return re.findall(r'<input[^>]*type="radio"[^>]*name="ia"[^>]*value="(\w+)"', html)


def _marcada(html):
    return re.findall(r'<input[^>]*type="radio"[^>]*name="ia"[^>]*value="(\w+)"[^>]*checked', html)


def test_selector_con_las_ofrecidas_y_la_de_la_accion_marcada(app, profe, eppa):  # noqa: F811
    _config(app, "ia_ofrecidas", "groq,claude,gemini")
    _config(app, "ia_proveedor_ayuda", "gemini")
    html = profe.get(f"/eppa/{eppa}/h").data.decode()
    assert re.search(r"<fieldset[^>]*>\s*<legend[^>]*>Responde:</legend>", html)
    assert _radios(html) == ["groq", "claude", "gemini"] and _marcada(html) == ["gemini"]
    assert "Groq (automática)" in html and "Gemini (copiar y pegar)" in html
    assert problemas(html) == []


def test_sin_selector_si_hay_una_sola(app, profe, eppa):  # noqa: F811
    _config(app, "ia_ofrecidas", "chatgpt")
    _config(app, "ia_proveedor_ayuda", "chatgpt")
    html = profe.get(f"/eppa/{eppa}/h").data.decode()
    assert "Responde:" not in html and _radios(html) == []
    assert '<input type="hidden" name="ia" value="chatgpt">' in html


@pytest.mark.parametrize("clave, nombre, url", [("chatgpt", "ChatGPT", "https://chatgpt.com/"),
                                                ("gemini", "Gemini", "https://gemini.google.com/app"),
                                                ("claude", "Claude", "https://claude.ai/new")])
def test_elegir_una_ia_de_copiar(app, profe, eppa, clave, nombre, url):  # noqa: F811
    html = _pedir(profe, eppa, titulo="X", ia=clave).data.decode()   # por defecto, Groq
    assert f"Prompt para {nombre}" in html and f'href="{url}"' in html
    assert _marcada(html) == [clave]                                  # sigue marcada tras pedir
    assert _sugerencias(app) == []                                    # no se llamó a nadie
    r = profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"respuesta": "Tres títulos", "ia": clave},
                   follow_redirects=True)
    assert f"Respuesta de {nombre} guardada" in r.data.decode()
    (s,) = _sugerencias(app)
    assert s["proveedor"] == clave


def test_elegir_groq_aunque_el_defecto_sea_copiar(app, profe, eppa, monkeypatch):  # noqa: F811
    monkeypatch.setitem(ia.ADAPTADORES, "groq", ia.FalsoAdapter)
    _config(app, "ia_proveedor_ayuda", "claude")
    html = _pedir(profe, eppa, titulo="X", ia="groq").data.decode()
    assert "[respuesta falsa]" in html and "Copiar prompt" not in html


def test_ia_inventada_usa_la_de_la_accion(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "gemini")
    html = _pedir(profe, eppa, titulo="X", ia="otra").data.decode()
    assert "Prompt para Gemini" in html


def test_aviso_de_privacidad_nombra_las_ia(app, profe, eppa):  # noqa: F811
    html = _pedir(profe, eppa, "h", "ideas", meta="Juan Pérez Soto necesita apoyo", tarea_autentica="x",
                  ia="chatgpt").data.decode()
    assert "a tu cuenta de Claude, ChatGPT o Gemini" in html
