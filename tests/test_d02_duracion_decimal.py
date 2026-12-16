"""Horas con decimales · D02 – Duración (B/C) con hasta 2 decimales, aviso de la fase y su script."""
import json
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest
from test_h02_avance_fases import _eppa, con_hf  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar_uno
from app.eppa import fases

SCRIPT = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "eppa_fase.js"
NODE = shutil.which("node")
MENSAJE = "Revisa la duración: un número mayor que 0 y hasta 200, con hasta 2 decimales (ej.: 12 o 12,5)."


def _duracion(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT duracion_horas FROM eppa WHERE id = %s", (eppa,))["duracion_horas"]


@pytest.mark.parametrize("texto, valor", [("12,5", Decimal("12.5")), ("12.75", Decimal("12.75")), ("12", 12)])
def test_guarda_decimales(app, profe, eppa, texto, valor):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": texto})
    assert r.status_code == 302 and _duracion(app, eppa) == valor


@pytest.mark.parametrize("texto", ["0", "-3", "12,555", "abc", "201"])
def test_rechaza_invalidas(app, profe, eppa, texto):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": texto})
    html = r.data.decode()
    assert r.status_code == 200 and MENSAJE in html  # las secciones responden 200 con el error and f'value="{texto}"' in html
    assert _duracion(app, eppa) is None


def test_formulario_muestra_con_coma(app, profe, eppa):  # noqa: F811
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": "12.50"})
    html = profe.get(f"/eppa/{eppa}/bc").data.decode()
    assert 'value="12,5"' in html and "12.50" not in html
    assert 'inputmode="decimal"' in html and "Ej.: 12 o 12,5" in html
    assert problemas(html) == []


def test_aviso_de_la_fase_con_decimales(app, profe, plan, catalogo, con_hf, semillas):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 20.5)
    _eppa(app, profe, plan, catalogo, 1, 2, 10.25)
    with app.app_context():
        e = consultar_uno("SELECT * FROM eppa ORDER BY id DESC LIMIT 1")
        a = fases.para_eppa(e)
    assert a["texto"] == "Fase 1: 44,57 h. Tus otras EPPA de esta fase suman 20,5 h: a esta le quedan hasta 24,07 h."
    assert a["linea"] == "Con 10,25 h, quedarían 13,82 h por planificar en la fase."
    html = profe.get(f"/eppa/{e['id']}/bc").data.decode()
    assert 'data-otras="20.5"' in html


@pytest.mark.skipif(NODE is None, reason="sin Node.js")
def test_script_acepta_decimales():
    casos = [(d, 44.57, otras) for otras in (0, 20.5, 46) for d in ("12,5", "12.5", "0,5", "12,555", "0", "22,07", "200")]
    codigo = (f"const {{linea}} = require({json.dumps(str(SCRIPT))});"
              f"console.log(JSON.stringify({json.dumps(casos)}.map(([d, hf, o]) => linea(d, hf, o, {fases.MARGEN}))));")
    salida = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", check=True)
    from app import horas
    esperadas = [fases.linea(horas.leer(d), hf, otras) for d, hf, otras in casos]
    assert json.loads(salida.stdout) == esperadas
    assert esperadas[0] == "Con 12,5 h, quedarían 32,07 h por planificar en la fase."
