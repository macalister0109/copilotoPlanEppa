"""W08 – «Nuevo plan anual» avisa qué asignaturas de la especialidad no tienen un programa aprobado (CA 16)."""
import re

from conftest import login
from test_t20_plan_anual import catalogo, profe  # noqa: F401  (fixtures compartidas)
from test_t35_accesibilidad import problemas

from app.db import ejecutar

URL = "/planes/nuevo"


def _aviso(html):
    m = re.search(r'<div[^>]*data-sin-programa[^>]*>(.*?)</div>', html, re.S)
    return m.group(1) if m else ""


def test_aviso_con_las_asignaturas_sin_programa(profe, catalogo):  # noqa: F811
    catalogo["programa"]("PBD")
    html = profe.get(URL).get_data(as_text=True)
    aviso = _aviso(html)
    assert "Sistemas operativos" in aviso and "Pensamiento computacional" in aviso
    assert "Programación y bases de datos" not in aviso
    assert "Programas de estudio" in aviso and "pídeselo" in aviso
    assert "/programas" not in aviso  # el profesor no entra a Programas de estudio
    # Siguen sin poder elegirse: quedarían sin OA.
    opciones = re.findall(r'<option value="(\d+)"', html)
    assert str(catalogo["asig"]["SO"]) not in opciones
    assert problemas(html) == []


def test_sin_ningun_programa_tambien_avisa(profe, catalogo):  # noqa: F811
    aviso = _aviso(profe.get(URL).get_data(as_text=True))
    assert "Sistemas operativos" in aviso and "Programación y bases de datos" in aviso


def test_solo_las_de_sus_especialidades_y_activas(app, profe, catalogo):  # noqa: F811
    with app.app_context():
        otra = ejecutar("INSERT INTO especialidad (nombre) VALUES ('Electricidad')")
        ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                 "VALUES (%s, 'Circuitos', 'EMTP', '3° medio')", (otra,))
        ejecutar("UPDATE asignatura_modulo SET activo = FALSE WHERE id = %s", (catalogo["asig"]["SO"],))
        ejecutar("UPDATE asignatura_modulo SET orientacion = TRUE WHERE id = %s", (catalogo["asig"]["PC"],))
    aviso = _aviso(profe.get(URL).get_data(as_text=True))
    assert "Circuitos" not in aviso and "Sistemas operativos" not in aviso
    assert "Pensamiento computacional" not in aviso  # Orientación va por tutoría


def test_sin_aviso_si_todas_tienen_programa(profe, catalogo):  # noqa: F811
    for a in ("PBD", "SO", "PC"):
        catalogo["programa"](a)
    assert _aviso(profe.get(URL).get_data(as_text=True)) == ""


def test_el_admin_ve_el_enlace(client, crear_usuario, catalogo):  # noqa: F811
    crear_usuario(email="jefa@colegio.cl", nombre="Jefa", roles=["admin", "profesor"])
    login(client, email="jefa@colegio.cl")
    aviso = _aviso(client.get(URL).get_data(as_text=True))
    assert 'href="/programas"' in aviso and "Sistemas operativos" in aviso
