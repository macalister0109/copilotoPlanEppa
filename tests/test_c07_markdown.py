"""Correcciones IA · T07 – Las respuestas se muestran como markdown seguro (markdown + bleach)."""
import re

from eppa_programacion import eppa_pbd, rubrica_pbd  # noqa: F401
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401

from app.services.formato import md_seguro


def test_negrita_y_listas():
    html = str(md_seguro("**Opción 1**: usar diagramas\nOpciones:\n- uno\n- *dos*"))
    assert "<strong>Opción 1</strong>" in html
    assert "<ul>" in html and "<li>uno</li>" in html and "<em>dos</em>" in html
    assert "**" not in html


def test_script_y_atributos_se_eliminan():
    html = str(md_seguro('Hola <script>alert(1)</script> <a href="javascript:x()">clic</a> '
                         '<img src=x onerror=alert(1)> [enlace](javascript:alert(1))'))
    assert "<script" not in html and "<a" not in html and "<img" not in html and "onerror" not in html
    assert "javascript:" not in html.split("[enlace]")[0]


def test_solo_etiquetas_permitidas():
    html = str(md_seguro("# Título\n\n> cita\n\n`código`"))
    assert "<h1" not in html and "<blockquote" not in html and "<code" not in html


def test_vacio():
    assert str(md_seguro("")) == "" and str(md_seguro(None)) == ""


def test_panel_muestra_negrita(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["**Opción 1**: un diagrama de flujo.\n<script>alert(1)</script>"]
    html = profe.post(f"/eppa/{eppa_pbd}/ia/h/ideas", data={
        "meta": "Diseñar un sistema.", "tarea_autentica": "Turnos.", "confirmado_pii": "1"}).get_data(as_text=True)
    assert "<strong>Opción 1</strong>" in html
    assert "<script>alert(1)</script>" not in html
    # R03: la conversación viaja cruda (escapada) en el campo oculto de «Pide un ajuste»; lo visible va en HTML.
    visible = re.sub(r'name="conversacion" value="[^"]*"', "", html)
    assert "**Opción 1**" not in visible
