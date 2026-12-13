"""T24 – Sección F: OA/AE del plan anual, primero los del período (C14)."""
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def datos(app, catalogo):  # noqa: F811
    """Plan PBD: AE 1.1 en P1, AE 2.1 en P1 y P2, AE 3.1 en P3. OA A no está en el plan."""
    _, ids = catalogo["programa"]("PBD")
    with app.app_context():
        programa_id = consultar_uno("SELECT id FROM programa ORDER BY id DESC LIMIT 1")["id"]
        plan = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "VALUES (%s, %s, %s, 2026)", (catalogo["profe"], catalogo["asig"]["PBD"], programa_id))
        ejecutar("INSERT INTO plan_anual_curso (plan_anual_id, curso_id) VALUES (%s, %s)",
                 (plan, catalogo["cursos"]["3F"]))
        for periodo, ae in ((1, "1.1"), (1, "2.1"), (2, "2.1"), (3, "3.1")):
            ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id, aprendizaje_esperado_id) "
                     "VALUES (%s, %s, %s, %s)", (plan, periodo, ids["OA 1"], ids[f"OA 1/{ae}"]))
    return {"plan": plan, "ids": ids}


@pytest.fixture
def eppa(app, profe, catalogo, datos):  # noqa: F811
    profe.post(f"/eppa/nueva?plan={datos['plan']}", data={
        "periodo": "1", "numero": "3", "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        return consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]


def _valor(ids, ae):
    return f"{ids['OA 1']}-{ids['OA 1/' + ae]}"


def _elegidos(app, eppa):
    with app.app_context():
        return consultar("SELECT objetivo_id, aprendizaje_esperado_id AS ae, fuera_de_periodo AS fuera "
                         "FROM eppa_oa WHERE eppa_id = %s ORDER BY ae", (eppa,))


def test_muestra_primero_los_del_periodo(profe, eppa, datos):
    html = profe.get(f"/eppa/{eppa}/f").get_data(as_text=True)
    ids = datos["ids"]
    assert "Texto de OA 1" in html  # texto oficial del OA
    del_periodo, _, otros = html.partition("Otros períodos de tu plan")
    assert f'value="{_valor(ids, "1.1")}"' in del_periodo
    assert f'value="{_valor(ids, "2.1")}"' in del_periodo
    assert f'value="{_valor(ids, "3.1")}"' in otros and "<details" in html
    assert "P3" in otros
    assert "OA A" not in html  # no está en el plan


def test_texto_oficial_no_es_editable(profe, eppa):
    html = profe.get(f"/eppa/{eppa}/f").get_data(as_text=True)
    assert not re.search(r"<(textarea|input)[^>]*>[^<]*Construye algoritmos", html)
    assert not re.search(r'<(textarea|input)[^>]*value="[^"]*Construye algoritmos', html)


def test_guarda_oa_y_contenido_declarativo(app, profe, eppa, datos):
    ids = datos["ids"]
    r = profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "1.1"), _valor(ids, "2.1")],
                                             "contenido_declarativo": "Algoritmos, diagramas de flujo"})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/f")
    assert _elegidos(app, eppa) == [
        {"objetivo_id": ids["OA 1"], "ae": ids["OA 1/1.1"], "fuera": 0},
        {"objetivo_id": ids["OA 1"], "ae": ids["OA 1/2.1"], "fuera": 0}]
    with app.app_context():
        e = consultar_uno("SELECT contenido_declarativo, seccion_actual, version_edicion FROM eppa WHERE id = %s",
                          (eppa,))
    assert (e["contenido_declarativo"], e["seccion_actual"], e["version_edicion"]) == (
        "Algoritmos, diagramas de flujo", "F", 2)
    html = profe.get(f"/eppa/{eppa}/f").get_data(as_text=True)
    assert re.search(rf'value="{_valor(ids, "2.1")}"[^>]*checked', html)
    assert not re.search(rf'value="{_valor(ids, "3.1")}"[^>]*checked', html)


