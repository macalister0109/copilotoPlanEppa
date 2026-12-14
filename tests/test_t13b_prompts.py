"""T13b – Versiones de prompts (C23): ver, crear una nueva y activarla en /admin/prompts."""
import pytest
from conftest import login
from test_t12_prompts import semillas  # noqa: F401  (fixture compartida)

from app.db import consultar, consultar_uno
from app.services import prompts


@pytest.fixture
def admin(app, client, crear_usuario, semillas):  # noqa: F811
    crear_usuario(email="admin@colegio.cl", nombre="Admin Prompts", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _versiones(app, clave):
    with app.app_context():
        return consultar("SELECT id, version, activa, texto, nota, creado_por FROM prompt_plantilla "
                         "WHERE clave = %s ORDER BY version", (clave,))


def test_solo_admin(app, client, crear_usuario, semillas):  # noqa: F811
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client)
    assert client.get("/admin/prompts").status_code == 403
    assert client.get("/admin/prompts/seccion_H").status_code == 403
    assert client.post("/admin/prompts/seccion_H/nueva", data={"texto": "x"}).status_code == 403
    vid = _versiones(app, "seccion_H")[0]["id"]
    assert client.post(f"/admin/prompts/{vid}/activar").status_code == 403


def test_listado_con_todas_las_capas(admin):
    assert 'href="/admin/prompts"' in admin.get("/admin/").get_data(as_text=True)
    html = admin.get("/admin/prompts").get_data(as_text=True)
    for clave in ("sistema_base", "marco_marista", "contexto_FG", "seccion_H", "accion_ideas",
                  "revision_alineacion", "extraccion_EMTP"):
        assert f'href="/admin/prompts/{clave}"' in html
    assert "Meta de aprendizaje" in html          # el nombre de la sección H
    assert "v1" in html


def test_ver_versiones_de_una_clave(app, admin):
    html = admin.get("/admin/prompts/seccion_H").get_data(as_text=True)
    assert _versiones(app, "seccion_H")[0]["texto"][:40] in html
    assert "activa" in html.lower()
    assert admin.get("/admin/prompts/no_existe").status_code == 404


def test_crear_version_nueva_y_activarla(app, admin):
    # seccion_J: la H ya trae una segunda versión desde la migración 017 (C15).
    form = admin.get("/admin/prompts/seccion_J/nueva").get_data(as_text=True)
    assert _versiones(app, "seccion_J")[0]["texto"][:40] in form       # parte de la activa
    r = admin.post("/admin/prompts/seccion_J/nueva", follow_redirects=True,
                   data={"texto": "Nueva guía para H", "nota": "más corta", "activar": "1"})
    assert "Versión 2 de seccion_J creada y activada" in r.get_data(as_text=True)
    filas = _versiones(app, "seccion_J")
    assert [(f["version"], bool(f["activa"])) for f in filas] == [(1, False), (2, True)]
    assert filas[1]["nota"] == "más corta" and filas[1]["creado_por"] is not None
    with app.app_context():
        texto, versiones = prompts.armar("ideas", "J", "EMTP", {})
    assert "Nueva guía para H" in texto and versiones["seccion_J"] == 2


def test_crear_sin_activar_y_activar_despues(app, admin):
    admin.post("/admin/prompts/accion_ideas/nueva", data={"texto": "Borrador"})
    filas = _versiones(app, "accion_ideas")
    assert [(f["version"], bool(f["activa"])) for f in filas] == [(1, True), (2, False)]
    r = admin.post(f"/admin/prompts/{filas[1]['id']}/activar", follow_redirects=True)
    assert "Versión 2 de accion_ideas activada" in r.get_data(as_text=True)
    # Volver a la anterior también es activar.
    admin.post(f"/admin/prompts/{filas[0]['id']}/activar")
    filas = _versiones(app, "accion_ideas")
    assert [bool(f["activa"]) for f in filas] == [True, False]
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM prompt_plantilla WHERE activa AND clave = 'accion_ideas'")["n"] == 1
    assert admin.post("/admin/prompts/999999/activar").status_code == 404


def test_texto_vacio_o_clave_desconocida(app, admin):
    r = admin.post("/admin/prompts/seccion_J/nueva", data={"texto": "   ", "activar": "1"})
    assert r.status_code == 422 and "Escribe el texto" in r.get_data(as_text=True)
    r = admin.post("/admin/prompts/seccion_J/nueva", data={"texto": "x", "nota": "n" * 256})
    assert r.status_code == 422
    assert len(_versiones(app, "seccion_J")) == 1
    assert admin.post("/admin/prompts/inventada/nueva", data={"texto": "x"}).status_code == 404


def test_texto_se_muestra_escapado(app, admin):
    admin.post("/admin/prompts/seccion_H/nueva", data={"texto": "<script>alert(1)</script>"})
    html = admin.get("/admin/prompts/seccion_H").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
