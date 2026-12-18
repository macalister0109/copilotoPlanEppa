"""Profesores por especialidad · P03 – Columna opcional `especialidades` en el CSV de usuarios (C3)."""
import io

import pytest
from test_t07_usuarios import admin  # noqa: F401  (fixture compartida)

from app.db import consultar, ejecutar


@pytest.fixture
def esps(app, bd):
    with app.app_context():
        return {
            "prog": ejecutar("INSERT INTO especialidad (nombre) VALUES ('Programación')"),
            "fg": ejecutar("INSERT INTO especialidad (nombre, clase) VALUES ('Formación General', 'formacion_general')"),
        }


def _subir(client, texto, encoding="utf-8"):
    return client.post("/admin/usuarios/importar",
                       data={"archivo": (io.BytesIO(texto.encode(encoding)), "u.csv")},
                       content_type="multipart/form-data")


def _esps_de(app, email):
    with app.app_context():
        return {f["nombre"] for f in consultar(
            "SELECT e.nombre FROM usuario_especialidad ue JOIN usuario u ON u.id = ue.usuario_id "
            "JOIN especialidad e ON e.id = ue.especialidad_id WHERE u.email = %s", (email,))}


CSV = ("nombre;email;roles;especialidades\n"
       "Bea;bea@colegio.cl;profesor;Programación|formacion general\n"
       "Ciro;ciro@colegio.cl;profesor;\n"
       "Dora;dora@colegio.cl;profesor;Gastronomía\n")


def test_vista_previa_muestra_especialidades_y_errores(admin, esps):  # noqa: F811
    html = _subir(admin, CSV).get_data(as_text=True)
    assert "2 filas válidas" in html and "1 con errores" in html
    assert "especialidad desconocida: Gastronomía" in html
    assert "Programación, Formación General" in html


def test_confirmar_asigna_las_especialidades(admin, app, esps):  # noqa: F811
    admin.post("/admin/usuarios/importar", data={"contenido": CSV, "confirmar": "1"})
    assert _esps_de(app, "bea@colegio.cl") == {"Programación", "Formación General"}
    assert _esps_de(app, "ciro@colegio.cl") == set()
    with app.app_context():
        assert not consultar("SELECT id FROM usuario WHERE email = 'dora@colegio.cl'")


def test_csv_sin_la_columna_se_importa_como_antes(admin, app, esps):  # noqa: F811
    admin.post("/admin/usuarios/importar",
               data={"contenido": "nombre,email,roles\nBea,bea@colegio.cl,profesor\n", "confirmar": "1"})
    with app.app_context():
        assert consultar("SELECT id FROM usuario WHERE email = 'bea@colegio.cl'")
    assert _esps_de(app, "bea@colegio.cl") == set()


def test_la_ayuda_menciona_la_columna(admin):  # noqa: F811
    html = admin.get("/admin/usuarios/importar").get_data(as_text=True)
    assert "<strong>especialidades</strong>" in html
