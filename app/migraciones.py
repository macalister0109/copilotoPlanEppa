"""Runner simple de migraciones .sql numeradas (migrations/NNN_nombre.sql).

Cada archivo se aplica una sola vez y queda registrado en `schema_version`.
Solo se admiten migraciones aditivas; el runner no borra nada.
"""
import re
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from .db import conectar

CARPETA = Path(__file__).resolve().parent.parent / "migrations"

_CREAR_REGISTRO = """
CREATE TABLE IF NOT EXISTS schema_version (
  version VARCHAR(100) PRIMARY KEY,
  aplicada_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def _sentencias(sql):
    """Divide un script en sentencias: quita comentarios `--` y corta en `;` de fin de línea."""
    sin_comentarios = "\n".join(
        re.sub(r"\s--\s.*$|^--.*$", "", linea) for linea in sql.splitlines()
    )
    return [s.strip() for s in re.split(r";\s*(?:\n|$)", sin_comentarios) if s.strip()]


def _archivos():
    return sorted(CARPETA.glob("[0-9][0-9][0-9]_*.sql"))


def versiones_aplicadas():
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(_CREAR_REGISTRO)
            cur.execute("SELECT version FROM schema_version ORDER BY version")
            return [f["version"] for f in cur.fetchall()]
    finally:
        conn.close()


def migrar():
    """Aplica las migraciones pendientes en orden. Devuelve la lista de versiones aplicadas."""
    ya = set(versiones_aplicadas())
    aplicadas = []
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "ALTER DATABASE CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            for archivo in _archivos():
                version = archivo.stem
                if version in ya:
                    continue
                for sentencia in _sentencias(archivo.read_text(encoding="utf-8")):
                    cur.execute(sentencia)
                cur.execute("INSERT INTO schema_version (version) VALUES (%s)", (version,))
                conn.commit()
                aplicadas.append(version)
                current_app.logger.info("Migración aplicada: %s", version)
    finally:
        conn.close()
    return aplicadas


@click.command("db-migrate")
@with_appcontext
def comando_migrar():
    """Aplica las migraciones pendientes de migrations/."""
    aplicadas = migrar()
    if aplicadas:
        for v in aplicadas:
            click.echo(f"Aplicada: {v}")
    else:
        click.echo("Sin migraciones pendientes.")
