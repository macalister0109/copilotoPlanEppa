"""T20 – Plan anual: OA/AE distribuidos en los períodos 1–4 (C11)."""
import re
import secrets

import pytest
from conftest import login

from app.db import consultar, consultar_uno, ejecutar

COMPETENCIAS = [
    ("1.1", "Construye algoritmos y diagramas de flujo, en forma estructurada."),
    ("2.1", "Desarrolla programas simples empleando la programación estructurada."),
    ("3.1", "Desarrolla programas de mediana complejidad, utilizando la orientación a objetos."),
]


@pytest.fixture
def catalogo(app, bd, crear_usuario):
    """Profesora, cursos 2026 y el programa vigente de PBD (OA1 con 3 competencias)."""
    profe = crear_usuario(email="profe@colegio.cl", nombre="Macarena", roles=["profesor"])
    admin = crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    with app.app_context():
        esp = ejecutar("INSERT INTO especialidad (nombre) VALUES ('Programación')")
        fg = ejecutar("INSERT INTO especialidad (nombre) VALUES ('Formación General')")
        asig = {
            "PBD": ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                            "VALUES (%s, 'Programación y bases de datos', 'EMTP', '3° medio')", (esp,)),
            "SO": ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                           "VALUES (%s, 'Sistemas operativos', 'EMTP', '3° medio')", (esp,)),
            "PC": ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                           "VALUES (%s, 'Pensamiento computacional', 'FG', '3° y 4° medio')", (fg,)),
        }
        cursos = {f"{n}{l}": ejecutar("INSERT INTO curso (anio, nivel, letra, especialidad_id) "
                                      "VALUES (2026, %s, %s, %s)", (n, l, esp))
                  for n, l in ((3, "F"), (3, "G"), (4, "F"))}
        cursos["2025-3F"] = ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (2025, 3, 'F')")
        # P04: la profesora ve las asignaturas de sus especialidades.
        for e in (esp, fg):
            ejecutar("INSERT INTO usuario_especialidad (usuario_id, especialidad_id) VALUES (%s, %s)", (profe, e))

    def programa(asignatura, tipo="EMTP", vigente=True, titulo="Programa 2015", oas=None):
        """Programa con un tramo aprobado. `oas`: [(codigo, tipo, [(ae_codigo, ae_texto)])]."""
        oas = oas if oas is not None else [("OA 1", "OA", COMPETENCIAS), ("OA A", "OA_generico", [])]
        with app.app_context():
            sha = secrets.token_hex(32)
            pid = ejecutar(
                "INSERT INTO programa (titulo, tipo, especialidad_id, version, anio_vigencia_desde, "
                "vigente, pdf_ruta, pdf_sha256, pdf_paginas, subido_por) "
                "VALUES (%s, %s, %s, %s, 2016, %s, %s, %s, 50, %s)",
                (titulo, tipo, esp, titulo, vigente, f"{sha}.pdf", sha, admin))
            t = ejecutar("INSERT INTO programa_tramo (programa_id, asignatura_modulo_id, etiqueta, "
                         "pagina_desde, pagina_hasta, estado) VALUES (%s, %s, 'M1', 1, 5, 'aprobado')",
                         (pid, asig[asignatura]))
            ids = {}
            for orden, (codigo, tipo_oa, aes) in enumerate(oas):
                oa = ejecutar("INSERT INTO objetivo (tramo_id, asignatura_modulo_id, codigo, tipo, texto, orden) "
                              "VALUES (%s, %s, %s, %s, %s, %s)",
                              (t, asig[asignatura], codigo, tipo_oa, f"Texto de {codigo} ({titulo})", orden))
                ids[codigo] = oa
                for j, (ae_cod, ae_txt) in enumerate(aes):
                    ids[f"{codigo}/{ae_cod}"] = ejecutar(
                        "INSERT INTO aprendizaje_esperado (objetivo_id, codigo, texto, orden) "
                        "VALUES (%s, %s, %s, %s)", (oa, ae_cod, ae_txt, j))
        return pid, ids

    return {"profe": profe, "asig": asig, "cursos": cursos, "programa": programa, "esp": esp, "fg": fg}


@pytest.fixture
def profe(client, catalogo):
    login(client, email="profe@colegio.cl")
    return client


def _crear(client, catalogo, asignatura="PBD", cursos=("3F",), anio="2026"):
    return client.post("/planes/nuevo", data={
        "asignatura_modulo_id": str(catalogo["asig"][asignatura]), "anio": anio,
        "cursos": [str(catalogo["cursos"][c]) for c in cursos]})


