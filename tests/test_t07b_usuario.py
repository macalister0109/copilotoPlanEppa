"""T07b – Entrar con correo o nombre de usuario (C1)."""
import pytest
from conftest import login

from app.db import consultar_uno


@pytest.fixture
def con_usuario(app, crear_usuario):
    from app.db import ejecutar

    uid = crear_usuario(email="macarena@colegio.cl")
    with app.app_context():
        ejecutar("UPDATE usuario SET usuario = %s WHERE id = %s", ("macarena", uid))
    return uid


def test_entra_con_nombre_de_usuario(client, con_usuario):
    assert login(client, email="macarena").status_code == 302
    assert client.get("/").status_code == 200


def test_usuario_no_distingue_mayusculas_ni_espacios(client, con_usuario):
    assert login(client, email="  MacArena ").status_code == 302


def test_sigue_entrando_con_correo(client, con_usuario):
    assert login(client, email="macarena@colegio.cl").status_code == 302


def test_usuario_con_clave_mala_mensaje_generico(client, con_usuario):
    r = login(client, email="macarena", password="mala")
    assert r.status_code == 200
    assert "Usuario o contraseña incorrectos".encode() in r.data


def test_bloqueo_cuenta_por_cuenta_aunque_alterne_correo_y_usuario(client, con_usuario):
    for i in range(5):
        login(client, email="macarena" if i % 2 else "macarena@colegio.cl", password="mala")
    assert login(client, email="macarena").status_code == 429
    assert login(client, email="macarena@colegio.cl").status_code == 429


def test_formulario_dice_correo_o_usuario(client, bd):
    assert "Correo o usuario".encode() in client.get("/auth/login").data


# --- Administración -----------------------------------------------------------

@pytest.fixture
def admin(client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _usuario_de(app, email):
    with app.app_context():
        return consultar_uno("SELECT usuario FROM usuario WHERE email = %s", (email,))["usuario"]


def test_admin_crea_con_nombre_de_usuario(admin, app):
    admin.post("/admin/usuarios", data={
        "nombre": "Ana", "email": "ana@colegio.cl", "usuario": " Ana.Perez ",
        "password": "Clave-segura-123", "roles": ["profesor"]})
    assert _usuario_de(app, "ana@colegio.cl") == "ana.perez"


def test_usuario_es_opcional(admin, app):
    admin.post("/admin/usuarios", data={
        "nombre": "Ana", "email": "ana@colegio.cl", "usuario": "",
        "password": "Clave-segura-123", "roles": ["profesor"]})
    assert _usuario_de(app, "ana@colegio.cl") is None


@pytest.mark.parametrize("valor", ["ab", "con espacio", "ñandú", "a@b", "x" * 41])
def test_usuario_invalido(admin, valor):
    r = admin.post("/admin/usuarios", data={
        "nombre": "Ana", "email": "ana@colegio.cl", "usuario": valor,
        "password": "Clave-segura-123", "roles": ["profesor"]})
    assert r.status_code == 200
    assert "nombre de usuario".encode() in r.data


def test_usuario_repetido(admin, con_usuario):
    r = admin.post("/admin/usuarios", data={
        "nombre": "Otra", "email": "otra@colegio.cl", "usuario": "Macarena",
        "password": "Clave-segura-123", "roles": ["profesor"]})
    assert r.status_code == 200
    assert "ya existe".encode() in r.data


def test_editar_cambia_el_usuario(admin, app, con_usuario):
    admin.post(f"/admin/usuarios/{con_usuario}", data={
        "nombre": "Macarena", "email": "macarena@colegio.cl", "usuario": "mjamett",
        "roles": ["profesor"], "activo": "1"})
    assert _usuario_de(app, "macarena@colegio.cl") == "mjamett"
