"""OA genéricos · G04 – Los OA genéricos agregados aparecen en el plan anual, también en planes ya creados."""
from test_t20_plan_anual import _asignaciones, _crear, _plan_id, catalogo, profe  # noqa: F401

from app.db import consultar_uno
from app.programas import genericos


def test_plan_existente_muestra_y_guarda_los_nuevos(app, profe, catalogo):  # noqa: F811
    pid, ids = catalogo["programa"]("PBD", oas=[("OA 1", "OA", []), ("OA C", "OA_generico", [])])
    _crear(profe, catalogo)
    plan = _plan_id(app)
    with app.app_context():
        tramo = consultar_uno("SELECT * FROM programa_tramo WHERE programa_id = %s", (pid,))
        genericos.guardar(tramo, {"C", "H", "K"})
        h = consultar_uno("SELECT id FROM objetivo WHERE tramo_id = %s AND codigo = 'OA H'", (tramo["id"],))["id"]
    html = profe.get(f"/planes/{plan}").data.decode()
    assert f'name="p-2-{h}-0"' in html and f'name="p-1-{ids["OA C"]}-0"' in html
    assert "Manejar tecnologías de la información y comunicación" in html
    assert profe.post(f"/planes/{plan}", data={f"p-2-{h}-0": "1"}).status_code == 302
    assert _asignaciones(app, plan) == {(2, h, None)}
