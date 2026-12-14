"""C15 – Fórmula de la meta de aprendizaje y grados de la tarea auténtica (jornada del colegio, 2026-12).

La sección H (prompt y pantalla) explica la fórmula: verbo en infinitivo (habilidad superior) + tarea
auténtica + verbo en gerundio (habilidad) + contenido específico (eje temático) + contenido actitudinal,
y los grados de autenticidad de la tarea (no auténtica, medianamente auténtica, auténtica).
"""
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno
from app.services import prompts

FORMULA = ("verbo en infinitivo (habilidad superior) + tarea auténtica + verbo en gerundio (habilidad) + "
           "contenido específico de la asignatura (eje temático) + contenido actitudinal")


def test_prompt_de_h_trae_la_formula_y_los_grados(app, semillas):  # noqa: F811
    with app.app_context():
        texto, versiones = prompts.armar("ideas", seccion="H", tipo="EMTP", datos="x")
        activa = consultar_uno("SELECT MAX(version) AS v FROM prompt_plantilla WHERE clave = 'seccion_H'")["v"]
    assert FORMULA in texto
    assert "medianamente auténtica" in texto and "no auténtica" in texto
    assert "cuál de las cinco partes" in texto
    assert versiones["seccion_H"] == activa > 1


def test_pantalla_de_h_muestra_la_formula_y_los_grados(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/h").get_data(as_text=True)
    assert "Verbo en infinitivo (habilidad superior)" in html and "Contenido actitudinal" in html
    assert "Medianamente auténtica" in html and "No auténtica" in html


def test_otras_secciones_no_muestran_la_formula(profe, eppa):  # noqa: F811
    assert "Verbo en infinitivo (habilidad superior)" not in profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)
