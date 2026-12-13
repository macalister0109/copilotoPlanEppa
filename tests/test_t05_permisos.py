"""T05 – Roles y CSRF (C2, C4)."""
import re

import pytest
from conftest import login
from permisos import TODOS, normalizar

from app import create_app


def _llamar(client, metodo, ruta):
    return client.open(ruta, method=metodo)


@pytest.mark.parametrize("metodo,ruta,permitidos", [r[:3] for r in normalizar() if r[2] is not None])
def test_sin_sesion_redirige_a_login(client, bd, metodo, ruta, permitidos):
    r = _llamar(client, metodo, ruta)
    assert r.status_code == 302
    assert "/auth/login" in r.headers["Location"]


CASOS = [(m, ruta, permitidos, ok, rol)
         for (m, ruta, permitidos, ok) in normalizar() if permitidos for rol in TODOS]


@pytest.mark.parametrize("metodo,ruta,permitidos,ok,rol", CASOS)
def test_matriz_de_permisos(client, crear_usuario, metodo, ruta, permitidos, ok, rol):
    crear_usuario(email=f"{rol}@colegio.cl", roles=[rol])
    login(client, email=f"{rol}@colegio.cl")
    r = _llamar(client, metodo, ruta)
    if rol in permitidos:
        assert r.status_code in ok, f"{rol} debería entrar a {metodo} {ruta} (dio {r.status_code})"
    else:
        assert r.status_code in (403, 404), f"{rol} NO debería entrar a {metodo} {ruta}"


def test_varios_roles_suman_permisos(client, crear_usuario):
    crear_usuario(email="mj@colegio.cl", roles=["profesor", "admin"])
    login(client, email="mj@colegio.cl")
    assert client.get("/admin/").status_code == 200


def test_403_tiene_pagina_en_espanol(client, crear_usuario):
    crear_usuario(roles=["profesor"])
    login(client)
    r = client.get("/admin/")
    assert r.status_code == 403
    assert "No tienes permiso".encode() in r.data


def test_404_en_espanol(client, bd):
    r = client.get("/no-existe")
    assert r.status_code == 404
    assert "No encontramos".encode() in r.data


# --- CSRF activado ---------------------------------------------------------

@pytest.fixture
def client_csrf(bd_test, bd):
    app = create_app(dict(bd_test, WTF_CSRF_ENABLED=True))
    return app.test_client()


def _token(client):
    html = client.get("/auth/login").data.decode()
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def test_post_sin_csrf_es_rechazado(client_csrf, crear_usuario):
    crear_usuario()
    r = client_csrf.post("/auth/login", data={"identificador": "profe@colegio.cl", "password": "Clave-segura-123"})
    assert r.status_code == 400


def test_post_con_csrf_en_formulario_funciona(client_csrf, crear_usuario):
    crear_usuario()
    r = client_csrf.post("/auth/login", data={
        "identificador": "profe@colegio.cl", "password": "Clave-segura-123", "csrf_token": _token(client_csrf)})
    assert r.status_code == 302


def test_post_con_csrf_en_cabecera_funciona(client_csrf, crear_usuario):
    """Las llamadas fetch (IA, autoguardado) mandan el token en X-CSRFToken."""
    crear_usuario()
    token = _token(client_csrf)
    r = client_csrf.post("/auth/login", data={"identificador": "profe@colegio.cl", "password": "Clave-segura-123"},
                         headers={"X-CSRFToken": token})
    assert r.status_code == 302


def test_meta_csrf_disponible_para_fetch(client_csrf, bd):
    html = client_csrf.get("/auth/login").data.decode()
    assert re.search(r'<meta name="csrf-token" content="[^"]+"', html)
