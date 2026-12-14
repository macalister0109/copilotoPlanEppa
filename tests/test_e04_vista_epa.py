"""Formato EPA · E04 – Exportar muestra el bloque «Formato EPA (sistema nuevo)» con «Copiar» por bloque."""
import re

from eppa_programacion import eppa_pbd, rubrica_pbd  # noqa: F401
from test_e03_armar_epa import TITULOS, completa  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401


def _html(profe, eppa):  # noqa: F811
    r = profe.get(f"/eppa/{eppa}/exportar")
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_bloques_en_orden_con_copiar(profe, completa):  # noqa: F811
    html = _html(profe, completa)
    assert "Formato EPA (sistema nuevo)" in html and "Eventos de aprendizaje" in html
    epa = html[html.index("Formato EPA (sistema nuevo)"):]
    titulos = re.findall(r'<h3 class="h6[^"]*" id="epa-titulo-\d+">([^<]+)</h3>', epa)
    assert titulos == TITULOS
    assert '<textarea class="form-control small mb-2" id="epa-2" aria-labelledby="epa-titulo-2" rows="2" readonly>20 hrs.</textarea>' in epa
    assert 'data-ia-copiar="epa-2"' in epa


def test_bloque_vacio_sin_boton(profe, completa):  # noqa: F811
    epa = _html(profe, completa).split("Formato EPA (sistema nuevo)", 1)[1]
    i = TITULOS.index("Desarrollo")
    bloque = epa.split(f'id="epa-titulo-{i}"', 1)[1].split("<h3", 1)[0]
    assert "(sin completar)" in bloque and "data-ia-copiar" not in bloque


def test_el_a_m_sigue(profe, completa):  # noqa: F811
    html = _html(profe, completa)
    assert "Copiar EPPA" in html and "Vista por secciones" in html


def test_la_app_arranca_como_en_el_servidor():
    """Importar wsgi en un proceso limpio (los tests cargan los módulos en otro orden y ocultan los ciclos)."""
    import subprocess
    import sys
    from pathlib import Path
    r = subprocess.run([sys.executable, "-c", "import wsgi"], cwd=Path(__file__).parent.parent,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
