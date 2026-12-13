"""T04 – Login y layout base (C1)."""
from conftest import CLAVE, login

from app.db import consultar, consultar_uno


def test_raiz_sin_sesion_redirige_a_login(client, bd):
    r = client.get("/")
    assert r.status_code == 302
    assert "/auth/login" in r.headers["Location"]


def test_pagina_login_se_muestra(client, bd):
    r = client.get("/auth/login")
    assert r.status_code == 200
    assert "Iniciar sesión".encode() in r.data


def test_login_correcto_entra_al_panel(client, crear_usuario):
    crear_usuario(nombre="Macarena")
    r = login(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/")
    panel = client.get("/")
    assert panel.status_code == 200
    assert "Macarena".encode() in panel.data


def test_email_no_distingue_mayusculas(client, crear_usuario):
    crear_usuario(email="profe@colegio.cl")
    assert login(client, email="  PROFE@Colegio.CL ").status_code == 302


def test_contrasena_incorrecta_mensaje_generico(client, crear_usuario):
    crear_usuario()
    r = login(client, password="otra")
    assert r.status_code == 200
    assert "Usuario o contraseña incorrectos".encode() in r.data
    assert client.get("/").status_code == 302


def test_usuario_inactivo_no_entra(client, crear_usuario):
    crear_usuario(activo=False)
    r = login(client)
    assert "Usuario o contraseña incorrectos".encode() in r.data
    assert client.get("/").status_code == 302


def test_usuario_inexistente_mismo_mensaje(client, bd):
    r = login(client, email="nadie@colegio.cl")
    assert "Usuario o contraseña incorrectos".encode() in r.data


def test_contrasena_se_guarda_con_hash(app, crear_usuario):
    crear_usuario(password=CLAVE)
    with app.app_context():
        fila = consultar_uno("SELECT password_hash FROM usuario WHERE email=%s", ("profe@colegio.cl",))
    assert CLAVE not in fila["password_hash"]
    assert fila["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_logout_cierra_sesion(client, crear_usuario):
    crear_usuario()
    login(client)
    r = client.post("/auth/logout")
    assert r.status_code == 302
    assert client.get("/").status_code == 302


def test_logout_por_get_no_permitido(client, crear_usuario):
    crear_usuario()
    login(client)
    assert client.get("/auth/logout").status_code == 405


def test_next_externo_no_redirige_fuera(client, crear_usuario):
    crear_usuario()
    r = client.post("/auth/login?next=https://malicioso.example/x",
                    data={"identificador": "profe@colegio.cl", "password": CLAVE})
    assert r.status_code == 302
    assert "malicioso" not in r.headers["Location"]


def test_panel_muestra_accesos_segun_rol(client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", roles=["admin"])
    login(client, email="admin@colegio.cl")
    assert "Administración".encode() in client.get("/").data
    client.post("/auth/logout")
    crear_usuario(email="profe2@colegio.cl", roles=["profesor"])
    login(client, email="profe2@colegio.cl")
    assert "Administración".encode() not in client.get("/").data


def test_panel_marca_lo_que_aun_no_existe(client, crear_usuario):
    crear_usuario(email="ambos@colegio.cl", roles=["profesor", "admin"])
    login(client, email="ambos@colegio.cl")
    html = client.get("/").data.decode()
    assert "Próximamente" not in html  # Mis EPPA existe desde T21
    assert 'href="/eppa"' in html
    assert 'href="/planes"' in html
    assert 'href="/programas"' in html     # Programas de estudio ya existe (T14)


def test_layout_tiene_viewport_y_colores(client, crear_usuario):
    crear_usuario()
    login(client)
    html = client.get("/").data.decode()
    assert 'name="viewport"' in html
    assert "app.css" in html


def test_cli_crear_admin(app, bd):
    r = app.test_cli_runner().invoke(
        args=["crear-admin"],
        input=f"Admin Colegio\nadmin@colegio.cl\nMacarena\n{CLAVE}\n{CLAVE}\n",
    )
    assert r.exit_code == 0, r.output
    assert CLAVE not in r.output
    with app.app_context():
        filas = consultar(
            "SELECT r.codigo, u.usuario FROM usuario u JOIN usuario_rol ur ON ur.usuario_id=u.id "
            "JOIN rol r ON r.id=ur.rol_id WHERE u.email=%s", ("admin@colegio.cl",))
    # La cuenta de administración también puede planificar (uso casi personal).
    assert {f["codigo"] for f in filas} == {"admin", "profesor"}
    assert filas[0]["usuario"] == "macarena"


def test_cli_crear_admin_sin_usuario(app, bd):
    r = app.test_cli_runner().invoke(
        args=["crear-admin"],
        input=f"Admin\nadmin@colegio.cl\n\n{CLAVE}\n{CLAVE}\n",
    )
    assert r.exit_code == 0, r.output
    with app.app_context():
        assert consultar_uno("SELECT usuario FROM usuario WHERE email=%s",
                             ("admin@colegio.cl",))["usuario"] is None
