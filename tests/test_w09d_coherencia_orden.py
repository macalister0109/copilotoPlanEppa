"""W09d: «Dame ideas» solo pide completar lo que va ANTES en el orden de la EPPA. En el título (BC) la meta
todavía no existe: la IA no debe exigirla."""
import json
import re

import pytest
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.eppa.ayuda_ia import coherencia


def _prompt(app, profe, eppa, groq_guion, slug, **datos):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["1. Una idea."]
    profe.post(f"/eppa/{eppa}/ia/{slug}/ideas", data=datos)
    return groq_guion.peticiones[-1]["messages"][0]["content"]


def _listas(texto):
    """(secciones anteriores, secciones posteriores) que nombra el texto."""
    antes = re.search(r"secciones anteriores \(([^)]*)\)", texto)
    despues = re.search(r"vienen después \(([^)]*)\)", texto)
    return (antes.group(1).split(", ") if antes else []), (despues.group(1).split(", ") if despues else [])


def test_coherencia_segun_la_seccion():
    bc = coherencia("bc")
    assert "por ejemplo, la meta" not in bc
    antes, despues = _listas(bc)
    assert antes == ["Objetivos de aprendizaje"]
    assert despues[0] == "Meta de aprendizaje" and "Actividades del estudiante" in despues
    antes, _ = _listas(coherencia("j"))
    assert "Meta de aprendizaje" in antes and "Datos de la EPPA" not in antes  # en J la meta sí va antes
    assert _listas(coherencia("elm"))[1] == []  # la última: nada viene después
    assert "Revisión" not in coherencia("g")


def test_titulo_no_exige_la_meta(app, profe, eppa, groq_guion):  # noqa: F811
    prompt = _prompt(app, profe, eppa, groq_guion, "bc", campo="titulo")
    antes, despues = _listas(prompt)
    assert antes == ["Objetivos de aprendizaje"] and "Meta de aprendizaje" in despues
    assert "no pidas completarlas" in prompt
    assert "(por ejemplo, la meta)" not in prompt


def test_propuesta_completa_tambien(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"titulo": "La clínica del PC"})]
    profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"repartir": "1"})
    prompt = groq_guion.peticiones[-1]["messages"][0]["content"]
    assert "no pidas completarlas" in prompt and "(por ejemplo, la meta)" not in prompt


@pytest.mark.parametrize("slug", ["h", "k"])
def test_secciones_posteriores_si_piden_lo_previo(app, profe, eppa, groq_guion, slug):  # noqa: F811
    prompt = _prompt(app, profe, eppa, groq_guion, slug)
    assert "sugiere completarlo primero" in prompt
