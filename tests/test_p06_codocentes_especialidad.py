"""Profesores por especialidad · P06 – Buscar codocentes y PIE de la especialidad de la EPPA (C10, C12)."""
import pytest
from conftest import CLAVE, login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t22_codocencia import _agregar, _docentes
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import ejecutar


@pytest.fixture
def colegas(app, catalogo, crear_usuario):  # noqa: F811
    """La EPPA es de Programación y bases de datos (especialidad Programación)."""
    with app.app_context():
        cm = ejecutar("INSERT INTO especialidad (nombre) VALUES ('Construcciones metálicas')")
        pie = ejecutar("INSERT INTO especialidad (nombre, clase) VALUES ('PIE', 'pie')")
    ids = {
        "prog": crear_usuario(email="rosa@colegio.cl", nombre="Rosa Programación"),
        "cm": crear_usuario(email="raul@colegio.cl", nombre="Raúl Metálicas"),
        "pie": crear_usuario(email="rita@colegio.cl", nombre="Rita PIE"),
        "nada": crear_usuario(email="rene@colegio.cl", nombre="René Sinespecialidad"),
    }
    with app.app_context():
        for usuario, esp in (("prog", catalogo["esp"]), ("cm", cm), ("pie", pie)):
            ejecutar("INSERT INTO usuario_especialidad VALUES (%s, %s)", (ids[usuario], esp))
    ids["esp_cm"] = cm
    return ids


def _buscar(client, eppa, q="colegio"):  # noqa: F811
    return client.get(f"/eppa/{eppa}/docentes?q={q}").get_data(as_text=True)


def test_responsable_ve_su_especialidad_y_pie(profe, eppa, colegas):  # noqa: F811
    html = _buscar(profe, eppa)
    assert "Rosa Programación" in html and "Rita PIE" in html
    assert "Raúl Metálicas" not in html and "René Sinespecialidad" not in html


def test_agregar_fuera_de_la_especialidad_se_rechaza(app, profe, eppa, colegas):  # noqa: F811
    assert _agregar(profe, eppa, colegas["cm"]).status_code == 400
    assert _agregar(profe, eppa, colegas["nada"], rol="pie").status_code == 400
    assert _agregar(profe, eppa, colegas["pie"], rol="pie").status_code == 302
    assert _agregar(profe, eppa, colegas["prog"]).status_code == 302
    assert {u for u, _ in _docentes(app, eppa)} >= {colegas["pie"], colegas["prog"]}


@pytest.fixture
def admin_responsable(app, client, catalogo, eppa):  # noqa: F811
    """La responsable de la EPPA pasa a ser también admin."""
    with app.app_context():
        ejecutar("INSERT INTO usuario_rol (usuario_id, rol_id) SELECT %s, id FROM rol WHERE codigo = 'admin'",
                 (catalogo["profe"],))
    login(client, email="profe@colegio.cl", password=CLAVE)
    return client


def test_admin_ve_a_todos(admin_responsable, eppa, colegas):  # noqa: F811
    html = _buscar(admin_responsable, eppa)
    for nombre in ("Rosa Programación", "Rita PIE", "Raúl Metálicas", "René Sinespecialidad"):
        assert nombre in html
    assert _agregar(admin_responsable, eppa, colegas["cm"]).status_code == 302


def test_admin_con_ver_como_ve_lo_mismo_que_un_profesor(admin_responsable, eppa, colegas):  # noqa: F811
    admin_responsable.post("/admin/vista", data={"especialidad_id": str(colegas["esp_cm"]), "volver": "/"})
    html = _buscar(admin_responsable, eppa)
    # El filtro es por la especialidad de la EPPA (Programación), no por la elegida en «Ver como».
    assert "Rosa Programación" in html and "Rita PIE" in html
    assert "Raúl Metálicas" not in html and "René Sinespecialidad" not in html
    assert _agregar(admin_responsable, eppa, colegas["cm"]).status_code == 400
