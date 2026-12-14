"""Correcciones IA · T05 – Citas de OA, AE o competencias: si no son el texto exacto de DATOS, se
muestran sin comillas y con «(paráfrasis)»."""
import json

import pytest
from eppa_programacion import AE1, OA1, eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401

from app.db import consultar_uno
from app.services.citas import corregir_citas

FALSA = "Diseñar y programar soluciones informáticas para la comunidad"
OFICIALES = [f"OA 1: {OA1}\n  - 1.1: {AE1}"]


@pytest.mark.parametrize("texto, esperado", [
    (f'Trabaja el OA 1 "{FALSA}".', f"Trabaja el OA 1 {FALSA} (paráfrasis)."),
    (f"La competencia «{FALSA}» se ve en la meta.", f"La competencia {FALSA} (paráfrasis) se ve en la meta."),
    (f"El AE 1.1: “{FALSA}”", f"El AE 1.1: {FALSA} (paráfrasis)"),
    # Citas reales (también recortadas con «…» o con otras mayúsculas): quedan igual.
    ('El OA 1 "Desarrollar programas y rutinas de baja y mediana complejidad…" se cumple.', None),
    ('El AE 1.1 "construye algoritmos y diagramas de flujo, en forma estructurada" está bien.', None),
    # Comillas que no siguen a OA, AE ni competencia: no se tocan.
    ('El título "tu Primer Sistema" engancha.', None),
])
def test_corregir_citas(texto, esperado):
    assert corregir_citas(texto, OFICIALES) == (texto if esperado is None else esperado)


def test_regla_en_las_instrucciones(app, eppa_pbd, catalogo):  # noqa: F811
    texto = prompt_alineacion(app, eppa_pbd, catalogo["profe"])
    assert ("Si citas un OA, AE o competencia entre comillas, copia el texto exacto de DATOS. "
            "Si no, menciona solo su código, sin comillas.") in texto


def test_ideas_con_cita_falsa_se_muestra_como_parafrasis(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [f'- Opción 1: apunta al OA 1 "{FALSA}".']
    html = profe.post(f"/eppa/{eppa_pbd}/ia/h/ideas", data={
        "meta": "Diseñar un sistema.", "tarea_autentica": "Turnos.", "confirmar_privacidad": "1"}).get_data(as_text=True)
    assert f"OA 1 {FALSA} (paráfrasis)" in html
    assert f"&#34;{FALSA}" not in html


def test_alineacion_corrige_citas_en_los_comentarios(app, profe, eppa_pbd, rubrica_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.respuestas = [json.dumps({
        "resumen": None,
        "eslabones": [{"eslabon": "OA → meta", "estado": "ajustar",
                       "comentario": f'La meta no refleja la competencia "{FALSA}".', "pregunta": None}],
        "items": [{"item_id": rubrica_pbd["H"], "puntaje": 2, "comentario": None}]}, ensure_ascii=False)]
    profe.post(f"/eppa/{eppa_pbd}/revision", data={"confirmar_privacidad": "1"})
    with app.app_context():
        revision = json.loads(consultar_uno("SELECT revision_json FROM eppa WHERE id = %s",
                                            (eppa_pbd,))["revision_json"])
    assert revision["eslabones"][0]["comentario"] == f"La meta no refleja la competencia {FALSA} (paráfrasis)."
