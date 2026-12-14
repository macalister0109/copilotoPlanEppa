"""T13c – Autochequeo, ejemplos y catálogo de chips (C23, C24): /admin/rubrica, /ejemplos, /opciones."""
import pytest
from conftest import login

from app.db import consultar, consultar_uno, ejecutar
from app.eppa import revision_ia
from app.services import prompts
from test_t12_prompts import semillas  # noqa: F401  (fixture compartida)


@pytest.fixture
def admin(app, client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _uno(app, sql, args=()):
    with app.app_context():
        return consultar_uno(sql, args)


def _insertar(app, sql, args):
    with app.app_context():
        return ejecutar(sql, args)


@pytest.fixture
def rubrica(app, bd):
    _insertar(app, "INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max, activa) VALUES "
                   "(2025, 'H', 'Ítem viejo', 2, FALSE), (2026, 'H1', 'La meta es clara', 2, TRUE), "
                   "(2026, 'J', 'Actividades coherentes', 3, TRUE)", ())
    with app.app_context():
        return {f["descripcion"]: f["id"] for f in consultar("SELECT id, descripcion FROM rubrica_item")}


def test_solo_admin(app, client, crear_usuario):
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client)
    for url in ("/admin/rubrica", "/admin/ejemplos", "/admin/opciones"):
        assert client.get(url).status_code == 403
        assert client.post(url, data={}).status_code == 403


def test_enlaces_desde_inicio(admin):
    html = admin.get("/admin/").get_data(as_text=True)
    for url in ("/admin/rubrica", "/admin/ejemplos", "/admin/opciones"):
        assert f'href="{url}"' in html


# --- Autochequeo --------------------------------------------------------------------

def test_rubrica_muestra_la_version_vigente(admin, rubrica):
    html = admin.get("/admin/rubrica").get_data(as_text=True)
    assert "Autochequeo 2026" in html and "2 ítems activos" in html and "5 pts" in html
    assert "La meta es clara" in html and "Ítem viejo" in html


def test_rubrica_agregar_editar_y_desactivar(app, admin, rubrica):
    r = admin.post("/admin/rubrica", data={"seccion": "k2", "descripcion": "Evalúa la meta", "puntaje_max": "1,5"},
                   follow_redirects=True)
    assert "Ítem agregado" in r.get_data(as_text=True)
    nuevo = _uno(app, "SELECT * FROM rubrica_item WHERE descripcion = 'Evalúa la meta'")
    assert (nuevo["version"], nuevo["seccion"], float(nuevo["puntaje_max"]), nuevo["activa"]) == (2026, "K2", 1.5, 1)

    item = rubrica["La meta es clara"]
    admin.post(f"/admin/rubrica/{item}", data={"seccion": "H1", "descripcion": "La meta es clara y medible",
                                               "puntaje_max": "3"})
    fila = _uno(app, "SELECT descripcion, puntaje_max FROM rubrica_item WHERE id = %s", (item,))
    assert fila["descripcion"] == "La meta es clara y medible" and float(fila["puntaje_max"]) == 3

    admin.post(f"/admin/rubrica/{item}/activa")
    assert _uno(app, "SELECT activa FROM rubrica_item WHERE id = %s", (item,))["activa"] == 0
    with app.app_context():
        # El autochequeo del prompt sale de los ítems activos (correcciones IA, T03).
        assert "La meta es clara" not in [i["descripcion"] for i in revision_ia.items_activos()]
    admin.post(f"/admin/rubrica/{item}/activa")
    assert _uno(app, "SELECT activa FROM rubrica_item WHERE id = %s", (item,))["activa"] == 1
    assert admin.post("/admin/rubrica/999999/activa").status_code == 404


@pytest.mark.parametrize("datos", [
    {"seccion": "Z", "descripcion": "x", "puntaje_max": "1"},
    {"seccion": "H", "descripcion": " ", "puntaje_max": "1"},
    {"seccion": "H", "descripcion": "x", "puntaje_max": "0"},
    {"seccion": "H", "descripcion": "x", "puntaje_max": "100"},
    {"seccion": "H", "descripcion": "x", "puntaje_max": "dos"},
])
def test_rubrica_rechaza_datos_invalidos(app, admin, rubrica, datos):
    r = admin.post("/admin/rubrica", data=datos)
    assert r.status_code == 422
    assert _uno(app, "SELECT COUNT(*) AS n FROM rubrica_item")["n"] == 3


# --- Ejemplos -----------------------------------------------------------------------

