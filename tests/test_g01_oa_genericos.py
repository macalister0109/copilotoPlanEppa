"""OA genéricos · G01 – Catálogo A–L (Decreto 452) y servicio para agregarlos o quitarlos de un tramo."""
import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)

from app.db import consultar, consultar_uno, ejecutar
from app.programas import genericos as g


def _tramo(app, pid):
    with app.app_context():
        return consultar_uno("SELECT * FROM programa_tramo WHERE programa_id = %s", (pid,))


def _oas(app, tramo_id):
    with app.app_context():
        return consultar("SELECT codigo, tipo, texto, orden, asignatura_modulo_id FROM objetivo "
                         "WHERE tramo_id = %s ORDER BY orden, id", (tramo_id,))


# --- Catálogo ---------------------------------------------------------------------------------

def test_catalogo_tiene_las_12_letras_con_texto_oficial():
    assert list(g.CATALOGO) == list("ABCDEFGHIJKL")
    assert g.CATALOGO["A"].startswith("Comunicarse oralmente y por escrito con claridad")
    assert g.CATALOGO["C"].startswith("Realizar las tareas de manera prolija")
    assert g.CATALOGO["L"].startswith("Tomar decisiones financieras bien informadas")
    assert all(t.endswith(".") and len(t) > 80 for t in g.CATALOGO.values())


@pytest.mark.parametrize("codigo, letra", [("OA C", "C"), ("C", "C"), ("oa c", "C"), ("OA  h", "H"), ("OAG C", "C"), ("OA genérico C", "C"),
                                           ("OA 1 C", None), ("OAC", None),
                                           ("OA 1", None), ("OA M", None), ("", None)])
def test_letra_del_codigo(codigo, letra):
    assert g.letra(codigo) == letra


# --- Letras actuales y propuesta ----------------------------------------------------------------

def test_letras_actuales_y_propuesta(app, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    with app.app_context():
        assert g.letras_actuales(t["id"]) == {"C"}
        # Solo el C (o ninguno): se proponen las 12.
        assert g.propuesta(t["id"]) == set("ABCDEFGHIJKL")
        g.guardar(t, {"A", "C", "H"})
        assert g.letras_actuales(t["id"]) == {"A", "C", "H"}
        assert g.propuesta(t["id"]) == {"A", "C", "H"}


# --- Guardar ----------------------------------------------------------------------------------

def test_guardar_agrega_las_que_faltan_sin_duplicar_el_c(app, catalogo):  # noqa: F811
    pid, ids = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    with app.app_context():
        r = g.guardar(t, set("ABCDEFGHIJKL"))
    assert r == {"agregadas": list("ABDEFGHIJKL"), "quitadas": [], "en_uso": []}
    oas = _oas(app, t["id"])
    assert [o["codigo"] for o in oas] == ["OA 1", "OA C"] + [f"OA {x}" for x in "ABDEFGHIJKL"]
    nuevos = oas[2:]
    assert all(o["tipo"] == "OA_generico" for o in nuevos)
    assert all(o["asignatura_modulo_id"] == t["asignatura_modulo_id"] for o in nuevos)
    assert [o["orden"] for o in nuevos] == list(range(2, 13))
    assert nuevos[0]["texto"] == g.CATALOGO["A"]
    assert oas[1]["texto"] == "Texto de OA C (Programa 2015)"  # el C existente no se toca
    with app.app_context():  # guardar de nuevo no duplica
        assert g.guardar(t, set("ABCDEFGHIJKL")) == {"agregadas": [], "quitadas": [], "en_uso": []}
    assert len(_oas(app, t["id"])) == 13


def test_guardar_quita_las_desmarcadas_que_no_se_usan(app, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    with app.app_context():
        g.guardar(t, {"A", "B", "C"})
        r = g.guardar(t, {"A"})
    assert r == {"agregadas": [], "quitadas": ["B", "C"], "en_uso": []}
    assert [o["codigo"] for o in _oas(app, t["id"])] == ["OA 1", "OA A"]


def test_no_quita_las_que_usa_un_plan_o_una_eppa(app, catalogo):  # noqa: F811
    pid, ids = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    with app.app_context():
        g.guardar(t, {"A", "C", "H"})
        plan = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "VALUES (%s, %s, %s, 2026)", (catalogo["profe"], catalogo["asig"]["PBD"], pid))
        ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id) VALUES (%s, 1, %s)",
                 (plan, ids["OA C"]))
        r = g.guardar(t, {"H"})
    assert r == {"agregadas": [], "quitadas": ["A"], "en_uso": ["C"]}
    assert [o["codigo"] for o in _oas(app, t["id"])] == ["OA 1", "OA C", "OA H"]


def test_no_toca_los_oa_de_especialidad(app, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA 2", "OA", [])])
    t = _tramo(app, pid)
    with app.app_context():
        g.guardar(t, set())
    assert [o["codigo"] for o in _oas(app, t["id"])] == ["OA 1", "OA 2"]


def test_no_quita_un_generico_con_aprendizajes_esperados(app, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [("C.1", "Algo")])])
    t = _tramo(app, pid)
    with app.app_context():
        r = g.guardar(t, set())
    assert r == {"agregadas": [], "quitadas": [], "en_uso": ["C"]}
