"""Fixtures comunes de pytest.

La BD de test se toma de TEST_DB_NAME (por defecto 'copiloto_test') y por seguridad
debe terminar en '_test': nunca se toca otra base.
"""
import os
import secrets

import pymysql
import pytest
from dotenv import load_dotenv

from app import create_app

load_dotenv()

TEST_DB_NAME = os.environ.get("TEST_DB_NAME", "copiloto_test")

# Contraseñas de prueba generadas en cada corrida: ninguna clave queda escrita en el repo
# (los escáneres de secretos, como GitGuardian, marcan las literales).
CLAVE = secrets.token_urlsafe(16)
CLAVE_2 = secrets.token_urlsafe(16)

# Tablas que llenan las migraciones (catálogos fijos): la limpieza entre tests no las toca.
TABLAS_SEMILLA = {"schema_version", "rol"}


def _config_test():
    if not TEST_DB_NAME.endswith("_test"):
        raise RuntimeError(f"La BD de test debe terminar en '_test' (recibido: {TEST_DB_NAME!r})")
    return {
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,  # T05 lo prueba activado explícitamente
        "SECRET_KEY": secrets.token_hex(32),
        "DB_HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "DB_PORT": int(os.environ.get("DB_PORT", "3306")),
        "DB_USER": os.environ.get("DB_USER", "root"),
        "DB_PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "DB_NAME": TEST_DB_NAME,
    }


@pytest.fixture(scope="session")
def bd_test():
    """Crea la BD de test si no existe y devuelve su configuración."""
    cfg = _config_test()
    conn = pymysql.connect(
        host=cfg["DB_HOST"], port=cfg["DB_PORT"], user=cfg["DB_USER"], password=cfg["DB_PASSWORD"]
    )
    try:
        with conn.cursor() as cur:
            # El nombre no puede ir como parámetro; ya se validó que termina en _test.
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{cfg['DB_NAME']}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()
    return cfg


def _conexion_servidor(cfg):
    return pymysql.connect(
        host=cfg["DB_HOST"], port=cfg["DB_PORT"], user=cfg["DB_USER"], password=cfg["DB_PASSWORD"]
    )


def recrear_bd_test(cfg):
    """Borra y crea de nuevo la BD de test. Solo acepta nombres terminados en _test."""
    nombre = cfg["DB_NAME"]
    if not nombre.endswith("_test"):
        raise RuntimeError(f"Me niego a recrear una BD que no es de test: {nombre!r}")
    conn = _conexion_servidor(cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{nombre}`")
            cur.execute(
                f"CREATE DATABASE `{nombre}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()


@pytest.fixture
def bd_vacia(bd_test):
    """BD de test recién creada, sin tablas."""
    recrear_bd_test(bd_test)
    return bd_test


@pytest.fixture
def app(bd_test):
    return create_app(bd_test)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture(scope="session")
def bd_migrada(bd_test):
    """BD de test recreada y migrada una vez por sesión."""
    recrear_bd_test(bd_test)
    app = create_app(bd_test)
    with app.app_context():
        from app.migraciones import migrar
        migrar()
    return bd_test


@pytest.fixture
def bd(bd_migrada):
    """BD migrada y sin datos al inicio de cada test (solo en la BD _test)."""
    if not bd_migrada["DB_NAME"].endswith("_test"):
        raise RuntimeError("Limpieza permitida solo en la BD de test")
    # Otros tests (T02) recrean la BD: re-migrar es un no-op si ya está al día.
    with create_app(bd_migrada).app_context():
        from app.migraciones import migrar
        migrar()
    conn = pymysql.connect(
        host=bd_migrada["DB_HOST"], port=bd_migrada["DB_PORT"], user=bd_migrada["DB_USER"],
        password=bd_migrada["DB_PASSWORD"], database=bd_migrada["DB_NAME"],
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES")
            tablas = [f[0] for f in cur.fetchall() if f[0] not in TABLAS_SEMILLA]
            cur.execute("SET FOREIGN_KEY_CHECKS = 0")
            for t in tablas:
                cur.execute(f"DELETE FROM `{t}`")
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()
    finally:
        conn.close()
    return bd_migrada


@pytest.fixture
def crear_usuario(app, bd):
    """Crea un usuario con roles. Uso: crear_usuario('a@b.cl', roles=['profesor'])."""
    from app.auth.modelo import crear_usuario as _crear

    def _f(email="profe@colegio.cl", password=CLAVE, nombre="Profe Prueba",
           roles=("profesor",), activo=True):
        with app.app_context():
            return _crear(nombre=nombre, email=email, password=password, roles=roles, activo=activo)

    return _f


def login(client, email="profe@colegio.cl", password=CLAVE):
    return client.post("/auth/login", data={"identificador": email, "password": password})
