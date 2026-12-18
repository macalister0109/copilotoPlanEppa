"""W09c: en un campo corto (el título, máximo 200), «Dame ideas» pide solo el texto del campo y, si la idea viene
como «“Título” – por qué sirve», el botón lleva solo el título (se sigue viendo la explicación)."""
import json

import pytest
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_r02_idea_al_campo import _ideas
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar_uno
from app.eppa.ayuda_ia import para_campo_corto
from app.services import prompts

LARGO = "x" * 230

RESPUESTA = (
    "Aquí tienes tres títulos:\n\n"
    "1. **“Gestión de información: tu propio sistema de datos”** – conecta con el OA 3 y la AE 1 al mostrar "
    f"cómo crear una solución funcional. {LARGO}\n"
    "2. \"Del dato a la decisión\" - resalta el ciclo de vida de la información.\n"
    "3. «Programación con propósito» — enfatiza el trabajo en equipo.\n"
    "4. La clínica del PC\n")


@pytest.mark.parametrize("idea,esperado", [
    ("“Gestión de información” – conecta con el OA 3.", "Gestión de información"),
    ('"Del dato a la decisión" - resalta el ciclo.', "Del dato a la decisión"),
    ("«Programación con propósito» — enfatiza.", "Programación con propósito"),
    ("“Solo el título”", "Solo el título"),
    ("La clínica del PC", "La clínica del PC"),
    # Sin comillas, solo se corta en un guion si lo de antes cabe y lo completo no.
    (f"La clínica del PC – {LARGO}", "La clínica del PC"),
    ("Robots – y sensores", "Robots – y sensores"),
])
def test_para_campo_corto(idea, esperado):
    assert para_campo_corto(idea, 200) == esperado


def test_titulo_lleva_solo_el_titulo(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [RESPUESTA]
    html = profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"campo": "titulo"}).get_data(as_text=True)
    llevar = [t for m, t in _ideas(html) if m == "reemplazar"]
    assert llevar == ["Gestión de información: tu propio sistema de datos", "Del dato a la decisión",
                      "Programación con propósito", "La clínica del PC"]
    assert "conecta con el OA 3" in html  # la explicación se sigue leyendo
    assert problemas(html) == []


def test_el_prompt_pide_solo_el_texto_del_campo(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["1. La clínica del PC"]
    profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"campo": "titulo"})
    prompt = groq_guion.peticiones[0]["messages"][-1]["content"]
    assert "máximo 200 caracteres" in prompt and "sin comillas ni explicación" in prompt
    with app.app_context():
        fila = consultar_uno("SELECT prompt_versiones FROM sugerencia_ia ORDER BY id DESC LIMIT 1")
    assert json.loads(fila["prompt_versiones"])["armado"] == prompts.VERSION_ARMADO >= 8


def test_campo_largo_sin_cambios(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["1. “Sencillez” – se vive al servir a la comunidad."]
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"campo": "sello_marista"}).get_data(as_text=True)
    assert [t for m, t in _ideas(html) if m == "reemplazar"] == ["“Sencillez” – se vive al servir a la comunidad."]
    prompt = groq_guion.peticiones[0]["messages"][-1]["content"]
    assert "sin comillas ni explicación" not in prompt
