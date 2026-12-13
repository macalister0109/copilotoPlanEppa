"""Acceso a la base de datos (MariaDB/MySQL vía PyMySQL).

Regla del proyecto: TODO el SQL va con parámetros (%s). Nunca se arma SQL con
f-strings, `%` ni `.format()` con datos (lo vigila tests/test_t03_db.py).

- `conectar()`: conexión nueva e independiente (migraciones, chequeos).
- `consultar`, `consultar_uno`, `ejecutar`: usan una conexión por contexto de app
  (una por request), en autocommit.
- `transaccion()`: bloque atómico; confirma al salir y revierte si hay excepción.
"""
from contextlib import contextmanager

import pymysql
from flask import current_app, g


def conectar(autocommit=False):
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["DB_HOST"],
        port=cfg["DB_PORT"],
        user=cfg["DB_USER"],
        password=cfg["DB_PASSWORD"],
        database=cfg["DB_NAME"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=3,
        autocommit=autocommit,
    )


def _conexion():
    if "bd" not in g:
        g.bd = conectar(autocommit=True)
    return g.bd


def cerrar_conexion(_exc=None):
    conn = g.pop("bd", None)
    if conn is not None:
        conn.close()


def consultar(sql, params=()):
    with _conexion().cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def consultar_uno(sql, params=()):
    with _conexion().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def ejecutar(sql, params=()):
    """Ejecuta INSERT/UPDATE/DELETE. Devuelve lastrowid si hubo inserción, si no rowcount."""
    with _conexion().cursor() as cur:
        filas = cur.execute(sql, params)
        return cur.lastrowid or filas


@contextmanager
def transaccion():
    conn = _conexion()
    conn.begin()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_app(app):
    app.teardown_appcontext(cerrar_conexion)
