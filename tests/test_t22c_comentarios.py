"""T22c – Comentarios de codocentes y PIE por sección, para que el responsable sepa qué mejorar."""
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def ana(app, eppa, crear_usuario):  # noqa: F811
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana Pérez", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'pie')", (eppa, ana))
    return ana


def _como(client, email):
    client.post("/auth/logout")
    login(client, email=email)
    return client


def _comentar(client, eppa, texto="Falta conectar la meta con la tarea auténtica.", slug="h"):  # noqa: F811
    return client.post(f"/eppa/{eppa}/{slug}/comentarios", data={"texto": texto})


def _comentarios(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar("SELECT id, seccion, autor_id, texto, resuelto FROM eppa_comentario "
                         "WHERE eppa_id = %s ORDER BY id", (eppa,))


def test_codocente_comenta_una_seccion(app, client, eppa, ana):  # noqa: F811
    _como(client, "ana@colegio.cl")
    r = _comentar(client, eppa)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/h#comentarios")
    assert _comentarios(app, eppa) == [{"id": _comentarios(app, eppa)[0]["id"], "seccion": "h", "autor_id": ana,
                                        "texto": "Falta conectar la meta con la tarea auténtica.", "resuelto": 0}]


def test_responsable_ve_el_comentario_y_el_contador(app, client, eppa, ana):  # noqa: F811
    _comentar(_como(client, "ana@colegio.cl"), eppa)
    _como(client, "profe@colegio.cl")
    html = client.get(f"/eppa/{eppa}/h").get_data(as_text=True)
    assert "Falta conectar la meta" in html and "Ana Pérez" in html
    paso_h = re.search(rf'<a href="/eppa/{eppa}/h"[^>]*>.*?</a>', html, re.S).group(0)
    assert "1 comentario pendiente" in paso_h
    assert "1 comentario pendiente" in client.get("/eppa").get_data(as_text=True)


def test_responsable_tambien_comenta(app, profe, eppa):  # noqa: F811
    assert _comentar(profe, eppa, "Lo reviso mañana.").status_code == 302
    assert _comentarios(app, eppa)[0]["texto"] == "Lo reviso mañana."


@pytest.mark.parametrize("texto", ["", "   ", "x" * 2001])
def test_texto_invalido(app, profe, eppa, texto):  # noqa: F811
    r = _comentar(profe, eppa, texto)
    assert r.status_code == 302
    assert _comentarios(app, eppa) == []
    html = profe.get(r.headers["Location"]).get_data(as_text=True)
    assert "Escribe un comentario de hasta 2000 caracteres" in html


def test_texto_se_escapa(app, profe, eppa):  # noqa: F811
    _comentar(profe, eppa, "<script>alert(1)</script>")
    html = profe.get(f"/eppa/{eppa}/h").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_seccion_inexistente_y_ajeno(app, client, eppa, crear_usuario):  # noqa: F811
    assert _comentar(client, eppa, slug="zz").status_code == 404
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    _como(client, "otra@colegio.cl")
    assert _comentar(client, eppa).status_code == 404
    assert _comentarios(app, eppa) == []


def test_resolver_solo_responsable(app, client, eppa, ana):  # noqa: F811
    _comentar(_como(client, "ana@colegio.cl"), eppa)
    cid = _comentarios(app, eppa)[0]["id"]
    assert client.post(f"/eppa/{eppa}/comentarios/{cid}/resolver").status_code == 403
    _como(client, "profe@colegio.cl")
    r = client.post(f"/eppa/{eppa}/comentarios/{cid}/resolver")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/h#comentarios")
    assert _comentarios(app, eppa)[0]["resuelto"] == 1
    html = client.get(f"/eppa/{eppa}/h").get_data(as_text=True)
    assert "comentario pendiente" not in html and "Resuelto" in html
    client.post(f"/eppa/{eppa}/comentarios/{cid}/resolver")  # vuelve a abrirlo
    assert _comentarios(app, eppa)[0]["resuelto"] == 0


def test_borrar_solo_el_autor(app, client, eppa, ana):  # noqa: F811
    _comentar(_como(client, "ana@colegio.cl"), eppa)
    cid = _comentarios(app, eppa)[0]["id"]
    _como(client, "profe@colegio.cl")
    assert client.post(f"/eppa/{eppa}/comentarios/{cid}/borrar").status_code == 403
    _como(client, "ana@colegio.cl")
    assert client.post(f"/eppa/{eppa}/comentarios/{cid}/borrar").status_code == 302
    assert _comentarios(app, eppa) == []


def test_comentario_de_otra_eppa(app, profe, eppa, catalogo, plan):  # noqa: F811
    profe.post(f"/eppa/nueva?plan={plan}", data={"periodo": "2", "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        otra = consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]
    _comentar(profe, otra)
    cid = _comentarios(app, otra)[0]["id"]
    assert profe.post(f"/eppa/{eppa}/comentarios/{cid}/resolver").status_code == 404
    assert profe.post(f"/eppa/{eppa}/comentarios/{cid}/borrar").status_code == 404


def test_se_comenta_aunque_este_cerrada(app, client, eppa, ana):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    assert _comentar(_como(client, "ana@colegio.cl"), eppa).status_code == 302
    assert len(_comentarios(app, eppa)) == 1


def test_codocente_ve_el_formulario_de_comentario(client, eppa, ana):  # noqa: F811
    html = _como(client, "ana@colegio.cl").get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    assert f'action="/eppa/{eppa}/bc/comentarios"' in html
    assert "<fieldset disabled" in html  # la sección sigue en solo lectura
