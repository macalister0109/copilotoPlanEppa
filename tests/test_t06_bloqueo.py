"""T06 – Bloqueo por intentos fallidos (C1)."""
from conftest import login

from app.db import ejecutar


def _fallar(client, n, email="profe@colegio.cl"):
    for _ in range(n):
        login(client, email=email, password="mala")


def test_cinco_fallos_bloquean_aunque_la_clave_sea_correcta(client, crear_usuario):
    crear_usuario()
    _fallar(client, 5)
    r = login(client)
    assert r.status_code == 429
    assert "Demasiados intentos".encode() in r.data
    assert client.get("/").status_code == 302


def test_cuatro_fallos_aun_permiten_entrar(client, crear_usuario):
    crear_usuario()
    _fallar(client, 4)
    assert login(client).status_code == 302


def test_login_exitoso_limpia_los_fallos(client, crear_usuario):
    crear_usuario()
    _fallar(client, 4)
    login(client)
    client.post("/auth/logout")
    _fallar(client, 4)
    assert login(client).status_code == 302


def test_fallos_antiguos_no_cuentan(app, client, crear_usuario):
    crear_usuario()
    with app.app_context():
        for _ in range(5):
            ejecutar("INSERT INTO intento_login (email, creado_en) "
                     "VALUES (%s, NOW() - INTERVAL 16 MINUTE)", ("profe@colegio.cl",))
    assert login(client).status_code == 302


def test_bloqueo_es_por_correo(client, crear_usuario):
    crear_usuario(email="a@colegio.cl")
    crear_usuario(email="b@colegio.cl")
    _fallar(client, 5, email="a@colegio.cl")
    assert login(client, email="b@colegio.cl").status_code == 302


def test_correo_inexistente_tambien_se_bloquea(client, bd):
    """Mismo comportamiento exista o no el correo: no revela cuentas."""
    _fallar(client, 5, email="nadie@colegio.cl")
    assert login(client, email="nadie@colegio.cl").status_code == 429
