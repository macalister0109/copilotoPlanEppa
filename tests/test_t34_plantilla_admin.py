"""T34 – Plantilla configurable (C22b): el admin sube o reemplaza el Word oficial."""
import io

import pytest
from conftest import login
from plantilla_eppa_falsa import TITULOS, docx as plantilla_falsa

from app.db import consultar_uno
from app.services import exportar

URL = "/admin/plantilla-eppa"


@pytest.fixture
def admin(app, client, crear_usuario, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _subir(cliente, contenido, nombre="FORMATO EPPA-2027.docx"):
    return cliente.post(URL, data={"archivo": (io.BytesIO(contenido), nombre)},
                        content_type="multipart/form-data", follow_redirects=True)


def test_solo_admin(app, client, crear_usuario):
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client)
    assert client.get(URL).status_code == 403
    assert _subir(client, plantilla_falsa()).status_code == 403


def test_sin_plantilla_y_enlace_desde_inicio(admin):
    assert 'href="/admin/plantilla-eppa"' in admin.get("/admin/").get_data(as_text=True)
    html = admin.get(URL).get_data(as_text=True)
    assert "Aún no hay una plantilla" in html
    assert 'enctype="multipart/form-data"' in html


def test_subir_plantilla_valida(app, admin):
    html = _subir(admin, plantilla_falsa()).get_data(as_text=True)
    assert "Plantilla EPPA actualizada" in html
    with app.app_context():
        assert exportar.plantilla_actual() == plantilla_falsa()
        assert exportar.datos_plantilla()["nombre"] == "FORMATO EPPA-2027.docx"
    assert "FORMATO EPPA-2027.docx" in admin.get(URL).get_data(as_text=True)
    r = admin.get(f"{URL}/descargar")
    assert r.status_code == 200 and r.data == plantilla_falsa()
    assert "FORMATO EPPA-2027.docx" in r.headers["Content-Disposition"]


def test_plantilla_invalida_no_reemplaza_la_vigente(app, admin):
    _subir(admin, plantilla_falsa())
    with app.app_context():
        antes = consultar_uno("SELECT valor FROM config WHERE clave = 'plantilla_eppa_docx'")["valor"]
    html = _subir(admin, plantilla_falsa(titulos=[t for t in TITULOS if t != "Evaluaciones"]),
                  nombre="mala.docx").get_data(as_text=True)
    assert "Evaluaciones" in html and "La plantilla vigente no cambió" in html
    html = _subir(admin, b"no es un word", nombre="otro.docx").get_data(as_text=True)
    assert "no es un Word" in html
    with app.app_context():
        assert consultar_uno("SELECT valor FROM config WHERE clave = 'plantilla_eppa_docx'")["valor"] == antes
        assert exportar.datos_plantilla()["nombre"] == "FORMATO EPPA-2027.docx"


def test_sin_archivo_o_extension_incorrecta(admin):
    html = admin.post(URL, data={}, content_type="multipart/form-data",
                      follow_redirects=True).get_data(as_text=True)
    assert "Elige el archivo Word" in html
    html = _subir(admin, plantilla_falsa(), nombre="plantilla.pdf").get_data(as_text=True)
    assert "debe ser un Word (.docx)" in html


def test_descargar_sin_plantilla_da_404(admin):
    assert admin.get(f"{URL}/descargar").status_code == 404
