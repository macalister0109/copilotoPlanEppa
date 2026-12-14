"""C16 – Después de usar la IA, «Guardar» y «Guardar y seguir» guardan y avanzan.

El formulario de la sección no tenía `action`: tras «Dame ideas» o «Revisa lo que escribí» la página
quedaba en /eppa/<id>/ia/<slug>/<accion> y «Guardar y seguir» volvía a pedirle a la IA (y gastaba una
consulta) en vez de avanzar.
"""
import re

from test_t09_ia import _config
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar

BC = {"titulo": "De la idea al algoritmo: organizando al voluntariado", "duracion_horas": "20"}


def _accion_del_formulario(html):
    form = re.search(r"<form[^>]*data-autoguardado[^>]*>", html).group(0)
    accion = re.search(r'\baction="([^"]+)"', form)
    return accion.group(1) if accion else None


def test_formulario_apunta_a_guardar_tras_usar_la_ia(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "falso")
    html = profe.post(f"/eppa/{eppa}/ia/bc/revisar", data=BC).get_data(as_text=True)
    assert "[respuesta falsa]" in html
    assert _accion_del_formulario(html) == f"/eppa/{eppa}/bc"


def test_guardar_y_seguir_tras_la_ia_avanza_sin_llamar_a_la_ia(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "falso")
    html = profe.post(f"/eppa/{eppa}/ia/bc/revisar", data=BC).get_data(as_text=True)
    r = profe.post(_accion_del_formulario(html), data={**BC, "seguir": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/h")
    with app.app_context():
        assert len(consultar("SELECT id FROM sugerencia_ia")) == 1  # solo la revisión pedida


def test_formulario_apunta_a_guardar_en_la_pagina_normal(profe, eppa):  # noqa: F811
    assert _accion_del_formulario(profe.get(f"/eppa/{eppa}/bc").get_data(as_text=True)) == f"/eppa/{eppa}/bc"
