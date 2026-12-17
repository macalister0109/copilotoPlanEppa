"""Elegir IA · M05 – Selector en la revisión de alineación y en los instrumentos (estructurado solo con Groq)."""
import re

import pytest
from test_i03_esquemas_instrumentos import RUBRICA
from test_i04_generar_instrumento import _url, evaluacion  # noqa: F401
from test_i04_generar_instrumento import _pegar as _pegar_instrumento
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config, _sugerencias
from test_t30_revision_ia import _respuesta, rubrica  # noqa: F401
from test_t35_accesibilidad import problemas

from app.eppa import instrumentos as ins
from app.eppa import modelo as m
from app.eppa import revision_ia as rev


def _marcada(html):
    return re.findall(r'<input[^>]*type="radio"[^>]*name="ia"[^>]*value="(\w+)"[^>]*checked', html)


# --- Revisión de alineación ---------------------------------------------------------------

def test_revision_tiene_selector_con_su_ia_por_defecto(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_revision", "gemini")
    html = profe.get(f"/eppa/{eppa}/revision").data.decode()
    form = html[html.index(f'action="/eppa/{eppa}/revision#ayuda-ia"'):]
    form = form[:form.index("</form>")]
    assert "Responde:" in form and _marcada(form) == ["gemini"]
    assert problemas(html) == []


def test_revision_con_chatgpt(app, profe, eppa, rubrica):  # noqa: F811
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Programar un juego", "tarea_autentica": "Kiosco"})
    html = profe.post(f"/eppa/{eppa}/revision", data={"ia": "chatgpt"}).data.decode()
    assert "Prompt para ChatGPT" in html and "&#34;eslabones&#34;" in html  # el esquema va en el prompt
    assert "Revisión de alineación: prompt para copiar" in html
    r = profe.post(f"/eppa/{eppa}/revision", data={"respuesta": _respuesta(rubrica), "ia": "chatgpt"},
                   headers={"Accept": "application/json"})
    assert r.get_json()["ok"]
    assert _sugerencias(app)[-1]["proveedor"] == "chatgpt"


def test_revision_estructurada_solo_con_groq(app, profe, eppa, catalogo, rubrica):  # noqa: F811
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Programar un juego", "tarea_autentica": "Kiosco"})
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        assert rev.armar_pedido(e, catalogo["profe"], proveedor="groq").estructurado
        assert not rev.armar_pedido(e, catalogo["profe"], proveedor="gemini").estructurado


# --- Instrumentos --------------------------------------------------------------------------

def test_instrumento_tiene_selector(app, profe, eppa, evaluacion):  # noqa: F811
    _config(app, "ia_proveedor_instrumento", "chatgpt")
    html = profe.get(_url(eppa, evaluacion)).data.decode()
    assert "Responde:" in html and _marcada(html) == ["chatgpt"]
    assert problemas(html) == []


@pytest.mark.parametrize("clave, nombre", [("gemini", "Gemini"), ("claude", "Claude")])
def test_instrumento_con_ia_de_copiar(app, profe, eppa, evaluacion, clave, nombre):  # noqa: F811
    html = profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "rubrica", "ia": clave}).data.decode()
    assert f"Prompt para {nombre}" in html and "Instrumento: prompt para copiar" in html
    assert re.search(rf'name="ia" value="{clave}"', html)
    r = profe.post(_url(eppa, evaluacion, "/respuesta?tipo=rubrica"),
                   data={"respuesta": _pegar_texto(RUBRICA), "ia": clave}, headers={"Accept": "application/json"})
    assert r.get_json()["ok"]
    assert _sugerencias(app)[-1]["proveedor"] == clave


def test_instrumento_estructurado_solo_con_groq(app, eppa, evaluacion, catalogo):  # noqa: F811
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        ev = ins.evaluacion(eppa, evaluacion)
        assert ins.armar_pedido(e, ev, "rubrica", catalogo["profe"], proveedor="groq").estructurado
        assert not ins.armar_pedido(e, ev, "rubrica", catalogo["profe"], proveedor="chatgpt").estructurado


def _pegar_texto(datos):
    import json
    return "```json\n" + json.dumps(datos, ensure_ascii=False) + "\n```"

