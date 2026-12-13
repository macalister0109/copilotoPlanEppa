"""T21 – Crear EPPA desde el plan anual, sección A (C12)."""
import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixture compartida)

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def plan(app, catalogo):  # noqa: F811
    """Plan PBD 2026 de la profesora, con 3°F, 3°G y 4°F; OA1/1.1 en P1, OA1/2.1 en P2."""
    _, ids = catalogo["programa"]("PBD")
    with app.app_context():
        programa_id = consultar_uno("SELECT id FROM programa ORDER BY id DESC LIMIT 1")["id"]
        pid = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                       "VALUES (%s, %s, %s, 2026)", (catalogo["profe"], catalogo["asig"]["PBD"], programa_id))
        for c in ("3F", "3G", "4F"):
            ejecutar("INSERT INTO plan_anual_curso (plan_anual_id, curso_id) VALUES (%s, %s)",
                     (pid, catalogo["cursos"][c]))
        for periodo, ae in ((1, "1.1"), (2, "2.1")):
            ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id, aprendizaje_esperado_id) "
                     "VALUES (%s, %s, %s, %s)", (pid, periodo, ids["OA 1"], ids[f"OA 1/{ae}"]))
    return pid


@pytest.fixture
def profe(client, catalogo):  # noqa: F811
    login(client, email="profe@colegio.cl")
    return client


def _crear(client, catalogo, plan, cursos=("3F", "3G"), periodo="1", numero="3"):  # noqa: F811
    return client.post(f"/eppa/nueva?plan={plan}", data={
        "periodo": periodo, "numero": numero,
        "cursos": [str(catalogo["cursos"][c]) for c in cursos]})


def _eppa_id(app):
    with app.app_context():
        return consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]


def test_solo_profesores(client, catalogo, crear_usuario):  # noqa: F811
    crear_usuario(email="solo-admin@colegio.cl", nombre="Solo admin", roles=["admin"])
    login(client, email="solo-admin@colegio.cl")
    assert client.get("/eppa").status_code == 403
    assert client.get("/eppa/nueva").status_code == 403


def test_panel_enlaza_mis_eppa(profe):
    html = profe.get("/").get_data(as_text=True)
    assert 'href="/eppa"' in html
    assert "Próximamente" not in html


def test_mis_eppa_vacio(profe):
    html = profe.get("/eppa").get_data(as_text=True)
    assert "Aún no tienes EPPA" in html


def test_nueva_sin_plan_ofrece_mis_planes(profe, plan):
    html = profe.get("/eppa/nueva").get_data(as_text=True)
    assert f'href="/eppa/nueva?plan={plan}"' in html
    assert "Programación y bases de datos" in html


def test_nueva_sin_planes_lleva_a_crear_uno(profe):
    html = profe.get("/eppa/nueva").get_data(as_text=True)
    assert "Primero crea tu plan anual" in html
    assert 'href="/planes/nuevo"' in html


def test_formulario_muestra_datos_del_plan(profe, plan):
    r = profe.get(f"/eppa/nueva?plan={plan}")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Programación y bases de datos" in html
    for curso in ("3° F", "3° G", "4° F"):
        assert curso in html
    assert "2025" not in html  # solo cursos del plan
    assert 'name="numero" value="1"' in html  # primera EPPA del plan


@pytest.mark.parametrize("ruta", ["/eppa/nueva?plan={plan}", "/eppa/nueva?plan=999999"])
def test_plan_ajeno_o_inexistente_no_existe(app, client, catalogo, crear_usuario, plan, ruta):  # noqa: F811
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    url = ruta.format(plan=plan)
    assert client.get(url).status_code == 404
    assert client.post(url, data={"periodo": "1", "cursos": [str(catalogo["cursos"]["3F"])]}).status_code == 404
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM eppa")["n"] == 0