def test_ejemplos_agregar_editar_y_desactivar(app, admin, semillas):  # noqa: F811
    r = admin.post("/admin/ejemplos", follow_redirects=True,
                   data={"tipo": "FG", "seccion": "h", "texto": "Al final del período, los estudiantes…",
                         "fuente": "EPPA 05 Historia"})
    assert "Ejemplo agregado" in r.get_data(as_text=True)
    ej = _uno(app, "SELECT * FROM ejemplo_eppa WHERE fuente = 'EPPA 05 Historia'")
    assert (ej["tipo"], ej["seccion"], ej["activo"]) == ("FG", "H", 1)
    with app.app_context():
        texto, _ = prompts.armar("ideas", "H", "FG", {})
    assert "Al final del período" in texto

    admin.post(f"/admin/ejemplos/{ej['id']}", data={"texto": "Texto corregido", "fuente": ""})
    ej = _uno(app, "SELECT * FROM ejemplo_eppa WHERE id = %s", (ej["id"],))
    assert ej["texto"] == "Texto corregido" and ej["fuente"] is None
    admin.post(f"/admin/ejemplos/{ej['id']}/activo")
    with app.app_context():
        texto, _ = prompts.armar("ideas", "H", "FG", {})
    assert "Texto corregido" not in texto
    html = admin.get("/admin/ejemplos").get_data(as_text=True)
    assert "Texto corregido" in html and "Inactivo" in html


def test_ejemplos_rechaza_y_avisa_datos_de_estudiantes(app, admin):
    assert admin.post("/admin/ejemplos", data={"tipo": "XX", "seccion": "H", "texto": "x"}).status_code == 422
    assert admin.post("/admin/ejemplos", data={"tipo": "FG", "seccion": "N", "texto": "x"}).status_code == 422
    assert admin.post("/admin/ejemplos", data={"tipo": "FG", "seccion": "H", "texto": ""}).status_code == 422
    r = admin.post("/admin/ejemplos", data={"tipo": "EMTP", "seccion": "J",
                                            "texto": "El estudiante Pedro Soto presenta su avance."})
    assert r.status_code == 422 and "Pedro Soto" in r.get_data(as_text=True)
    assert _uno(app, "SELECT COUNT(*) AS n FROM ejemplo_eppa")["n"] == 0
    r = admin.post("/admin/ejemplos", follow_redirects=True,
                   data={"tipo": "EMTP", "seccion": "J", "confirmar_privacidad": "1",
                         "texto": "El estudiante Pedro Soto presenta su avance."})
    assert "Ejemplo agregado" in r.get_data(as_text=True)


# --- Opciones (chips) ---------------------------------------------------------------

def test_opciones_agregar_ordenar_y_desactivar(app, admin, semillas):  # noqa: F811
    html = admin.get("/admin/opciones").get_data(as_text=True)
    assert "Estrategias" in html and "Instrumentos de evaluación" in html
    r = admin.post("/admin/opciones", follow_redirects=True,
                   data={"tipo": "estrategia", "texto": "Aprendizaje-servicio", "detalle": "", "orden": "1"})
    assert "Opción agregada" in r.get_data(as_text=True)
    op = _uno(app, "SELECT * FROM catalogo_opcion WHERE texto = 'Aprendizaje-servicio'")
    assert (op["tipo"], op["orden"], op["activo"]) == ("estrategia", 1, 1)

    # Repetida en el mismo tipo: error claro, no 500.
    r = admin.post("/admin/opciones", data={"tipo": "estrategia", "texto": "Aprendizaje-servicio", "orden": "2"})
    assert r.status_code == 422 and "Ya existe" in r.get_data(as_text=True)

    admin.post(f"/admin/opciones/{op['id']}", data={"detalle": "Con la comunidad", "orden": "5"})
    op = _uno(app, "SELECT * FROM catalogo_opcion WHERE id = %s", (op["id"],))
    assert (op["detalle"], op["orden"], op["texto"]) == ("Con la comunidad", 5, "Aprendizaje-servicio")
    admin.post(f"/admin/opciones/{op['id']}/activo")
    assert _uno(app, "SELECT activo FROM catalogo_opcion WHERE id = %s", (op["id"],))["activo"] == 0


def test_opciones_rechaza_datos_invalidos(app, admin):
    for datos in ({"tipo": "otro", "texto": "x", "orden": "0"},
                  {"tipo": "enfasis", "texto": "", "orden": "0"},
                  {"tipo": "enfasis", "texto": "x" * 121, "orden": "0"},
                  {"tipo": "enfasis", "texto": "x", "orden": "-3"}):
        assert admin.post("/admin/opciones", data=datos).status_code == 422
    assert _uno(app, "SELECT COUNT(*) AS n FROM catalogo_opcion")["n"] == 0
