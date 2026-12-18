"""Profesor tutor · U02 – «Tutor de» en la ficha del usuario (C3, C4)."""
from datetime import date

import pytest
from conftest import CLAVE
from test_t07_usuarios import admin  # noqa: F401  (fixture compartida)

from app.db import consultar_uno, ejecutar

ANIO = date.today().year


@pytest.fixture
def cursos(app, bd):
    with app.app_context():
        return {
            "3F": ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (%s, 3, 'F')", (ANIO,)),
            "4G": ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (%s, 4, 'G')", (ANIO + 1,)),
            "viejo": ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (%s, 2, 'A')", (ANIO - 1,)),
        }


def _datos(**extra):
    datos = {"nombre": "Ana Pérez", "email": "ana@colegio.cl", "password": CLAVE, "roles": ["profesor"]}
    datos.update(extra)
    return datos


def _tutor(app, curso_id):
    with app.app_context():
        return consultar_uno("SELECT tutor_id FROM curso WHERE id = %s", (curso_id,))["tutor_id"]


def _id(app, email="ana@colegio.cl"):
    with app.app_context():
        return consultar_uno("SELECT id FROM usuario WHERE email = %s", (email,))["id"]


def _sin_espacios(client, url):
    return " ".join(client.get(url).get_data(as_text=True).split())


def test_casillas_con_cursos_del_anio_y_siguientes(admin, cursos):  # noqa: F811
    html = _sin_espacios(admin, "/admin/usuarios")
    assert f'name="tutor_de" value="{cursos["3F"]}"' in html and f"3° F {ANIO}" in html
    assert f'name="tutor_de" value="{cursos["4G"]}"' in html
    assert f'value="{cursos["viejo"]}"' not in html


def test_crear_tutor_y_ver_en_ficha_cursos_y_listado(admin, app, cursos):  # noqa: F811
    assert admin.post("/admin/usuarios", data=_datos(tutor_de=[str(cursos["3F"])])).status_code == 302
    uid = _id(app)
    assert _tutor(app, cursos["3F"]) == uid
    assert f'id="tutor-{cursos["3F"]}" checked' in _sin_espacios(admin, f"/admin/usuarios/{uid}")
    assert f"Tutor de 3° F {ANIO}" in _sin_espacios(admin, "/admin/usuarios")
    assert "Tutor: Ana Pérez" in _sin_espacios(admin, f"/admin/cursos?anio={ANIO}")


def test_desmarcar_deja_el_curso_sin_tutor(admin, app, cursos):  # noqa: F811
    admin.post("/admin/usuarios", data=_datos(tutor_de=[str(cursos["3F"])]))
    uid = _id(app)
    r = admin.post(f"/admin/usuarios/{uid}", data=_datos(password="", activo="1"))
    assert r.status_code == 302 and _tutor(app, cursos["3F"]) is None


def test_curso_con_otro_tutor_da_error(admin, app, cursos, crear_usuario):  # noqa: F811
    otro = crear_usuario(email="beto@colegio.cl", nombre="Beto Rojas")
    with app.app_context():
        ejecutar("UPDATE curso SET tutor_id = %s WHERE id = %s", (otro, cursos["3F"]))
    r = admin.post("/admin/usuarios", data=_datos(tutor_de=[str(cursos["3F"])]))
    assert r.status_code == 200
    assert f"3° F {ANIO} ya tiene tutor: Beto Rojas" in r.get_data(as_text=True)
    assert _tutor(app, cursos["3F"]) == otro
    with app.app_context():
        assert consultar_uno("SELECT id FROM usuario WHERE email = 'ana@colegio.cl'") is None


@pytest.mark.parametrize("valor", ["999999", "abc"])
def test_curso_invalido(admin, app, cursos, valor):  # noqa: F811
    r = admin.post("/admin/usuarios", data=_datos(tutor_de=[valor]))
    assert r.status_code == 200 and "Elige cursos válidos para la tutoría." in r.get_data(as_text=True)


def test_tutoria_de_un_anio_pasado_se_conserva(admin, app, cursos):  # noqa: F811
    admin.post("/admin/usuarios", data=_datos())
    uid = _id(app)
    with app.app_context():
        ejecutar("UPDATE curso SET tutor_id = %s WHERE id = %s", (uid, cursos["viejo"]))
    html = _sin_espacios(admin, f"/admin/usuarios/{uid}")
    assert f'id="tutor-{cursos["viejo"]}" checked' in html
    r = admin.post(f"/admin/usuarios/{uid}", data=_datos(password="", activo="1", tutor_de=[str(cursos["viejo"])]))
    assert r.status_code == 302 and _tutor(app, cursos["viejo"]) == uid
