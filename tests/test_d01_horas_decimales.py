"""Horas con decimales · D01 – Migración 022 y app/horas.py (leer y mostrar horas, filtro Jinja)."""
from decimal import Decimal

import pytest
from flask import render_template_string

from app import horas
from app.db import consultar


def test_columnas_decimales(app, bd):
    with app.app_context():
        eppa = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM eppa")}
        act = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM eppa_actividad")}
    assert eppa["duracion_horas"]["Type"] == "decimal(5,2)" and eppa["duracion_horas"]["Null"] == "YES"
    assert act["horas"]["Type"] == "decimal(5,2)" and act["horas"]["Null"] == "YES"


@pytest.mark.parametrize("texto, valor", [
    ("12", Decimal("12")), ("12,5", Decimal("12.5")), ("12.5", Decimal("12.5")), (" 12,75 ", Decimal("12.75")),
    ("0,5", Decimal("0.5")), ("200", Decimal("200")),
])
def test_leer_validas(texto, valor):
    assert horas.leer(texto) == valor


@pytest.mark.parametrize("texto", ["0", "-3", "12,555", "abc", "201", "1e2", "NaN", "12,", ",5,", "Infinity"])
def test_leer_invalidas(texto):
    assert horas.leer(texto) is None


@pytest.mark.parametrize("valor, texto", [
    (Decimal("12.00"), "12"), (Decimal("12.50"), "12,5"), (Decimal("12.75"), "12,75"), (12, "12"),
    (44.57, "44,57"), (Decimal("0.50"), "0,5"), (None, ""), (Decimal("2.5700000000000003"), "2,57"),
])
def test_texto(valor, texto):
    assert horas.texto(valor) == texto


def test_filtro_jinja(app):
    with app.app_context():
        assert render_template_string("{{ x|horas }} h", x=Decimal("12.50")) == "12,5 h"
