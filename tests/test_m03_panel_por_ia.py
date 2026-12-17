"""Elegir IA · M03 – Panel de copiar y pegar según la IA elegida (nombre, enlace, textos), y la caída de Groq."""
import json
import re

import pytest
from test_t10_panel_ia import _manual, _render
from test_t18b_aprobacion import EMTP, preparar  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar
from app.services import ia

def _pagina(html):
    """El panel es un fragmento: el chequeo de accesibilidad pide una página con idioma y un h1."""
    return f'<!DOCTYPE html><html lang="es-CL"><head><title>t</title></head><body><main><h1>t</h1>{html}</main></body></html>'


DESTINOS = [("claude", "Claude", "https://claude.ai/new"), ("chatgpt", "ChatGPT", "https://chatgpt.com/"),
            ("gemini", "Gemini", "https://gemini.google.com/app")]


@pytest.mark.parametrize("clave, nombre, url", DESTINOS)
def test_panel_de_una_ia(app, clave, nombre, url):
    html = _render(app, _manual(proveedor=clave))
    assert f"2. Ábrelo en {nombre} y pégalo." in html
    assert f"Prompt para {nombre}" in html and f"Pega aquí la respuesta de {nombre}" in html
    assert re.search(rf'<a[^>]*href="{re.escape(url)}"[^>]*>Abrir {nombre} ↗</a>', html)
    assert f'data-ia-listo="Copiado. Ahora ábrelo en {nombre} y pégalo."' in html
    assert re.search(rf'<input type="hidden" name="ia" value="{clave}">', html)
    assert html.count("Abrir ") == 1
    assert problemas(_pagina(html)) == []


def test_valor_antiguo_manual_es_claude(app):
    html = _render(app, _manual(proveedor="manual"))
    assert "Prompt para Claude" in html and 'name="ia" value="claude"' in html


def test_caida_de_groq_ofrece_las_ia_de_copiar(app):
    r = _manual(proveedor="groq", aviso="Groq tardó demasiado. Copia el prompt y pégalo en otra IA.",
                destinos=["claude", "gemini"])
    html = _render(app, r)
    assert "2. Ábrelo en Claude o Gemini y pégalo." in html and "Prompt para copiar" in html
    assert "Abrir Claude ↗" in html and "Abrir Gemini ↗" in html and "ChatGPT" not in html
    assert re.search(r'<select[^>]*name="ia"[^>]*id="p1-ia"', html)
    assert '<label class="form-label small" for="p1-ia">¿De qué IA es la respuesta?</label>' in html
    assert problemas(_pagina(html)) == []


def test_pedir_deja_los_destinos(app, bd, monkeypatch):
    from test_t09_ia import _config
    _config(app, "ia_ofrecidas", "groq,chatgpt,gemini")
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "hola"), proveedor="chatgpt")
        assert r.para_pegar() == ["chatgpt"]
        app.config["OPENAI_COMPAT_API_KEY"] = ""  # Groq sin clave: cae a copiar y pegar
        r = ia.pedir(ia.armar_pedido("ideas", "hola"), proveedor="groq")
    assert r.manual and r.para_pegar() == ["chatgpt", "gemini"]


def test_para_pegar_sin_datos_es_claude():
    assert ia.Respuesta(ok=False, proveedor="groq", manual=True).para_pegar() == ["claude"]



def test_extraccion_registra_la_ia_pegada(app, client, preparar):  # noqa: F811
    """La extracción (admin) también guarda de qué IA viene lo pegado."""
    p = preparar()  # extrae una vez (sin decir la IA: queda como Claude)
    r = client.post(f"/programas/tramos/{p['id']}/extraer", data={"respuesta": json.dumps(EMTP), "ia": "gemini"},
                    headers={"Accept": "application/json"})
    assert r.get_json()["ok"]
    with app.app_context():
        assert [f["proveedor"] for f in consultar("SELECT proveedor FROM sugerencia_ia ORDER BY id")] == [
            "claude", "gemini"]
