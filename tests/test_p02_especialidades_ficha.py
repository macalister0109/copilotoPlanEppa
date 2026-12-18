"""Profesores por especialidad · P02 – Especialidades en la ficha del usuario y en el listado (C2)."""
import pytest
from conftest import CLAVE
from test_t07_usuarios import admin  # noqa: F401  (fixture compartida)

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def esps(app, bd):
    with app.app_context():
        return {
            "prog": ejecutar("INSERT INTO especialidad (nombre) VALUES ('Programación')"),
            "cm": ejecutar("INSERT INTO especialidad (nombre) VALUES ('Construcciones metálicas')"),
            "vieja": ejecutar("INSERT INTO especialidad (nombre, activo) VALUES ('Antigua', FALSE)"),
        }


def _esps_de(app, email):
    with app.app_context():
        return {f["especialidad_id"] for f in consultar(
            "SELECT ue.especialidad_id FROM usuario_especialidad ue JOIN usuario u ON u.id = ue.usuario_id "
            "WHERE u.email = %s", (email,))}


def _nuevo(client, **extra):
    datos = {"nombre": "Ana Pérez", "email": "ana@colegio.cl", "password": CLAVE, "roles": ["profesor"]}
    datos.update(extra)
    return client.post("/admin/usuarios", data=datos)


def test_formulario_muestra_las_especialidades_activas(admin, esps):  # noqa: F811
    html = admin.get("/admin/usuarios").get_data(as_text=True)
    assert f'name="especialidades" value="{esps["prog"]}"' in html
    assert f'name="especialidades" value="{esps["cm"]}"' in html
    assert "Antigua" not in html


def test_crear_con_varias_especialidades(admin, app, esps):  # noqa: F811
    r = _nuevo(admin, especialidades=[str(esps["prog"]), str(esps["cm"])])
    assert r.status_code == 302
    assert _esps_de(app, "ana@colegio.cl") == {esps["prog"], esps["cm"]}


def test_crear_sin_especialidades_es_valido(admin, app, esps):  # noqa: F811
    assert _nuevo(admin).status_code == 302
    assert _esps_de(app, "ana@colegio.cl") == set()


@pytest.mark.parametrize("valor", ["999999", "abc", "vieja"])
def test_especialidad_invalida(admin, app, esps, valor):  # noqa: F811
    valor = str(esps["vieja"]) if valor == "vieja" else valor
    r = _nuevo(admin, especialidades=[valor])
    assert r.status_code == 200 and "Elige especialidades válidas." in r.get_data(as_text=True)
    with app.app_context():
        assert consultar_uno("SELECT id FROM usuario WHERE email = 'ana@colegio.cl'") is None


def test_editar_cambia_y_muestra_las_especialidades(admin, app, esps):  # noqa: F811
    _nuevo(admin, especialidades=[str(esps["prog"])])
    with app.app_context():
        uid = consultar_uno("SELECT id FROM usuario WHERE email = 'ana@colegio.cl'")["id"]
    html = " ".join(admin.get(f"/admin/usuarios/{uid}").get_data(as_text=True).split())
    assert f'id="esp-{esps["prog"]}" checked' in html
    assert f'id="esp-{esps["cm"]}" checked' not in html
    r = admin.post(f"/admin/usuarios/{uid}", data={"nombre": "Ana Pérez", "email": "ana@colegio.cl",
                                                    "roles": ["profesor"], "activo": "1",
                                                    "especialidades": [str(esps["cm"])]})
    assert r.status_code == 302
    assert _esps_de(app, "ana@colegio.cl") == {esps["cm"]}


def test_editar_conserva_una_especialidad_inactiva_ya_asignada(admin, app, esps):  # noqa: F811
    _nuevo(admin)
    with app.app_context():
        uid = consultar_uno("SELECT id FROM usuario WHERE email = 'ana@colegio.cl'")["id"]
        ejecutar("INSERT INTO usuario_especialidad VALUES (%s, %s)", (uid, esps["vieja"]))
    html = " ".join(admin.get(f"/admin/usuarios/{uid}").get_data(as_text=True).split())
    assert f'id="esp-{esps["vieja"]}" checked' in html and "Antigua (inactiva)" in html
    r = admin.post(f"/admin/usuarios/{uid}", data={"nombre": "Ana Pérez", "email": "ana@colegio.cl",
                                                    "roles": ["profesor"], "activo": "1",
                                                    "especialidades": [str(esps["vieja"])]})
    assert r.status_code == 302 and _esps_de(app, "ana@colegio.cl") == {esps["vieja"]}


def test_listado_muestra_las_especialidades(admin, esps):  # noqa: F811
    _nuevo(admin, especialidades=[str(esps["prog"]), str(esps["cm"])])
    html = admin.get("/admin/usuarios").get_data(as_text=True)
    assert "Construcciones metálicas · Programación" in html
