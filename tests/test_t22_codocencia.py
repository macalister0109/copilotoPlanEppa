"""T22 – Codocencia: el responsable agrega o quita codocentes y docentes PIE (C3, C14b)."""
import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, ejecutar


@pytest.fixture
def colegas(app, catalogo, crear_usuario):  # noqa: F811
    ids = {
        "ana": crear_usuario(email="ana@colegio.cl", nombre="Ana Pérez", roles=["profesor"]),
        "pia": crear_usuario(email="pia@colegio.cl", nombre="Pía Soto", roles=["profesor", "admin"]),
        "admin": crear_usuario(email="solo-admin@colegio.cl", nombre="Ana Admin", roles=["admin"]),
    }
    # P06: la búsqueda muestra a los profesores de la especialidad de la EPPA (Programación).
    with app.app_context():
        for clave in ("ana", "pia", "admin"):
            ejecutar("INSERT INTO usuario_especialidad VALUES (%s, %s)", (ids[clave], catalogo["esp"]))
    return ids


def _docentes(app, eppa):  # noqa: F811
    with app.app_context():
        return {(d["usuario_id"], d["rol_eppa"]) for d in consultar(
            "SELECT usuario_id, rol_eppa FROM eppa_docente WHERE eppa_id = %s", (eppa,))}


def _agregar(client, eppa, usuario, rol="codocente"):  # noqa: F811
    return client.post(f"/eppa/{eppa}/docentes", data={"accion": "agregar", "usuario_id": str(usuario),
                                                        "rol": rol})


def test_responsable_ve_docentes(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/docentes").get_data(as_text=True)
    assert "Macarena" in html and "Responsable" in html


def test_seccion_a_enlaza_docentes_al_responsable(profe, eppa):  # noqa: F811
    assert f'href="/eppa/{eppa}/docentes"' in profe.get(f"/eppa/{eppa}/a").get_data(as_text=True)


def test_buscar_solo_profesores_activos_que_no_estan(app, profe, eppa, colegas):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE usuario SET activo = FALSE WHERE id = %s", (colegas["pia"],))
    html = profe.get(f"/eppa/{eppa}/docentes?q=ana").get_data(as_text=True)
    assert "Ana Pérez" in html and "ana@colegio.cl" in html
    assert "Ana Admin" not in html  # sin rol profesor
    html = profe.get(f"/eppa/{eppa}/docentes?q=soto").get_data(as_text=True)
    assert "Pía Soto" not in html  # inactiva
    html = profe.get(f"/eppa/{eppa}/docentes?q=macarena").get_data(as_text=True)
    assert 'name="usuario_id"' not in html  # ya es docente


def test_buscar_con_comodines_no_lista_todo(profe, eppa, colegas):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/docentes?q=%25%25").get_data(as_text=True)
    assert "Ana Pérez" not in html


def test_busqueda_muy_corta(profe, eppa, colegas):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/docentes?q=a").get_data(as_text=True)
    assert "al menos 2 letras" in html and "Ana Pérez" not in html


def test_agregar_codocente_y_pie(app, profe, eppa, catalogo, colegas):  # noqa: F811
    assert _agregar(profe, eppa, colegas["ana"]).status_code == 302
    assert _agregar(profe, eppa, colegas["pia"], "pie").status_code == 302
    assert _docentes(app, eppa) == {(catalogo["profe"], "responsable"), (colegas["ana"], "codocente"),
                                    (colegas["pia"], "pie")}


def test_codocente_ve_la_eppa_pero_no_la_edita(app, client, eppa, colegas):  # noqa: F811
    """T22b: solo el responsable edita; codocentes y PIE leen y revisan."""
    _agregar(client, eppa, colegas["ana"])
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    assert "EPPA 03" in client.get("/eppa").get_data(as_text=True)
    assert client.post(f"/eppa/{eppa}/bc", data={"titulo": "Compartida"}).status_code == 403


@pytest.mark.parametrize("caso", ["admin", "repetido", "inexistente", "rol"])
def test_agregar_invalido(app, profe, eppa, colegas, caso):  # noqa: F811
    _agregar(profe, eppa, colegas["ana"])
    antes = _docentes(app, eppa)
    usuario, rol = {"admin": (colegas["admin"], "codocente"), "repetido": (colegas["ana"], "pie"),
                    "inexistente": (999999, "codocente"), "rol": (colegas["pia"], "responsable")}[caso]
    r = _agregar(profe, eppa, usuario, rol)
    assert r.status_code == 400
    assert _docentes(app, eppa) == antes


def test_quitar(app, profe, eppa, catalogo, colegas):  # noqa: F811
    _agregar(profe, eppa, colegas["ana"])
    r = profe.post(f"/eppa/{eppa}/docentes", data={"accion": "quitar", "usuario_id": str(colegas["ana"])})
    assert r.status_code == 302
    assert _docentes(app, eppa) == {(catalogo["profe"], "responsable")}


def test_no_se_quita_al_responsable(app, profe, eppa, catalogo):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/docentes", data={"accion": "quitar", "usuario_id": str(catalogo["profe"])})
    assert r.status_code == 400
    assert _docentes(app, eppa) == {(catalogo["profe"], "responsable")}


def test_codocente_no_gestiona_docentes(app, client, eppa, colegas):  # noqa: F811
    _agregar(client, eppa, colegas["ana"])
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    assert client.get(f"/eppa/{eppa}/docentes").status_code == 403
    assert _agregar(client, eppa, colegas["pia"]).status_code == 403
    assert f'href="/eppa/{eppa}/docentes"' not in client.get(f"/eppa/{eppa}/a").get_data(as_text=True)


def test_ajeno_recibe_404(client, eppa, colegas):  # noqa: F811
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    assert client.get(f"/eppa/{eppa}/docentes").status_code == 404
    assert _agregar(client, eppa, colegas["ana"]).status_code == 404


def test_cerrada_no_cambia_docentes(app, profe, eppa, colegas):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    assert _agregar(profe, eppa, colegas["ana"]).status_code == 409
