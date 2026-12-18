"""R07 – Filtros en «Mis EPPA» por año, período, asignatura o módulo y estado, en la URL (CA 10)."""
import re

import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar


def _clonar(app, eppa_id, **cambios):  # noqa: F811
    """Otra EPPA de la misma profesora, copiada de la del fixture con algunos cambios."""
    with app.app_context():
        columnas = [c["Field"] for c in consultar("SHOW COLUMNS FROM eppa") if c["Field"] != "id"]
        nueva = ejecutar(f"INSERT INTO eppa ({', '.join(columnas)}) SELECT {', '.join(columnas)} FROM eppa "
                         "WHERE id = %s", (eppa_id,))
        for campo, valor in cambios.items():
            ejecutar(f"UPDATE eppa SET {campo} = %s WHERE id = %s", (valor, nueva))
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) SELECT %s, usuario_id, rol_eppa "
                 "FROM eppa_docente WHERE eppa_id = %s", (nueva, eppa_id))
        return nueva


@pytest.fixture
def varias(app, eppa, catalogo):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET titulo = 'Uno' WHERE id = %s", (eppa,))
    return {
        "uno": eppa,  # 2026 · período 1 · Programación y bases de datos · borrador
        "dos": _clonar(app, eppa, titulo="Dos", periodo=2, numero=4, estado="cerrada"),
        "tres": _clonar(app, eppa, titulo="Tres", anio=2025, numero=5,
                        asignatura_modulo_id=catalogo["asig"]["SO"]),
    }


def _titulos(html):
    lista = html.split('<ul class="list-unstyled d-grid gap-2 lista-eppa">')[1].split("</ul>")[0]
    return re.findall(r"<div>(Uno|Dos|Tres)</div>", lista)


@pytest.mark.parametrize("consulta,esperadas", [
    ("", ["Uno", "Dos", "Tres"]),
    ("?periodo=2", ["Dos"]),
    ("?anio=2025", ["Tres"]),
    ("?estado=cerrada", ["Dos"]),
    ("?asignatura=Sistemas+operativos", ["Tres"]),
    ("?anio=2026&estado=borrador", ["Uno"]),
    ("?periodo=9&anio=abc&estado=otro", ["Uno", "Dos", "Tres"]),  # valores que no están: se ignoran
])
def test_filtra(profe, varias, consulta, esperadas):  # noqa: F811
    html = profe.get(f"/eppa{consulta}").get_data(as_text=True)
    assert sorted(_titulos(html)) == sorted(esperadas)


def test_formulario_get_con_lo_elegido(profe, varias):  # noqa: F811
    html = profe.get("/eppa?periodo=2&estado=cerrada").get_data(as_text=True)
    assert re.search(r'<form[^>]*method="get"[^>]*class="[^"]*filtros-eppa', html)
    assert re.search(r'<option value="2" selected>', html)
    assert re.search(r'<option value="cerrada" selected>Cerrada</option>', html)
    assert '<option value="2025">2025</option>' in html and "Sistemas operativos</option>" in html
    assert "Mostrando 1 de 3 EPPA" in html and 'href="/eppa">Quitar filtros</a>' in html
    assert problemas(html) == []


def test_sin_resultados(profe, varias):  # noqa: F811
    html = profe.get("/eppa?anio=2025&estado=cerrada").get_data(as_text=True)
    assert _titulos(html) == [] and "No hay EPPA con esos filtros." in html


def test_opciones_solo_de_mis_eppa(app, profe, varias, catalogo):  # noqa: F811
    html = profe.get("/eppa").get_data(as_text=True)
    assert "Pensamiento computacional</option>" not in html  # existe, pero no tiene EPPA suyas
    assert 'value="2027"' not in html


def test_con_una_sola_eppa_no_hay_filtros(profe, eppa):  # noqa: F811
    assert "filtros-eppa" not in profe.get("/eppa").get_data(as_text=True)
