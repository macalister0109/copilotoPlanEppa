"""N01 – «Dame ideas» para el campo donde está el cursor, coherentes con lo ya planificado (CA 1–5)."""
import json

import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _filas, _metas
from test_t27_botones_ia import _config, _pedir, _sugerencias

from app.services import prompts

SOLO = "Las ideas son SOLO para"
COHERENCIA_REVISAR = ("Revisa también que lo escrito sea coherente con la meta, las metas parciales y las "
                      "actividades de DATOS")


@pytest.fixture
def falso(app):
    _config(app, "ia_proveedor_ayuda", "falso")


def _prompt(r):
    return r.get_data(as_text=True)


G_LLENA = {"enfasis_sel": ["Autonomía"], "enfasis_detalle": "Debates", "rasgos_sel": ["Presencia"],
           "sello_marista": "Trabajo en equipo", "aprendizaje_de_todos": "Tutoría entre pares"}


def test_campo_con_cursor_en_g(app, profe, eppa, falso):  # noqa: F811
    html = _prompt(_pedir(profe, eppa, "g", "ideas", campo="sello_marista", sello_marista="Oración inicial"))
    assert "Campo a trabajar: «Cómo se viven en la unidad» (sección G)" in html
    assert "Oración inicial" in html
    assert "Las ideas son SOLO para «Cómo se viven en la unidad»" in html
    # El bloque va después de DATOS: es lo último que lee la IA.
    assert html.index("=== DATOS ===") < html.index(SOLO)
    for palabra in ("meta de aprendizaje", "tarea auténtica", "meta parcial", "actividad"):
        assert palabra in html.split(SOLO)[1]


def test_sin_cursor_primer_campo_vacio(app, profe, eppa, falso):  # noqa: F811
    html = _prompt(_pedir(profe, eppa, "g", "ideas", sello_marista="Algo"))
    assert "Campo a trabajar: «Competencia para el aprendizaje (énfasis colegial)» (sección G)" in html
    datos = {**G_LLENA, "enfasis_detalle": "", "sello_marista": "Algo"}
    html = _prompt(_pedir(profe, eppa, "g", "ideas", campo="no_existe", **datos))
    assert "Campo a trabajar: «Cómo se trabaja» (sección G)" in html


def test_campo_de_otra_seccion_es_sin_cursor(app, profe, eppa, falso):  # noqa: F811
    html = _prompt(_pedir(profe, eppa, "g", "ideas", campo="meta", **{**G_LLENA, "rasgos_sel": []}))
    assert "Campo a trabajar: «Rasgos del estilo marista» (sección G)" in html


def test_todo_lleno_es_la_seccion(app, profe, eppa, falso):  # noqa: F811
    html = _prompt(_pedir(profe, eppa, "g", "ideas", **G_LLENA))
    assert "Campo a trabajar" not in html and SOLO not in html
    assert "coherentes entre sí y con el resto de la EPPA" in html  # igual pide coherencia


def test_fila_de_actividad(app, profe, eppa, falso):  # noqa: F811
    profe.post(f"/eppa/{eppa}/i", data=_filas([{"id": "", "texto": "Comprende algoritmos"},
                                               {"id": "", "texto": "Programa condicionales"}]))
    m1, m2 = (m["id"] for m in _metas(app, eppa))
    filas = _filas([{"id": "", "descripcion": "Diagrama de flujo", "meta": str(m1), "horas": "2"},
                    {"id": "", "descripcion": "Pseudocódigo", "meta": str(m1), "horas": "2"},
                    {"id": "", "descripcion": "Juego con condicionales", "meta": str(m2), "horas": "3,5"}])
    html = _prompt(_pedir(profe, eppa, "j", "ideas", campo="descripcion-2", **filas))
    assert "Campo a trabajar: Actividad 3 (sección J)" in html
    linea = html.split("Campo a trabajar: Actividad 3 (sección J)")[1].split("\n\n")[0]
    assert "Juego con condicionales" in linea and "meta parcial 2" in linea and "3,5 h" in linea
    assert "Las ideas son SOLO para «Actividad 3»" in html
    assert "continúa las filas anteriores sin repetirlas" in html
    assert "meta parcial 2" in html.split(SOLO)[1]


def test_fila_nueva_y_otras_listas(app, profe, eppa, falso):  # noqa: F811
    html = _prompt(_pedir(profe, eppa, "i", "ideas", campo="texto-1",
                          **_filas([{"id": "", "texto": "Comprende algoritmos"}, {"id": "", "texto": ""}])))
    assert "Campo a trabajar: Meta parcial 2 (nueva) (sección I)" in html
    html = _prompt(_pedir(profe, eppa, "k", "ideas", campo="que_evalua-0"))
    assert "Campo a trabajar: Evaluación 1 (nueva) (sección K)" in html  # sin filas: la primera
    html = _prompt(_pedir(profe, eppa, "i", "ideas", campo="texto-9",
                          **_filas([{"id": str(m["id"]), "texto": m["texto"]} for m in _metas(app, eppa)])))
    assert "Campo a trabajar" not in html  # fila que no existe y la lista tiene filas: la sección


def test_revisar_no_lleva_campo_pero_si_coherencia(app, profe, eppa, falso):  # noqa: F811
    html = _prompt(_pedir(profe, eppa, "g", "revisar", campo="sello_marista", sello_marista="Algo"))
    assert "Campo a trabajar" not in html and SOLO not in html
    assert COHERENCIA_REVISAR in html


def test_copiar_y_pegar_lleva_el_bloque(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = _prompt(_pedir(profe, eppa, "g", "ideas", campo="sello_marista", ia="claude"))
    assert "Las ideas son SOLO para «Cómo se viven en la unidad»" in html


def test_version_del_armado(app, profe, eppa, falso):  # noqa: F811
    assert prompts.VERSION_ARMADO >= 3  # N01 la subió a 3; W01, a 4
    _pedir(profe, eppa, "g", "ideas", campo="sello_marista")
    (s,) = _sugerencias(app)
    assert json.loads(s["prompt_versiones"])["armado"] == prompts.VERSION_ARMADO