def _plan_id(app):
    with app.app_context():
        return consultar_uno("SELECT id FROM plan_anual ORDER BY id DESC LIMIT 1")["id"]


def _asignaciones(app, plan_id):
    with app.app_context():
        return {(f["periodo"], f["objetivo_id"], f["aprendizaje_esperado_id"]) for f in consultar(
            "SELECT periodo, objetivo_id, aprendizaje_esperado_id FROM plan_anual_oa "
            "WHERE plan_anual_id = %s", (plan_id,))}


# --- Acceso -----------------------------------------------------------------------------------

def test_solo_profesores(client, catalogo):
    assert client.get("/planes").status_code == 302  # sin sesión
    login(client, email="admin@colegio.cl")
    assert client.get("/planes").status_code == 403
    assert client.get("/planes/nuevo").status_code == 403


def test_plan_de_otro_profesor_no_existe(app, client, catalogo, crear_usuario):
    catalogo["programa"]("PBD")
    login(client, email="profe@colegio.cl")
    _crear(client, catalogo)
    plan = _plan_id(app)
    client.post("/auth/logout")
    crear_usuario(email="otra@colegio.cl", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    assert client.get(f"/planes/{plan}").status_code == 404
    assert client.post(f"/planes/{plan}", data={}).status_code == 404
    assert "Programación y bases de datos" not in client.get("/planes").data.decode()


def test_plan_inexistente(profe):
    assert profe.get("/planes/999999").status_code == 404


# --- Crear ------------------------------------------------------------------------------------

def test_nuevo_ofrece_solo_asignaturas_con_programa_vigente(profe, catalogo):
    catalogo["programa"]("PBD")
    catalogo["programa"]("SO", vigente=False)
    html = profe.get("/planes/nuevo?anio=2026").data.decode()
    lista = html.split('id="asignatura_modulo_id"')[1].split("</select>")[0]
    assert "Programación y bases de datos" in lista
    assert "Sistemas operativos" not in lista  # W08 la nombra en el aviso, fuera de la lista
    assert "3° F" in html and "3° G" in html and "4° F" in html


def test_crear_plan(app, profe, catalogo):
    pid, _ = catalogo["programa"]("PBD")
    r = _crear(profe, catalogo, cursos=("3F", "3G"))
    plan = _plan_id(app)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/planes/{plan}")
    with app.app_context():
        fila = consultar_uno("SELECT * FROM plan_anual WHERE id = %s", (plan,))
        cursos = {f["curso_id"] for f in consultar(
            "SELECT curso_id FROM plan_anual_curso WHERE plan_anual_id = %s", (plan,))}
    assert (fila["profesor_id"], fila["programa_id"], fila["anio"]) == (catalogo["profe"], pid, 2026)
    assert cursos == {catalogo["cursos"]["3F"], catalogo["cursos"]["3G"]}


@pytest.mark.parametrize("cambios,mensaje", [
    ({"asignatura": "SO"}, "no tiene un programa vigente"),
    ({"cursos": ()}, "Elige al menos un curso"),
    ({"cursos": ("2025-3F",)}, "cursos de 2026"),
    ({"anio": "dos mil"}, "Revisa el año"),
])
def test_validaciones_al_crear(app, profe, catalogo, cambios, mensaje):
    catalogo["programa"]("PBD")
    catalogo["programa"]("SO", vigente=False)
    kwargs = {"asignatura": "PBD", "cursos": ("3F",), "anio": "2026"}
    kwargs.update(cambios)
    r = _crear(profe, catalogo, **kwargs)
    assert r.status_code == 200 and mensaje in r.data.decode()
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM plan_anual")["n"] == 0


def test_un_plan_por_asignatura_y_anio(app, profe, catalogo):
    catalogo["programa"]("PBD")
    _crear(profe, catalogo)
    r = _crear(profe, catalogo, cursos=("3G",))
    assert "Ya tienes un plan" in r.data.decode()


# --- Grilla OA × período ------------------------------------------------------------------------

def test_reproduce_el_plan_2026_de_pbd(app, profe, catalogo):
    """OA1 con 3 competencias distribuidas en los 4 períodos (criterio 11 de la spec)."""
    _, ids = catalogo["programa"]("PBD")
    _crear(profe, catalogo)
    plan = _plan_id(app)
    oa1 = ids["OA 1"]
    c1, c2, c3 = ids["OA 1/1.1"], ids["OA 1/2.1"], ids["OA 1/3.1"]
    html = profe.get(f"/planes/{plan}").data.decode()
    for c in (c1, c2, c3):
        for periodo in (1, 2, 3, 4):
            assert f'name="p-{periodo}-{oa1}-{c}"' in html
    assert "Construye algoritmos y diagramas de flujo" in html
    assert f'name="p-1-{ids["OA A"]}-0"' in html  # OA genérico sin AE: fila propia

    r = profe.post(f"/planes/{plan}", data={
        f"p-1-{oa1}-{c1}": "1", f"p-2-{oa1}-{c1}": "1", f"p-3-{oa1}-{c2}": "1", f"p-4-{oa1}-{c3}": "1"})
    assert r.status_code == 302
    assert _asignaciones(app, plan) == {(1, oa1, c1), (2, oa1, c1), (3, oa1, c2), (4, oa1, c3)}
    html = profe.get(r.headers["Location"]).data.decode()
    assert "Plan guardado" in html
    assert re.search(rf'name="p-3-{oa1}-{c2}"[^>]*checked', html)
    assert not re.search(rf'name="p-3-{oa1}-{c1}"[^>]*checked', html)


def test_desmarcar_quita_la_asignacion(app, profe, catalogo):
    _, ids = catalogo["programa"]("PBD")
    _crear(profe, catalogo)
    plan = _plan_id(app)
    oa1, c1 = ids["OA 1"], ids["OA 1/1.1"]
    profe.post(f"/planes/{plan}", data={f"p-1-{oa1}-{c1}": "1", f"p-2-{oa1}-{c1}": "1"})
    profe.post(f"/planes/{plan}", data={f"p-2-{oa1}-{c1}": "1"})
    assert _asignaciones(app, plan) == {(2, oa1, c1)}


@pytest.mark.parametrize("campo", ["p-5-{oa}-0", "p-1-999999-0", "p-1-{oa}-999999", "p-x-1-1"])
def test_casillas_ajenas_al_programa_del_plan(app, profe, catalogo, campo):
    _, ids = catalogo["programa"]("PBD")
    _crear(profe, catalogo)
    plan = _plan_id(app)
    r = profe.post(f"/planes/{plan}", data={campo.format(oa=ids["OA 1"]): "1"})
    assert r.status_code == 400
    assert _asignaciones(app, plan) == set()


def test_ae_de_otro_oa_no_se_acepta(app, profe, catalogo):
    _, ids = catalogo["programa"]("PBD", oas=[("OA 1", "OA", COMPETENCIAS[:1]),
                                             ("OA 2", "OA", COMPETENCIAS[1:2])])
    _crear(profe, catalogo)
    plan = _plan_id(app)
    r = profe.post(f"/planes/{plan}", data={f"p-1-{ids['OA 1']}-{ids['OA 2/2.1']}": "1"})
    assert r.status_code == 400


def test_fg_una_fila_por_oa(app, profe, catalogo):
    _, ids = catalogo["programa"]("PC", tipo="FG", oas=[("OA 1", "OA", []), ("OA g", "OA_habilidad", [])])
    _crear(profe, catalogo, asignatura="PC")
    plan = _plan_id(app)
    html = profe.get(f"/planes/{plan}").data.decode()
    assert f'name="p-1-{ids["OA 1"]}-0"' in html and f'name="p-4-{ids["OA g"]}-0"' in html
    profe.post(f"/planes/{plan}", data={f"p-2-{ids['OA g']}-0": "1"})
    assert _asignaciones(app, plan) == {(2, ids["OA g"], None)}


def test_el_plan_conserva_su_programa_aunque_cambie_el_vigente(app, profe, catalogo):
    viejo, ids_viejo = catalogo["programa"]("PBD", titulo="Programa 2015")
    _crear(profe, catalogo)
    plan = _plan_id(app)
    with app.app_context():
        ejecutar("UPDATE programa SET vigente = FALSE WHERE id = %s", (viejo,))
    catalogo["programa"]("PBD", titulo="Programa 2024")
    html = profe.get(f"/planes/{plan}").data.decode()
    assert "Texto de OA 1 (Programa 2015)" in html and "Programa 2024" not in html


# --- Lista "mis planes" ----------------------------------------------------------------------------

def test_mis_planes(app, profe, catalogo):
    _, ids = catalogo["programa"]("PBD")
    _crear(profe, catalogo, cursos=("3F", "3G"))
    plan = _plan_id(app)
    profe.post(f"/planes/{plan}", data={f"p-1-{ids['OA 1']}-{ids['OA 1/1.1']}": "1"})
    html = profe.get("/planes").data.decode()
    assert "Programación y bases de datos" in html and "2026" in html
    assert "3° F, 3° G" in html and "1 asignación" in html
    assert f'href="/planes/{plan}"' in html
