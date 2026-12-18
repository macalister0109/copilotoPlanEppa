"""W09a: «Dame ideas» para un campo muestra los botones para llevar la idea con todas las IA (no solo Groq), y
las filas existentes de I, J y K también son destino."""
import re

import pytest
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_r02_idea_al_campo import LISTA, _bloque, _ideas
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _filas
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.db import consultar


def _form_pegar(html):
    """La etiqueta <form> del cuadro para pegar la respuesta."""
    m = re.search(r'<form[^>]*>(?:(?!</form>).)*name="respuesta"', html, re.S)
    return re.match(r"<form[^>]*>", m.group(0)).group(0) if m else ""


def _ocultos(html):
    m = re.search(r'<form[^>]*>((?:(?!</form>).)*name="respuesta")', html, re.S)
    return dict(re.findall(r'type="hidden" name="(\w+)" value="([^"]*)"', m.group(1))) if m else {}


# --- Copiar y pegar -----------------------------------------------------------------------------------

def test_pegar_ideas_para_un_campo_muestra_los_botones(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"ia": "claude", "campo": "sello_marista"}
                      ).get_data(as_text=True)
    assert _ideas(html) == []  # antes de pegar, nada que llevar
    form = _form_pegar(html)
    assert "data-ia-guardar" not in form and "#ayuda-ia" in form  # se envía sin fetch: vuelve con botones
    assert _ocultos(html)["campo"] == "sello_marista" and _ocultos(html)["llevar"] == "1"

    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"ia": "claude", "campo": "sello_marista", "llevar": "1",
                                                         "respuesta": LISTA}).get_data(as_text=True)
    assert 'data-ia-destino="sello_marista"' in _bloque(html)
    assert "Llevar una idea a «Cómo se viven en la unidad»" in html
    ideas = _ideas(html)
    assert [m for m, _ in ideas] == ["reemplazar", "agregar"] * 3
    assert ideas[2][1] == "Trabajo en equipo con roles rotativos."
    assert "js/insertar_idea.js" in html and problemas(html) == []
    with app.app_context():
        assert consultar("SELECT proveedor, accion FROM sugerencia_ia") == [{"proveedor": "claude",
                                                                            "accion": "ideas"}]


def test_pegar_sin_campo_de_destino_sigue_como_antes(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"ia": "claude", "campo": "rasgos_sel"}  # casillas
                      ).get_data(as_text=True)
    assert "data-ia-guardar" in _form_pegar(html) and "llevar" not in _ocultos(html)
    html = profe.post(f"/eppa/{eppa}/ia/g/revisar", data={"ia": "claude", "campo": "sello_marista"}
                      ).get_data(as_text=True)
    assert "data-ia-guardar" in _form_pegar(html)  # «Revisa lo que escribí» no lleva nada a un campo


def test_el_servidor_no_confia_en_el_campo_del_navegador(app, profe, eppa):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"ia": "claude", "campo": "rasgos_sel", "llevar": "1",
                                                         "respuesta": LISTA}).get_data(as_text=True)
    assert _ideas(html) == [] and "roles rotativos" in html  # se muestra, pero sin botones


def test_pegar_vacio_vuelve_a_ofrecer_el_prompt(app, profe, eppa):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/ia/h/ideas", data={"ia": "claude", "campo": "meta", "llevar": "1",
                                                         "respuesta": "  "}).get_data(as_text=True)
    assert "Pega la respuesta antes de guardar" in html and _ocultos(html).get("llevar") == "1"
    assert _ideas(html) == []


# --- Filas de I, J y K ----------------------------------------------------------------------------------

@pytest.mark.parametrize("slug, filas, campo, destino, nombre", [
    ("i", [{"id": "", "texto": "Uno"}, {"id": "", "texto": "Dos"}], "texto-1", "texto-1", "Meta parcial 2"),
    ("j", [{"id": "", "descripcion": "Diagrama", "meta": "", "horas": "2"}], "horas-0", "descripcion-0",
     "Actividad 1"),
])
def test_fila_existente_con_groq(app, profe, eppa, groq_guion, slug, filas, campo, destino, nombre):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/{slug}/ideas", data={"campo": campo, **_filas(filas)}
                      ).get_data(as_text=True)
    assert f'data-ia-destino="{destino}"' in _bloque(html)
    assert f'id="{destino}"' in html  # el campo existe en la página
    assert f"Llevar una idea a «{nombre}»" in html and len(_ideas(html)) == 6


def test_fila_existente_en_copiar_y_pegar(app, profe, eppa):  # noqa: F811
    datos = {"ia": "claude", "campo": "que_evalua-0",
             **_filas([{"id": "", "proposito": "formativa", "instrumento": "Rúbrica", "actividad": "",
                        "que_evalua": "El diagrama"}])}
    html = profe.post(f"/eppa/{eppa}/ia/k/ideas", data=datos).get_data(as_text=True)
    assert _ocultos(html)["campo"] == "que_evalua-0"
    html = profe.post(f"/eppa/{eppa}/ia/k/ideas", data={"ia": "claude", "campo": "que_evalua-0", "llevar": "1",
                                                         "respuesta": LISTA}).get_data(as_text=True)
    assert 'data-ia-destino="que_evalua-0"' in _bloque(html) and len(_ideas(html)) == 6


def test_fila_nueva_sin_botones(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/i/ideas", data={"campo": "texto-1", **_filas([{"id": "", "texto": "Uno"}])}
                      ).get_data(as_text=True)
    assert _ideas(html) == []  # la fila 2 todavía no existe
