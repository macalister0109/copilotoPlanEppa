"""T08 – Catálogos: especialidades, asignaturas/módulos y cursos (S4, S8)."""
import pytest
from conftest import login

from app import create_app
from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def admin(client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


@pytest.fixture
def esp(app, bd):
    """Crea una especialidad y devuelve su id."""
    def _f(nombre="Programación"):
        with app.app_context():
            return ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", (nombre,))
    return _f


def _uno(app, sql, params=()):
    with app.app_context():
        return consultar_uno(sql, params)


def _contar(app, tabla):
    with app.app_context():
        return consultar_uno(f"SELECT COUNT(*) AS n FROM {tabla}")["n"]  # tabla fija del test


# --- Semillas -------------------------------------------------------------------

def test_semillas_de_catalogos(bd_vacia):
    app = create_app(bd_vacia)
    with app.app_context():
        from app.migraciones import migrar
        migrar()
        nombres = {f["nombre"] for f in consultar("SELECT nombre FROM especialidad")}
        pbd = consultar_uno(
            "SELECT a.tipo, a.nivel, a.nota_alcance, e.nombre AS esp FROM asignatura_modulo a "
            "JOIN especialidad e ON e.id = a.especialidad_id WHERE a.nombre = %s",
            ("Programación y bases de datos",))
    assert {"Formación General", "Programación"} <= nombres
    assert pbd["esp"] == "Programación" and pbd["tipo"] == "EMTP" and pbd["nivel"] == "3° medio"
    assert "programación del OA1" in pbd["nota_alcance"]


# --- Especialidades -------------------------------------------------------------

def test_listar_y_crear_especialidad(admin, app):
    assert admin.get("/admin/especialidades").status_code == 200
    r = admin.post("/admin/especialidades", data={"nombre": "  Gastronomía  "})
    assert r.status_code == 302
    assert _uno(app, "SELECT activo FROM especialidad WHERE nombre = %s", ("Gastronomía",))["activo"]
    assert "Gastronomía".encode() in admin.get("/admin/especialidades").data


@pytest.mark.parametrize("nombre,mensaje", [("", "nombre"), ("x" * 121, "120")])
def test_especialidad_invalida(admin, app, nombre, mensaje):
    r = admin.post("/admin/especialidades", data={"nombre": nombre})
    assert r.status_code == 200 and mensaje.encode() in r.data
    assert _contar(app, "especialidad") == 0


def test_especialidad_repetida(admin, esp):
    esp("Programación")
    r = admin.post("/admin/especialidades", data={"nombre": "programación"})
    assert r.status_code == 200 and "ya existe".encode() in r.data


def test_editar_y_desactivar_especialidad(admin, app, esp):
    eid = esp("Program")
    r = admin.post(f"/admin/especialidades/{eid}", data={"nombre": "Programación"})  # sin "activo"
    assert r.status_code == 302
    fila = _uno(app, "SELECT nombre, activo FROM especialidad WHERE id = %s", (eid,))
    assert fila["nombre"] == "Programación" and not fila["activo"]


def test_editar_especialidad_inexistente(admin):
    assert admin.post("/admin/especialidades/999999", data={"nombre": "X"}).status_code == 404


# --- Asignaturas / módulos ------------------------------------------------------

def _asig(**extra):
    datos = {"nombre": "Programación y bases de datos", "tipo": "EMTP", "nivel": "3° medio",
             "horas_anuales": "152", "nota_alcance": "Solo la parte de programación del OA1."}
    datos.update(extra)
    return datos


def test_crear_asignatura(admin, app, esp):
    eid = esp()
    r = admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid)))
    assert r.status_code == 302
    fila = _uno(app, "SELECT * FROM asignatura_modulo WHERE nombre = %s", ("Programación y bases de datos",))
    assert fila["especialidad_id"] == eid and fila["horas_anuales"] == 152
    assert fila["nota_alcance"] == "Solo la parte de programación del OA1."
    assert "Programación y bases de datos".encode() in admin.get("/admin/asignaturas").data


def test_asignatura_horas_y_nota_opcionales(admin, app, esp):
    eid = esp()
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid), horas_anuales="", nota_alcance=" "))
    fila = _uno(app, "SELECT horas_anuales, nota_alcance FROM asignatura_modulo")
    assert fila["horas_anuales"] is None and fila["nota_alcance"] is None