def test_otro_periodo_queda_marcado_y_avisa(app, profe, eppa, datos):
    ids = datos["ids"]
    r = profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "3.1")]}, follow_redirects=True)
    assert "de otro período" in r.get_data(as_text=True)
    assert _elegidos(app, eppa) == [{"objetivo_id": ids["OA 1"], "ae": ids["OA 1/3.1"], "fuera": 1}]


def test_desmarcar_quita(app, profe, eppa, datos):
    ids = datos["ids"]
    profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "1.1"), _valor(ids, "3.1")]})
    profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "1.1")]})
    assert [e["ae"] for e in _elegidos(app, eppa)] == [ids["OA 1/1.1"]]


@pytest.mark.parametrize("valor", ["fuera", "{oa_a}-0", "{oa1}-0", "999999-1"])
def test_oa_fuera_del_plan_no_se_acepta(app, profe, eppa, datos, valor):
    ids = datos["ids"]
    valor = valor.format(oa_a=ids["OA A"], oa1=ids["OA 1"])
    r = profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "1.1"), valor]})
    assert r.status_code == 400
    assert _elegidos(app, eppa) == []


def test_error_de_validacion_conserva_lo_marcado(app, profe, eppa, datos):
    ids = datos["ids"]
    r = profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "2.1")], "contenido_declarativo": "x" * 10001})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "muy largo" in html
    assert re.search(rf'value="{_valor(ids, "2.1")}"[^>]*checked', html)
    assert _elegidos(app, eppa) == []


def test_completa_con_oa_y_f2(profe, eppa, datos):
    ids = datos["ids"]

    def completa():
        html = profe.get(f"/eppa/{eppa}/a").get_data(as_text=True)
        return bool(re.search(rf'href="/eppa/{eppa}/f"[^>]*class="paso[^"]*completa', html))
    profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "1.1")]})
    assert not completa()
    profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(ids, "1.1")], "contenido_declarativo": "Algoritmos"})
    assert completa()


def test_cerrada_no_guarda(app, profe, eppa, datos):
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    r = profe.post(f"/eppa/{eppa}/f", data={"oa": [_valor(datos["ids"], "1.1")]})
    assert r.status_code == 409
    assert _elegidos(app, eppa) == []


def test_no_docente(app, client, eppa, datos, crear_usuario):
    client.post("/auth/logout")
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    assert client.post(f"/eppa/{eppa}/f", data={"oa": [_valor(datos["ids"], "1.1")]}).status_code == 404
    assert _elegidos(app, eppa) == []


def test_fg_por_oa(app, client, catalogo):  # noqa: F811
    """FG sin AE: la casilla es el OA (valor oa-0)."""
    _, ids = catalogo["programa"]("PC", tipo="FG", oas=[("OA 1", "OA", []), ("OA 2", "OA", [])])
    with app.app_context():
        programa_id = consultar_uno("SELECT id FROM programa ORDER BY id DESC LIMIT 1")["id"]
        plan = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "VALUES (%s, %s, %s, 2026)", (catalogo["profe"], catalogo["asig"]["PC"], programa_id))
        ejecutar("INSERT INTO plan_anual_curso (plan_anual_id, curso_id) VALUES (%s, %s)",
                 (plan, catalogo["cursos"]["3F"]))
        ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id) VALUES (%s, 2, %s)",
                 (plan, ids["OA 2"]))
    login(client, email="profe@colegio.cl")
    client.post(f"/eppa/nueva?plan={plan}", data={"periodo": "2", "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        eppa = consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]
    assert f'value="{ids["OA 2"]}-0"' in client.get(f"/eppa/{eppa}/f").get_data(as_text=True)
    assert client.post(f"/eppa/{eppa}/f", data={"oa": [f'{ids["OA 2"]}-0']}).status_code == 302
    with app.app_context():
        fila = consultar_uno("SELECT objetivo_id, aprendizaje_esperado_id, fuera_de_periodo FROM eppa_oa")
    assert (fila["objetivo_id"], fila["aprendizaje_esperado_id"], fila["fuera_de_periodo"]) == (ids["OA 2"], None, 0)
