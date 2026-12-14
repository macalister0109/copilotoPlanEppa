"""T07c – Cambiar mi contraseña (S3): /cuenta/clave; la temporal se cambia en el primer ingreso."""
import re
import secrets

from conftest import CLAVE, login

from app.db import consultar_uno, ejecutar

NUEVA = secrets.token_urlsafe(12)


def _cambiar(cliente, actual=CLAVE, nueva=NUEVA, repetir=None, **kw):
    return cliente.post("/cuenta/clave", data={"actual": actual, "nueva": nueva,
                                               "repetir": nueva if repetir is None else repetir}, **kw)


def test_pide_sesion(client):
    r = client.get("/cuenta/clave")
    assert r.status_code == 302 and "/auth/login" in r.headers["Location"]


def test_cambiar_clave(app, client, crear_usuario):
    crear_usuario()
    login(client)
    html = client.get("/").get_data(as_text=True)
    assert 'href="/cuenta/clave"' in html
    r = _cambiar(client, follow_redirects=True)
    assert "Contraseña cambiada" in r.get_data(as_text=True)
    client.post("/auth/logout")
    assert login(client).status_code == 200                   # la vieja ya no sirve (vuelve al form)
    assert login(client, password=NUEVA).status_code == 302


def test_errores(app, client, crear_usuario):
    crear_usuario()
    login(client)
    casos = [
        (dict(actual="incorrecta"), "La contraseña actual no es correcta"),
        (dict(nueva="corta", repetir="corta"), "al menos 10 caracteres"),
        (dict(repetir=NUEVA + "x"), "no coinciden"),
        (dict(nueva=CLAVE, repetir=CLAVE), "distinta de la actual"),
    ]
    for datos, mensaje in casos:
        r = _cambiar(client, **datos)
        assert r.status_code == 422 and mensaje in r.get_data(as_text=True), mensaje
    client.post("/auth/logout")
    assert login(client).status_code == 302                    # sigue la de siempre


def test_clave_actual_incorrecta_suma_al_bloqueo(app, client, crear_usuario):
    crear_usuario()
    login(client)
    for _ in range(5):
        _cambiar(client, actual="mala")
    r = _cambiar(client)
    assert r.status_code == 429
    assert "Demasiados intentos" in r.get_data(as_text=True)


def test_csv_obliga_a_cambiar_la_temporal(app, client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", roles=["admin"])
    login(client, email="admin@colegio.cl")
    r = client.post("/admin/usuarios/importar", data={"confirmar": "1",
                                                      "contenido": "nombre,email,roles\nNueva,nueva@colegio.cl,profesor\n"})
    temporal = re.search(r'data-email="nueva@colegio.cl" data-clave="([^"]+)"', r.get_data(as_text=True)).group(1)
    client.post("/auth/logout")

    r = login(client, email="nueva@colegio.cl", password=temporal)
    assert r.status_code == 302
    # Mientras no la cambie, cualquier página la lleva a /cuenta/clave (salir sí puede).
    for url in ("/", "/eppa", "/planes"):
        r = client.get(url)
        assert r.status_code == 302 and r.headers["Location"].endswith("/cuenta/clave"), url
    html = client.get("/cuenta/clave").get_data(as_text=True)
    assert "contraseña temporal" in html
    _cambiar(client, actual=temporal)
    assert client.get("/").status_code == 200
    with app.app_context():
        assert consultar_uno("SELECT debe_cambiar_clave FROM usuario WHERE email = 'nueva@colegio.cl'")[
            "debe_cambiar_clave"] == 0


def test_clave_puesta_por_el_admin_tambien_es_temporal(app, client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", roles=["admin"])
    uid = crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client, email="admin@colegio.cl")
    temporal = secrets.token_urlsafe(12)
    client.post(f"/admin/usuarios/{uid}", data={"nombre": "Profe", "email": "profe@colegio.cl",
                                                "password": temporal, "roles": ["profesor"], "activo": "1"})
    with app.app_context():
        assert consultar_uno("SELECT debe_cambiar_clave FROM usuario WHERE id = %s", (uid,))["debe_cambiar_clave"] == 1
        # Sin contraseña nueva, editar no la marca.
        ejecutar("UPDATE usuario SET debe_cambiar_clave = FALSE WHERE id = %s", (uid,))
    client.post(f"/admin/usuarios/{uid}", data={"nombre": "Profe 2", "email": "profe@colegio.cl",
                                                "password": "", "roles": ["profesor"], "activo": "1"})
    with app.app_context():
        assert consultar_uno("SELECT debe_cambiar_clave FROM usuario WHERE id = %s", (uid,))["debe_cambiar_clave"] == 0
