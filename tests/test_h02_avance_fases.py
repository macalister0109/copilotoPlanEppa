"""Horas por fase · H02 – Avance por fase de cada plan anual: horas de las EPPA frente a HF1–HF4 (±2 h)."""
import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.eppa import fases


@pytest.fixture
def con_hf(app, catalogo):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE asignatura_modulo SET horas_fase1 = 44.57, horas_fase2 = 43.71, horas_fase3 = 57.43, "
                 "horas_fase4 = NULL WHERE id = %s", (catalogo["asig"]["PBD"],))


def _eppa(app, profe, plan, catalogo, periodo, numero, horas):  # noqa: F811
    profe.post(f"/eppa/nueva?plan={plan}", data={"periodo": str(periodo), "numero": str(numero),
                                                 "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        eid = consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]
        ejecutar("UPDATE eppa SET duracion_horas = %s WHERE id = %s", (horas, eid))


def _avance(app, catalogo):  # noqa: F811
    with app.app_context():
        planes = fases.avance(catalogo["profe"])
    assert len(planes) == 1
    return planes[0]


def test_estados_por_fase(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 20)
    _eppa(app, profe, plan, catalogo, 1, 2, 23)       # fase 1: 43 de 44,57 → cubierta (margen 2 h)
    _eppa(app, profe, plan, catalogo, 2, 3, 30)       # fase 2: 30 de 43,71 → pendiente
    _eppa(app, profe, plan, catalogo, 3, 4, 60)       # fase 3: 60 de 57,43 → excedida (2,57 h más que la HF)
    _eppa(app, profe, plan, catalogo, 4, 5, 10)       # fase 4: sin HF
    a = _avance(app, catalogo)
    por_fase = {f["fase"]: f for f in a["fases"]}
    assert (por_fase[1]["horas"], por_fase[1]["hf"], por_fase[1]["estado"]) == (43, 44.57, "cubierta")
    assert (por_fase[2]["estado"], por_fase[2]["faltan"]) == ("pendiente", 13.71)
    assert (por_fase[3]["estado"], por_fase[3]["exceso"]) == ("excedida", 2.57)
    assert (por_fase[4]["estado"], por_fase[4]["horas"]) == ("sin_hf", 10)
    assert a["aviso"] == "Fase 1 cubierta: puedes seguir con la fase 2 (faltan 13,71 h)."
    assert a["avisos_exceso"] == ["Fase 3: te pasaste 2,57 h."]


def test_margen_de_dos_horas(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 42)       # 44,57 − 2 = 42,57 → 42 sigue pendiente
    assert _avance(app, catalogo)["fases"][0]["estado"] == "pendiente"
    with app.app_context():
        ejecutar("UPDATE eppa SET duracion_horas = 46")  # 44,57 + 2 = 46,57 → 46 cubierta
    assert _avance(app, catalogo)["fases"][0]["estado"] == "cubierta"


def test_aviso_al_empezar(app, profe, plan, catalogo, con_hf):  # noqa: F811
    a = _avance(app, catalogo)
    assert a["aviso"] == "Fase 1: faltan 44,57 h por planificar."


def test_todas_cubiertas(app, profe, plan, catalogo):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE asignatura_modulo SET horas_fase1 = 10, horas_fase2 = 10, horas_fase3 = 10, "
                 "horas_fase4 = 10 WHERE id = %s", (catalogo["asig"]["PBD"],))
    for n in range(1, 5):
        _eppa(app, profe, plan, catalogo, n, n, 10)
    assert _avance(app, catalogo)["aviso"] == "Las 4 fases están cubiertas."


def test_sin_hf_definidas(app, profe, plan, catalogo):  # noqa: F811
    assert _avance(app, catalogo)["aviso"] == ("El admin aún no define las horas de cada fase de esta asignatura "
                                               "(Administración → Catálogos → Asignaturas).")


def test_eppa_sin_duracion_no_suma_y_se_informa(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, None)
    _eppa(app, profe, plan, catalogo, 1, 2, 12)
    a = _avance(app, catalogo)
    assert a["fases"][0]["horas"] == 12 and a["sin_duracion"] == 1


def test_solo_planes_propios(app, profe, plan, catalogo, con_hf, crear_usuario):  # noqa: F811
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        assert fases.avance(otra) == []
