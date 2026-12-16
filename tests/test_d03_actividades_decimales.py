"""Horas con decimales · D03 – Horas de cada actividad (J) con hasta 2 decimales y chequeo frente a la duración."""
from decimal import Decimal

import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _actividades, _filas
from test_t29_chequeos import _chequeos, _completar, _mensajes
from test_t35_accesibilidad import problemas

from app.db import ejecutar

MENSAJE = "Actividad 1: revisa las horas (un número mayor que 0 y hasta 200, con hasta 2 decimales)."


def _act(horas, descripcion="A"):
    return {"id": "", "descripcion": descripcion, "meta": "", "horas": horas}


def test_guarda_y_muestra_decimales(app, profe, eppa):  # noqa: F811
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": "12,5"})
    r = profe.post(f"/eppa/{eppa}/j", data=_filas([_act("4,5"), _act("8.25", "B")]))
    assert r.status_code == 302
    assert [a["horas"] for a in _actividades(app, eppa)] == [Decimal("4.5"), Decimal("8.25")]
    html = profe.get(f"/eppa/{eppa}/j").data.decode()
    assert "Suman 12,75 h de las 12,5 h de la EPPA" in html
    assert 'value="4,5"' in html and 'value="8,25"' in html and "4.50" not in html
    assert 'inputmode="decimal"' in html
    assert problemas(html) == []


@pytest.mark.parametrize("horas", ["0", "x", "1,555", "201", "-2"])
def test_rechaza_invalidas(app, profe, eppa, horas):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/j", data=_filas([_act(horas)]))
    assert r.status_code == 200 and MENSAJE in r.data.decode()
    assert _actividades(app, eppa) == []


@pytest.mark.parametrize("horas, esperado", [
    ((Decimal("4.5"), 8), None),
    ((4, 8), "Las actividades suman 12 h y la duración (C) es de 12,5 h."),
])
def test_chequeo_con_decimales(app, eppa, catalogo, horas, esperado):  # noqa: F811
    ids = _completar(app, eppa)
    with app.app_context():
        ejecutar("UPDATE eppa SET duracion_horas = 12.5 WHERE id = %s", (eppa,))
        ejecutar("DELETE FROM eppa_evaluacion WHERE eppa_id = %s", (eppa,))
        ejecutar("DELETE FROM eppa_actividad WHERE eppa_id = %s", (eppa,))
        for n, h in enumerate(horas, 1):
            act = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, meta_parcial_id, descripcion, horas) "
                           "VALUES (%s, %s, %s, 'A', %s)", (eppa, n, ids["meta"], h))
        ejecutar("INSERT INTO eppa_evaluacion (eppa_id, actividad_id, proposito, instrumento) "
                 "VALUES (%s, %s, 'formativa', 'Rúbrica')", (eppa, act))
    texto = _mensajes(_chequeos(app, eppa, catalogo))
    assert (texto == "") if esperado is None else (esperado in texto)
