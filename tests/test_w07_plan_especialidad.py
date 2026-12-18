"""W07 – Administración → Plan anual por especialidad: grilla de solo lectura (CA 15)."""
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import ejecutar

URL = "/admin/plan-especialidad"


@pytest.fixture
def admin(client, catalogo):  # noqa: F811
    login(client, email="admin@colegio.cl")
    return client


def _celda(html, modulo, periodo):
    """El contenido de la celda del período `periodo` (1–4) en la fila del módulo."""
    fila = re.search(rf"<tr[^>]*>\s*<th[^>]*>\s*{re.escape(modulo)}.*?</tr>", html, re.S).group(0)
    return re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S)[periodo - 1]


def _sin_cubrir(html):
    return re.search(r'<section[^>]*aria-labelledby="sin-cubrir"[^>]*>(.*?)</section>', html, re.S).group(1)


def test_solo_el_admin(client, catalogo):  # noqa: F811
    assert client.get(URL).status_code == 302  # sin sesión
    login(client, email="profe@colegio.cl")
    assert client.get(URL).status_code == 403


def test_grilla_con_los_planes_del_anio(admin, catalogo, plan):  # noqa: F811
    html = admin.get(f"{URL}?especialidad={catalogo['esp']}&anio=2026").get_data(as_text=True)
    assert "Programación y bases de datos" in html
    assert "Sistemas operativos" not in html  # sin programa vigente: no tiene fila
    p1, p2, p3 = _celda(html, "Programación y bases de datos", 1), *[
        _celda(html, "Programación y bases de datos", n) for n in (2, 3)]
    assert "OA 1 – 1.1" in p1 and "Macarena" in p1 and "3° F, 3° G, 4° F" in p1
    assert "OA 1 – 2.1" in p2 and "1.1" not in p2
    assert "Macarena" not in p3
    assert problemas(html) == []


def test_resalta_con_texto_lo_sin_cubrir(admin, catalogo, plan):  # noqa: F811
    html = admin.get(f"{URL}?especialidad={catalogo['esp']}&anio=2026").get_data(as_text=True)
    seccion = _sin_cubrir(html)
    assert "Sin cubrir en 2026" in html
    assert "OA 1 – 3.1" in seccion and "OA A" in seccion
    assert "1.1" not in seccion and "2.1" not in seccion


def test_otro_anio_sin_planes(admin, catalogo, plan):  # noqa: F811
    html = admin.get(f"{URL}?especialidad={catalogo['esp']}&anio=2027").get_data(as_text=True)
    assert "Macarena" not in html
    assert "Sin cubrir en 2027" in html and "OA 1 – 1.1" in _sin_cubrir(html)


def test_solo_planes_nunca_eppa(admin, app, catalogo, plan):  # noqa: F811
    with app.app_context():
        ejecutar("INSERT INTO eppa (responsable_id, asignatura_modulo_id, plan_anual_id, anio, periodo, numero, "
                 "titulo) VALUES (%s, %s, %s, 2026, 1, 1, 'La clínica del PC')",
                 (catalogo["profe"], catalogo["asig"]["PBD"], plan))
    html = admin.get(f"{URL}?especialidad={catalogo['esp']}&anio=2026").get_data(as_text=True)
    contenido = html.split("<main", 1)[1]
    assert "/eppa" not in contenido and "La clínica del PC" not in contenido


def test_por_defecto_la_especialidad_de_ver_como(admin, catalogo):  # noqa: F811
    catalogo["programa"]("PC", tipo="FG", oas=[("OA 3", "OA", [])])
    admin.post("/admin/vista", data={"especialidad_id": str(catalogo["fg"])})
    html = admin.get(URL).get_data(as_text=True)
    assert "Pensamiento computacional" in html
    assert re.search(rf'<option value="{catalogo["fg"]}" selected', html)


def test_orientacion_queda_fuera(admin, app, catalogo):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE asignatura_modulo SET orientacion = TRUE WHERE id = %s", (catalogo["asig"]["PBD"],))
    catalogo["programa"]("PBD")
    html = admin.get(f"{URL}?especialidad={catalogo['esp']}&anio=2026").get_data(as_text=True)
    assert "Programación y bases de datos" not in html


def test_enlace_en_administracion(admin):
    assert URL in admin.get("/admin/").get_data(as_text=True)
