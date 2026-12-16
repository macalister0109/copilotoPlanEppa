"""Aviso de horas · A01 – Horas de la fase que le quedan a una EPPA (descontando las otras EPPA de su fase)."""
import pytest
from test_h02_avance_fases import _eppa, con_hf  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.eppa import fases


def _ultima(app):
    with app.app_context():
        return consultar_uno("SELECT * FROM eppa ORDER BY id DESC LIMIT 1")


def _para(app, e):
    with app.app_context():
        return fases.para_eppa(e)


def test_descuenta_las_otras_eppa_de_la_fase(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 8)
    _eppa(app, profe, plan, catalogo, 1, 2, 12)
    _eppa(app, profe, plan, catalogo, 1, 3, None)     # sin duración: no suma
    _eppa(app, profe, plan, catalogo, 2, 4, 30)       # otra fase: no cuenta
    _eppa(app, profe, plan, catalogo, 1, 5, 10)       # esta
    a = _para(app, _ultima(app))
    assert (a["fase"], a["hf"], a["otras"], a["queda"]) == (1, 44.57, 20, 24.57)
    assert a["texto"] == "Fase 1: 44,57 h. Tus otras EPPA de esta fase suman 20 h: a esta le quedan hasta 24,57 h."
    assert a["linea"] == "Con 10 h, quedarían 14,57 h por planificar en la fase."


@pytest.mark.parametrize("horas, linea", [
    (None, ""),
    (22, "Con 22 h, quedarían 2,57 h por planificar en la fase."),   # 42 < 42,57: pendiente
    (23, "Con 23 h, cubres la fase."),                                # 43: dentro de ±2 h
    (30, "Con 30 h, te pasarías 5,43 h de la fase."),                 # 50 > 46,57
])
def test_linea_segun_la_duracion(app, profe, plan, catalogo, con_hf, horas, linea):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 20)
    _eppa(app, profe, plan, catalogo, 1, 2, horas)
    assert _para(app, _ultima(app))["linea"] == linea


def test_primera_eppa_de_la_fase(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, None)
    assert _para(app, _ultima(app))["texto"] == "Es la primera EPPA de esta fase: le quedan hasta 44,57 h."


def test_otras_ya_cubren_la_fase(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 46)
    _eppa(app, profe, plan, catalogo, 1, 2, None)
    a = _para(app, _ultima(app))
    assert a["texto"] == "Tus otras EPPA de esta fase ya suman 46 h de 44,57 h."
    assert a["queda"] == 0


def test_sin_hf_de_la_fase(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 4, 1, 10)   # HF4 sin definir en con_hf
    a = _para(app, _ultima(app))
    assert a["hf"] is None and a["linea"] == ""
    assert a["texto"] == "El admin aún no define las horas de la fase 4 de esta asignatura."


def test_no_cuenta_otros_planes(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 20)
    with app.app_context():  # la misma EPPA movida a otro plan anual (de otro año) ya no cuenta
        otro = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "SELECT profesor_id, asignatura_modulo_id, programa_id, 2027 FROM plan_anual WHERE id = %s",
                        (plan,))
        ejecutar("UPDATE eppa SET plan_anual_id = %s", (otro,))
    _eppa(app, profe, plan, catalogo, 1, 2, None)
    assert _para(app, _ultima(app))["otras"] == 0
