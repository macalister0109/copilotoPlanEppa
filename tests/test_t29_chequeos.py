"""T29 – Chequeos deterministas de la EPPA, sin costo, antes de la revisión con IA (C19)."""
import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.eppa import chequeos
from app.eppa import modelo as m


def _chequeos(app, eppa, catalogo):  # noqa: F811
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        return chequeos.chequear(e)


def _mensajes(lista):
    return " | ".join(f"{c['seccion']}: {c['mensaje']}" for c in lista)


def _completar(app, eppa):  # noqa: F811
    """Deja todas las secciones completas y bien enlazadas (8 h en total)."""
    with app.app_context():
        oa = consultar_uno("SELECT id FROM objetivo WHERE codigo = 'OA 1'")["id"]
        ae = consultar_uno("SELECT id FROM aprendizaje_esperado WHERE codigo = '1.1'")["id"]
        ejecutar("INSERT INTO eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id) VALUES (%s, %s, %s)",
                 (eppa, oa, ae))
        ejecutar("UPDATE eppa SET contenido_declarativo = 'x', titulo = 'x', duracion_horas = 8, meta = 'x', "
                 "tarea_autentica = 'x', estrategias_sel = '[\"ABP\"]', estrategia = 'x', "
                 "enfasis_sel = '[\"Autonomía\"]', rasgos_sel = '[\"Presencia\"]', sello_marista = 'x', "
                 "aprendizaje_de_todos = 'x', descripcion = 'x', materiales = 'x' WHERE id = %s", (eppa,))
        meta = ejecutar("INSERT INTO eppa_meta_parcial (eppa_id, orden, texto) VALUES (%s, 1, 'M1')", (eppa,))
        act = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, meta_parcial_id, descripcion, horas) "
                       "VALUES (%s, 1, %s, 'A1', 8)", (eppa, meta))
        ejecutar("INSERT INTO eppa_evaluacion (eppa_id, actividad_id, proposito, instrumento) "
                 "VALUES (%s, %s, 'formativa', 'Rúbrica')", (eppa, act))
    return {"meta": meta, "act": act, "oa": oa}


def test_eppa_nueva_lista_lo_que_falta(app, eppa, catalogo):  # noqa: F811
    lista = _chequeos(app, eppa, catalogo)
    secciones = [c["seccion"] for c in lista if c["bloquea"]]
    assert secciones == ["f", "bc", "h", "i", "d", "j", "k", "g", "elm"]  # en el orden del asistente
    texto = _mensajes(lista)
    assert "Título" in texto and "Duración" in texto
    assert "Elige al menos un OA" in texto


def test_completa_sin_observaciones(app, eppa, catalogo):  # noqa: F811
    _completar(app, eppa)
    assert _chequeos(app, eppa, catalogo) == []


def test_opcionales_no_bloquean(app, eppa, catalogo):  # noqa: F811
    _completar(app, eppa)
    with app.app_context():
        ejecutar("UPDATE eppa SET anexos = NULL, enfasis_detalle = NULL WHERE id = %s", (eppa,))
    assert _chequeos(app, eppa, catalogo) == []


def test_enlaces_rotos(app, eppa, catalogo):  # noqa: F811
    ids = _completar(app, eppa)
    with app.app_context():
        ejecutar("INSERT INTO eppa_meta_parcial (eppa_id, orden, texto) VALUES (%s, 2, 'M2 sola')", (eppa,))
        ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, descripcion) VALUES (%s, 2, 'A2 suelta')", (eppa,))
        ejecutar("INSERT INTO eppa_evaluacion (eppa_id, proposito, instrumento) VALUES (%s, 'sumativa', 'Rúbrica')",
                 (eppa,))
    lista = _chequeos(app, eppa, catalogo)
    texto = _mensajes(lista)
    assert "i: La meta parcial 2 no tiene actividades" in texto
    assert "j: La actividad 2 no está enlazada a una meta parcial" in texto
    assert "k: La evaluación 2 no está enlazada a una actividad" in texto
    assert not any(c["bloquea"] for c in lista)
    assert ids


@pytest.mark.parametrize("horas, esperado", [
    ((8,), None),
    ((3, 4), "Las actividades suman 7 h y la duración (C) es de 8 h."),
    ((5, None), "La actividad 2 no tiene horas"),
])
def test_horas(app, eppa, catalogo, horas, esperado):  # noqa: F811
    ids = _completar(app, eppa)
    with app.app_context():
        ejecutar("DELETE FROM eppa_evaluacion WHERE eppa_id = %s", (eppa,))
        ejecutar("DELETE FROM eppa_actividad WHERE eppa_id = %s", (eppa,))
        for n, h in enumerate(horas, 1):
            act = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, meta_parcial_id, descripcion, horas) "
                           "VALUES (%s, %s, %s, 'A', %s)", (eppa, n, ids["meta"], h))
        ejecutar("INSERT INTO eppa_evaluacion (eppa_id, actividad_id, proposito, instrumento) "
                 "VALUES (%s, %s, 'formativa', 'Rúbrica')", (eppa, act))
    texto = _mensajes(_chequeos(app, eppa, catalogo))
    if esperado is None:
        assert texto == ""
    else:
        assert esperado in texto


def test_oa_de_otro_periodo_y_fuera_del_plan(app, eppa, catalogo):  # noqa: F811
    _completar(app, eppa)
    with app.app_context():
        ae3 = consultar_uno("SELECT id, objetivo_id FROM aprendizaje_esperado WHERE codigo = '3.1'")
        ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id, aprendizaje_esperado_id) "
                 "SELECT plan_anual_id, 3, %s, %s FROM eppa WHERE id = %s", (ae3["objetivo_id"], ae3["id"], eppa))
        ejecutar("INSERT INTO eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id, fuera_de_periodo) "
                 "VALUES (%s, %s, %s, TRUE)", (eppa, ae3["objetivo_id"], ae3["id"]))
        ae2 = consultar_uno("SELECT id FROM aprendizaje_esperado WHERE codigo = '2.1'")["id"]
        ejecutar("DELETE FROM plan_anual_oa WHERE aprendizaje_esperado_id = %s", (ae2,))
        ejecutar("INSERT INTO eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id) VALUES (%s, %s, %s)",
                 (eppa, ae3["objetivo_id"], ae2))
    texto = _mensajes(_chequeos(app, eppa, catalogo))
    assert "f: 3.1 es de otro período de tu plan anual" in texto
    assert "f: 2.1 ya no está en tu plan anual" in texto


def test_pagina_de_revision(app, profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "Chequeos automáticos" in html
    assert f'href="/eppa/{eppa}/bc"' in html and "Título" in html
    assert "Impiden cerrar" in html


def test_pagina_de_revision_sin_observaciones(app, profe, eppa):  # noqa: F811
    _completar(app, eppa)
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "Sin observaciones" in html
