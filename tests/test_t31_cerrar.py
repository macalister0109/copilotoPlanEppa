"""T31 – Cerrar y reabrir la EPPA (C20): solo el responsable, completa y con revisión."""
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t29_chequeos import _completar

from app.db import consultar_uno, ejecutar


def _fila(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT estado, version_edicion FROM eppa WHERE id = %s", (eppa,))


def _lista_para_cerrar(app, eppa):  # noqa: F811
    _completar(app, eppa)
    with app.app_context():
        ejecutar("UPDATE eppa SET revision_json = '{}', revision_puntaje = 20, revision_en = NOW() "
                 "WHERE id = %s", (eppa,))


def _como(client, app, eppa, rol, crear_usuario):  # noqa: F811
    otra = crear_usuario(email="ana@colegio.cl", nombre="Ana", roles=["profesor"])
    if rol:
        with app.app_context():
            ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, %s)",
                     (eppa, otra, rol))
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    return client


def test_eppa_incompleta_no_se_cierra(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/cerrar", follow_redirects=True)
    html = r.get_data(as_text=True)
    assert _fila(app, eppa)["estado"] == "borrador"
    assert "No se puede cerrar" in html
    assert "Falta la revisión de alineación" in html
    assert "Título" in html  # los motivos de los chequeos bloqueantes


def test_completa_sin_revision_no_se_cierra(app, profe, eppa):  # noqa: F811
    _completar(app, eppa)
    html = profe.post(f"/eppa/{eppa}/cerrar", follow_redirects=True).get_data(as_text=True)
    assert _fila(app, eppa)["estado"] == "borrador"
    assert "Falta la revisión de alineación" in html


def test_cerrar_y_reabrir(app, profe, eppa):  # noqa: F811
    _lista_para_cerrar(app, eppa)
    antes = _fila(app, eppa)["version_edicion"]
    r = profe.post(f"/eppa/{eppa}/cerrar")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/revision")
    fila = _fila(app, eppa)
    assert fila["estado"] == "cerrada"
    assert fila["version_edicion"] == antes + 1  # una pestaña abierta deja de guardar
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "EPPA cerrada" in html and "Reabrir" in html
    assert profe.post(f"/eppa/{eppa}/bc", data={"titulo": "otro", "duracion_horas": "8"}).status_code == 409
    j = profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "otro"}).get_json()
    assert j["cerrada"] is True
    # Cerrar de nuevo no hace nada.
    assert profe.post(f"/eppa/{eppa}/cerrar").status_code == 409

    r = profe.post(f"/eppa/{eppa}/reabrir")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/revision")
    assert _fila(app, eppa)["estado"] == "borrador"
    assert profe.post(f"/eppa/{eppa}/bc", data={"titulo": "otro", "duracion_horas": "8"}).status_code == 302
    assert profe.post(f"/eppa/{eppa}/reabrir").status_code == 409


def test_listado_muestra_cerrada(app, profe, eppa):  # noqa: F811
    _lista_para_cerrar(app, eppa)
    profe.post(f"/eppa/{eppa}/cerrar")
    assert "Cerrada" in profe.get("/eppa").get_data(as_text=True)


def test_boton_en_la_revision(app, profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "Cerrar EPPA" in html and 'disabled' in html and "Falta la revisión de alineación" in html
    _lista_para_cerrar(app, eppa)
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert f'action="/eppa/{eppa}/cerrar"' in html
    assert "Falta la revisión de alineación" not in html


def test_codocente_no_cierra_ni_reabre(app, client, eppa, crear_usuario):  # noqa: F811
    _lista_para_cerrar(app, eppa)
    c = _como(client, app, eppa, "codocente", crear_usuario)
    assert c.post(f"/eppa/{eppa}/cerrar").status_code == 403
    assert "Cerrar EPPA" not in c.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    assert c.post(f"/eppa/{eppa}/reabrir").status_code == 403
    assert "Reabrir" not in c.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert _fila(app, eppa)["estado"] == "cerrada"


def test_ajeno_recibe_404(app, client, eppa, crear_usuario):  # noqa: F811
    c = _como(client, app, eppa, None, crear_usuario)
    assert c.post(f"/eppa/{eppa}/cerrar").status_code == 404
    assert c.post(f"/eppa/{eppa}/reabrir").status_code == 404
