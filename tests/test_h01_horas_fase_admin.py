"""Horas por fase · H01 – Migración 021 y HF1 a HF4 de cada asignatura en el admin (horas pedagógicas)."""
from decimal import Decimal

import pytest
from test_t08_catalogos import _asig, _contar, _uno, admin, esp  # noqa: F401  (fixtures compartidas)

from app.db import consultar


def test_columnas(app, bd):
    with app.app_context():
        columnas = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM asignatura_modulo")}
    for n in range(1, 5):
        assert columnas[f"horas_fase{n}"]["Type"] == "decimal(6,2)" and columnas[f"horas_fase{n}"]["Null"] == "YES"


def test_crear_con_horas_por_fase(admin, app, esp):  # noqa: F811
    eid = esp()
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid), horas_fase1="44,57", horas_fase2="43.71",
                                                horas_fase3="57,43", horas_fase4=""))
    fila = _uno(app, "SELECT horas_fase1, horas_fase2, horas_fase3, horas_fase4 FROM asignatura_modulo")
    assert (fila["horas_fase1"], fila["horas_fase2"], fila["horas_fase3"], fila["horas_fase4"]) == (
        Decimal("44.57"), Decimal("43.71"), Decimal("57.43"), None)


def test_editar_muestra_y_guarda_las_horas(admin, app, esp):  # noqa: F811
    eid = esp()
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid), horas_fase1="44,57"))
    aid = _uno(app, "SELECT id FROM asignatura_modulo")["id"]
    html = admin.get(f"/admin/asignaturas/{aid}").get_data(as_text=True)
    assert 'name="horas_fase1"' in html and 'value="44,57"' in html
    admin.post(f"/admin/asignaturas/{aid}", data=_asig(especialidad_id=str(eid), horas_fase1="45", horas_fase4="41,14",
                                                       activo="1"))
    fila = _uno(app, "SELECT horas_fase1, horas_fase4 FROM asignatura_modulo")
    assert (fila["horas_fase1"], fila["horas_fase4"]) == (Decimal("45.00"), Decimal("41.14"))


@pytest.mark.parametrize("valor", ["-3", "abc", "0", "10000"])
def test_horas_invalidas(admin, app, esp, valor):  # noqa: F811
    eid = esp()
    r = admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid), horas_fase2=valor))
    assert r.status_code == 200 and "fase 2" in r.get_data(as_text=True)
    assert _contar(app, "asignatura_modulo") == 0


def test_listado_muestra_las_horas_por_fase(admin, esp):  # noqa: F811
    eid = esp()
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid), horas_fase1="44,57", horas_fase2="43,71"))
    assert "HF: 44,57 · 43,71 · – · –" in admin.get("/admin/asignaturas").get_data(as_text=True)
