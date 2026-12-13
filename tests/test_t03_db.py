"""T03 – Capa de acceso a datos (C25)."""
import re
from pathlib import Path

import pytest

from app.db import consultar, consultar_uno, ejecutar, transaccion


def test_ejecutar_y_consultar_con_parametros(app, bd):
    with app.app_context():
        nuevo_id = ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", ("Programación",))
        assert nuevo_id > 0
        filas = consultar("SELECT id, nombre FROM especialidad WHERE nombre = %s", ("Programación",))
        assert filas == [{"id": nuevo_id, "nombre": "Programación"}]


def test_consultar_uno_devuelve_none_si_no_hay(app, bd):
    with app.app_context():
        assert consultar_uno("SELECT id FROM especialidad WHERE id = %s", (999999,)) is None


def test_parametros_no_permiten_inyeccion(app, bd):
    with app.app_context():
        ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", ("A",))
        malicioso = "x' OR '1'='1"
        assert consultar("SELECT id FROM especialidad WHERE nombre = %s", (malicioso,)) == []


def test_transaccion_confirma(app, bd):
    with app.app_context():
        with transaccion() as cur:
            cur.execute("INSERT INTO especialidad (nombre) VALUES (%s)", ("FG",))
            cur.execute("INSERT INTO especialidad (nombre) VALUES (%s)", ("Programación",))
        assert len(consultar("SELECT id FROM especialidad")) == 2


def test_transaccion_revierte_si_hay_error(app, bd):
    with app.app_context():
        with pytest.raises(RuntimeError):
            with transaccion() as cur:
                cur.execute("INSERT INTO especialidad (nombre) VALUES (%s)", ("FG",))
                raise RuntimeError("falla a mitad de camino")
        assert consultar("SELECT id FROM especialidad") == []


PATRONES_PROHIBIDOS = [
    re.compile(r"execute\(\s*f[\"']"),            # execute(f"...")
    re.compile(r"execute\([^)]*[\"']\s*%\s*[(\w]"),  # execute("..." % x)
    re.compile(r"execute\([^)]*\.format\("),       # execute("...".format(x))
    re.compile(r"(consultar|consultar_uno|ejecutar)\(\s*f[\"']"),
]


def test_no_hay_sql_armado_con_formato_en_app():
    raiz = Path(__file__).resolve().parent.parent / "app"
    hallazgos = []
    for archivo in raiz.rglob("*.py"):
        for n, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1):
            if any(p.search(linea) for p in PATRONES_PROHIBIDOS):
                hallazgos.append(f"{archivo.name}:{n}: {linea.strip()}")
    assert hallazgos == [], "SQL armado sin parámetros:\n" + "\n".join(hallazgos)
