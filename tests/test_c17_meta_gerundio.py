"""C17 – La revisión de la meta (sección H) no inventa partes faltantes ni pide agregados fuera de la fórmula.

Caso real: la meta decía «usando secuencias…» y «Demostrando perseverancia…», y el copiloto respondió que
no había gerundio y pidió agregar el OA y el nivel de autenticidad dentro de la meta.
"""
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.services import prompts


def _texto_h(app):
    with app.app_context():
        texto, versiones = prompts.armar("revisar", seccion="H", tipo="EMTP", datos="x")
    return texto, versiones


def test_pide_citar_la_palabra_antes_de_decir_que_falta(app, semillas):  # noqa: F811
    texto, _ = _texto_h(app)
    assert "cita la palabra exacta" in texto
    assert "solo di que falta si de verdad no aparece" in texto


def test_usando_es_gerundio_debil_no_faltante(app, semillas):  # noqa: F811
    texto, _ = _texto_h(app)
    assert "«usando»" in texto and "gerundio débil" in texto


def test_no_pide_oa_ni_nivel_de_autenticidad_en_la_meta(app, semillas):  # noqa: F811
    texto, versiones = _texto_h(app)
    assert "No pidas agregar a la meta el OA" in texto
    assert "ni el nivel de autenticidad" in texto
    assert versiones["seccion_H"] == 3