@pytest.mark.parametrize("extra,mensaje", [
    ({"nombre": ""}, "nombre"),
    ({"tipo": "OTRO"}, "tipo"),
    ({"nivel": "5° medio"}, "nivel"),
    ({"horas_anuales": "-3"}, "horas"),
    ({"horas_anuales": "abc"}, "horas"),
    ({"especialidad_id": "999999"}, "especialidad"),
])
def test_asignatura_invalida(admin, app, esp, extra, mensaje):
    eid = esp()
    datos = _asig(especialidad_id=str(eid))
    datos.update(extra)
    r = admin.post("/admin/asignaturas", data=datos)
    assert r.status_code == 200 and mensaje.encode() in r.data
    assert _contar(app, "asignatura_modulo") == 0


def test_asignatura_repetida(admin, esp):
    eid = esp()
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid)))
    r = admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid)))
    assert r.status_code == 200 and "ya existe".encode() in r.data


def test_editar_nota_de_alcance(admin, app, esp):
    eid = esp()
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid)))
    aid = _uno(app, "SELECT id FROM asignatura_modulo")["id"]
    assert admin.get(f"/admin/asignaturas/{aid}").status_code == 200
    r = admin.post(f"/admin/asignaturas/{aid}", data=_asig(
        especialidad_id=str(eid), nota_alcance="BD se ve en 4°.", activo="1"))
    assert r.status_code == 302
    assert _uno(app, "SELECT nota_alcance FROM asignatura_modulo")["nota_alcance"] == "BD se ve en 4°."


def test_asignatura_inexistente(admin):
    assert admin.get("/admin/asignaturas/999999").status_code == 404


# --- Cursos ---------------------------------------------------------------------

def test_crear_curso(admin, app, esp):
    eid = esp()
    r = admin.post("/admin/cursos", data={"anio": "2026", "nivel": "3", "letra": " f ",
                                          "especialidad_id": str(eid)})
    assert r.status_code == 302
    fila = _uno(app, "SELECT anio, nivel, letra, especialidad_id FROM curso")
    assert fila == {"anio": 2026, "nivel": 3, "letra": "F", "especialidad_id": eid}
    assert "3° F".encode() in admin.get("/admin/cursos?anio=2026").data


def test_curso_sin_especialidad(admin, app):
    admin.post("/admin/cursos", data={"anio": "2026", "nivel": "1", "letra": "A", "especialidad_id": ""})
    assert _uno(app, "SELECT especialidad_id FROM curso")["especialidad_id"] is None


@pytest.mark.parametrize("extra,mensaje", [
    ({"anio": "1999"}, "año"),
    ({"nivel": "5"}, "nivel"),
    ({"letra": ""}, "letra"),
    ({"letra": "A1B2"}, "letra"),
])
def test_curso_invalido(admin, app, extra, mensaje):
    datos = {"anio": "2026", "nivel": "3", "letra": "F", "especialidad_id": ""}
    datos.update(extra)
    r = admin.post("/admin/cursos", data=datos)
    assert r.status_code == 200 and mensaje.encode() in r.data
    assert _contar(app, "curso") == 0


def test_curso_repetido(admin):
    datos = {"anio": "2026", "nivel": "3", "letra": "F", "especialidad_id": ""}
    admin.post("/admin/cursos", data=datos)
    r = admin.post("/admin/cursos", data=dict(datos, letra="f"))
    assert r.status_code == 200 and "ya existe".encode() in r.data


def test_cursos_se_filtran_por_anio(admin):
    admin.post("/admin/cursos", data={"anio": "2025", "nivel": "3", "letra": "E", "especialidad_id": ""})
    admin.post("/admin/cursos", data={"anio": "2026", "nivel": "3", "letra": "F", "especialidad_id": ""})
    html = admin.get("/admin/cursos?anio=2026").data.decode()
    # Se mira la lista (<strong>), no los mensajes flash de los POST anteriores.
    assert "<strong>3° F</strong>" in html and "<strong>3° E</strong>" not in html


def test_borrar_curso_sin_uso(admin, app):
    admin.post("/admin/cursos", data={"anio": "2026", "nivel": "3", "letra": "F", "especialidad_id": ""})
    cid = _uno(app, "SELECT id FROM curso")["id"]
    r = admin.post(f"/admin/cursos/{cid}/borrar")
    assert r.status_code == 302 and _contar(app, "curso") == 0


def test_borrar_curso_inexistente(admin):
    assert admin.post("/admin/cursos/999999/borrar").status_code == 404


# --- Portada de administración ----------------------------------------------------

def test_portada_enlaza_catalogos(admin):
    html = admin.get("/admin/").data.decode()
    for ruta in ("/admin/especialidades", "/admin/asignaturas", "/admin/cursos"):
        assert ruta in html