def test_crear_eppa(app, profe, catalogo, plan):  # noqa: F811
    r = _crear(profe, catalogo, plan)
    eppa_id = _eppa_id(app)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa_id}")
    with app.app_context():
        e = consultar_uno("SELECT * FROM eppa WHERE id = %s", (eppa_id,))
        assert (e["responsable_id"], e["asignatura_modulo_id"], e["plan_anual_id"]) == (
            catalogo["profe"], catalogo["asig"]["PBD"], plan)
        assert (e["anio"], e["periodo"], e["numero"], e["estado"], e["seccion_actual"]) == (
            2026, 1, 3, "borrador", "A")
        docentes = consultar("SELECT usuario_id, rol_eppa FROM eppa_docente WHERE eppa_id = %s", (eppa_id,))
        assert docentes == [{"usuario_id": catalogo["profe"], "rol_eppa": "responsable"}]
        cursos = {c["curso_id"] for c in consultar("SELECT curso_id FROM eppa_curso WHERE eppa_id = %s",
                                                   (eppa_id,))}
        assert cursos == {catalogo["cursos"]["3F"], catalogo["cursos"]["3G"]}
    html = profe.get(f"/eppa/{eppa_id}/a").get_data(as_text=True)
    assert "EPPA 03" in html and "3° F, 3° G" in html and "Período 1" in html


def test_numero_es_opcional_y_sugiere_el_siguiente(app, profe, catalogo, plan):  # noqa: F811
    assert _crear(profe, catalogo, plan, numero="").status_code == 302
    with app.app_context():
        assert consultar_uno("SELECT numero FROM eppa")["numero"] is None
    _crear(profe, catalogo, plan, numero="4")
    html = profe.get(f"/eppa/nueva?plan={plan}").get_data(as_text=True)
    assert 'name="numero" value="5"' in html


@pytest.mark.parametrize("cambios, mensaje", [
    ({"periodo": ""}, "Elige el período"),
    ({"periodo": "5"}, "Elige el período"),
    ({"cursos": ()}, "Elige al menos un curso"),
    ({"cursos": ("3F", "4F")}, "mismo nivel"),
    ({"cursos": ("2025-3F",)}, "cursos de tu plan"),
    ({"numero": "0"}, "Revisa el número"),
    ({"numero": "abc"}, "Revisa el número"),
])
def test_validaciones(app, profe, catalogo, plan, cambios, mensaje):  # noqa: F811
    r = _crear(profe, catalogo, plan, **cambios)
    assert r.status_code == 200
    assert mensaje in r.get_data(as_text=True)
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM eppa")["n"] == 0


def test_numero_repetido_en_el_mismo_plan(app, profe, catalogo, plan):  # noqa: F811
    _crear(profe, catalogo, plan, numero="3")
    r = _crear(profe, catalogo, plan, numero="3", periodo="2")
    assert "Ya tienes la EPPA 03" in r.get_data(as_text=True)
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM eppa")["n"] == 1


def test_periodo_sin_oa_en_el_plan_avisa(profe, plan):
    html = profe.get(f"/eppa/nueva?plan={plan}").get_data(as_text=True)
    assert "Período 1 · 1 OA o competencia" in html
    assert "Período 3 · sin OA en tu plan" in html


def test_mis_eppa_incluye_las_de_codocente(app, client, catalogo, plan, crear_usuario):  # noqa: F811
    login(client, email="profe@colegio.cl")
    _crear(client, catalogo, plan, numero="3")
    eppa_id = _eppa_id(app)
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    client.post("/auth/logout")
    login(client, email="otra@colegio.cl")
    assert "EPPA 03" not in client.get("/eppa").get_data(as_text=True)
    assert client.get(f"/eppa/{eppa_id}/a").status_code == 404
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa_id, otra))
    html = client.get("/eppa").get_data(as_text=True)
    assert "EPPA 03" in html and "Codocente" in html
    assert client.get(f"/eppa/{eppa_id}/a").status_code == 200


def test_plan_ofrece_crear_eppa(profe, plan):
    html = profe.get(f"/planes/{plan}").get_data(as_text=True)
    assert f'href="/eppa/nueva?plan={plan}"' in html
