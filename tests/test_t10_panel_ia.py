"""T10 – Panel de IA: respuesta de Groq o "copiar prompt" con cuadro para pegar (C15)."""
import pathlib
import re

import pytest
from flask import render_template_string

from app.services.ia import Respuesta

RAIZ = pathlib.Path(__file__).resolve().parent.parent / "app"
PLANTILLA = ('{% from "_panel_ia.html" import panel_ia %}'
             '{{ panel_ia(respuesta, url_guardar="/guardar/7", id="p1") }}')


def _render(app, respuesta):
    with app.test_request_context():
        return render_template_string(PLANTILLA, respuesta=respuesta)


def _manual(**kw):
    datos = dict(ok=False, proveedor="manual", manual=True, prompt="=== INSTRUCCIONES ===\nHola")
    datos.update(kw)
    return Respuesta(**datos)


# --- Modo copiar prompt ---------------------------------------------------------------

def test_manual_muestra_prompt_copiar_y_abrir_claude(app):
    html = _render(app, _manual())
    assert re.search(r"<textarea[^>]*readonly[^>]*>=== INSTRUCCIONES ===\nHola</textarea>", html)
    assert "data-ia-copiar" in html and ">Copiar prompt<" in html
    assert re.search(r'<a[^>]*href="https://claude.ai/new"[^>]*target="_blank"', html)
    assert 'rel="noopener noreferrer"' in html


def test_manual_tiene_cuadro_para_pegar_que_funciona_sin_js(app):
    html = _render(app, _manual())
    assert re.search(r'<form[^>]*method="post"[^>]*action="/guardar/7"', html)
    assert 'data-ia-guardar' in html
    assert re.search(r'<textarea[^>]*name="respuesta"', html)
    assert 'name="csrf_token"' in html
    assert "Pega aquí la respuesta" in html
    assert 'aria-live="polite"' in html


def test_aviso_cuando_groq_fallo(app):
    html = _render(app, _manual(proveedor="groq", estado="error",
                                aviso="Groq tardó demasiado en responder. Copia el prompt y pégalo en Claude."))
    assert "Groq tardó demasiado" in html and "alert-warning" in html


def test_sin_aviso_cuando_la_accion_es_manual(app):
    assert "alert-warning" not in _render(app, _manual())


def test_prompt_y_respuesta_se_escapan(app):
    html = _render(app, _manual(prompt="</textarea><script>alert(1)</script>"))
    assert "<script>alert(1)" not in html
    assert "&lt;/textarea&gt;&lt;script&gt;" in html


def test_ids_distintos_para_varios_paneles(app):
    with app.test_request_context():
        html = render_template_string(
            '{% from "_panel_ia.html" import panel_ia %}'
            '{{ panel_ia(r, url_guardar="/a", id="uno") }}{{ panel_ia(r, url_guardar="/b", id="dos") }}',
            r=_manual())
    ids = re.findall(r'id="([^"]+)"', html)
    assert len(ids) == len(set(ids))


# --- Respuesta automática --------------------------------------------------------------

def test_groq_muestra_la_respuesta_sin_cuadro_de_copia(app):
    html = _render(app, Respuesta(ok=True, proveedor="groq", texto="Idea 1 <b>x</b>\nIdea 2",
                                  modelo="openai/gpt-oss-120b", estado="ok"))
    # Markdown seguro (correcciones IA, T07): las etiquetas fuera de la lista blanca se quitan.
    assert "Idea 1 x<br>" in html and "Idea 2" in html and "<b>" not in html
    assert "data-ia-copiar" not in html and 'name="respuesta"' not in html


def test_respuesta_cortada_avisa(app):
    html = _render(app, Respuesta(ok=True, proveedor="groq", texto="Idea 1", estado="cortada"))
    assert "quedó cortada" in html


def test_errores_de_validacion_se_listan(app):
    html = _render(app, Respuesta(ok=False, proveedor="groq", texto="{}", estado="error",
                                  errores=["objetivos: falta este campo"]))
    assert "objetivos: falta este campo" in html and "alert-danger" in html


# --- Contrato JSON con el JS ----------------------------------------------------------------

def test_a_json():
    r = Respuesta(ok=False, proveedor="manual", texto="x", errores=["e1"], prompt="secreto largo")
    assert r.a_json() == {"ok": False, "texto": "x", "errores": ["e1"]}


# --- JavaScript ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def js():
    return (RAIZ / "static" / "js" / "panel_ia.js").read_text(encoding="utf-8")


def test_js_envia_csrf_y_usa_portapapeles_con_respaldo(js):
    assert "X-CSRFToken" in js and 'meta[name="csrf-token"]' in js
    assert "navigator.clipboard" in js and ".select()" in js


def test_js_no_inserta_html(js):
    """Lo pegado viene de afuera: se muestra con textContent, nunca como HTML."""
    assert "textContent" in js
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", js)


def test_macro_incluye_el_script(app):
    assert "js/panel_ia.js" in _render(app, _manual())
