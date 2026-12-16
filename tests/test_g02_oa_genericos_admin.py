"""OA genéricos · G02 – Bloque «OA genéricos» por tramo EMTP aprobado en el detalle del programa (admin)."""
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def admin(client, catalogo):  # noqa: F811
    login(client, email="admin@colegio.cl")
    return client


def _tramo(app, pid):
    with app.app_context():
        return consultar_uno("SELECT id FROM programa_tramo WHERE programa_id = %s", (pid,))["id"]


def _codigos(app, t):
    with app.app_context():
        return [o["codigo"] for o in consultar("SELECT codigo FROM objetivo WHERE tramo_id = %s "
                                                "ORDER BY orden, id", (t,))]


def _marcadas(html, t):
    return re.findall(rf'<input[^>]*name="letras"[^>]*value="([A-L])"[^>]*checked[^>]*id="og-{t}-', html)


def _guardar(client, t, letras):
    return client.post(f"/programas/tramos/{t}/oa-genericos", data={"letras": list(letras)},
                       follow_redirects=True)


def test_detalle_muestra_las_12_casillas_marcadas_si_solo_esta_el_c(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    html = admin.get(f"/programas/{pid}").data.decode()
    assert "OA genéricos" in html
    assert f'action="/programas/tramos/{t}/oa-genericos"' in html
    assert _marcadas(html, t) == list("ABCDEFGHIJKL")
    assert "Comunicarse oralmente y por escrito con claridad" in html
    assert "1 de 12 cargado" in html
    assert problemas(html) == []


def test_detalle_marca_solo_las_que_ya_tiene(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA A", "OA_generico", []),
                                               ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    html = admin.get(f"/programas/{pid}").data.decode()
    assert _marcadas(html, t) == ["A", "C"]
    assert "2 de 12 cargados" in html


def test_fg_no_muestra_el_bloque(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PC", tipo="FG", oas=[("OA 1", "OA", [])])
    assert "OA genéricos" not in admin.get(f"/programas/{pid}").data.decode()


def test_guardar_agrega_y_avisa(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    t = _tramo(app, pid)
    html = _guardar(admin, t, "ABCDEFGHIJKL").data.decode()
    assert "OA genéricos guardados: se agregaron A, B, D, E, F, G, H, I, J, K y L." in html
    assert _codigos(app, t) == ["OA 1", "OA C"] + [f"OA {x}" for x in "ABDEFGHIJKL"]
    assert "12 de 12 cargados" in html


def test_guardar_sin_cambios(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    html = _guardar(admin, _tramo(app, pid), "C").data.decode()
    assert "OA genéricos sin cambios." in html


def test_desmarcar_en_uso_avisa_y_no_borra(app, admin, catalogo):  # noqa: F811
    pid, ids = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", []),
                                                 ("OA H", "OA_generico", [])])
    t = _tramo(app, pid)
    with app.app_context():
        plan = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "VALUES (%s, %s, %s, 2026)", (catalogo["profe"], catalogo["asig"]["PBD"], pid))
        ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id) VALUES (%s, 1, %s)",
                 (plan, ids["OA H"]))
    html = _guardar(admin, t, "").data.decode()
    assert "se quitaron C" in html
    assert "OA H: se usa en planes o EPPA, no se quitó." in html
    assert _codigos(app, t) == ["OA 1", "OA H"]


def test_letras_invalidas_se_ignoran(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", [])])
    t = _tramo(app, pid)
    _guardar(admin, t, ["A", "Z", "1"])
    assert _codigos(app, t) == ["OA 1", "OA A"]


def test_tramo_fg_o_no_aprobado_no_cambia(app, admin, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PC", tipo="FG", oas=[("OA 1", "OA", [])])
    t = _tramo(app, pid)
    html = _guardar(admin, t, "A").data.decode()
    assert "Solo los módulos EMTP aprobados tienen OA genéricos." in html
    assert _codigos(app, t) == ["OA 1"]
    pid2, _ = catalogo["programa"]("PBD", titulo="Otro", oas=[("OA 1", "OA", [])])
    t2 = _tramo(app, pid2)
    with app.app_context():
        ejecutar("UPDATE programa_tramo SET estado = 'extraido' WHERE id = %s", (t2,))
    _guardar(admin, t2, "A")
    assert _codigos(app, t2) == ["OA 1"]


def test_solo_admin(app, client, catalogo):  # noqa: F811
    pid, _ = catalogo["programa"]("PBD", oas=[("OA 1", "OA", [])])
    t = _tramo(app, pid)
    login(client, email="profe@colegio.cl")
    assert client.post(f"/programas/tramos/{t}/oa-genericos", data={"letras": ["A"]}).status_code == 403
    assert _codigos(app, t) == ["OA 1"]


def test_tramo_inexistente(admin):
    assert admin.post("/programas/tramos/999999/oa-genericos", data={}).status_code == 404
