"""Correcciones IA · T02 – Reglas de formato por tarea y JSON Schema (structured outputs) en la alineación."""
import json

import pytest
from eppa_programacion import eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401

from app.db import consultar_uno
from app.eppa import modelo as m
from app.eppa.ayuda_ia import armar_pedido as pedido_ayuda
from app.eppa import secciones as sec


def _valida(rubrica):
    return json.dumps({
        "resumen": "Bien encaminada.",
        "eslabones": [{"eslabon": "OA → meta", "estado": "ok", "comentario": "La meta apunta al OA 1.",
                       "pregunta": None}],
        "items": [{"item_id": rubrica["H"], "puntaje": 2, "comentario": "Clara."}],
    }, ensure_ascii=False)


def _prompt_ideas(app, eppa_id, usuario_id):
    with app.app_context():
        return pedido_ayuda(m.obtener(eppa_id, usuario_id), sec.POR_SLUG["h"], "ideas", usuario_id).prompt


def _revisar(profe, eppa):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/revision", data={"confirmar_privacidad": "1"})


def _revision_guardada(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT revision_en FROM eppa WHERE id = %s", (eppa,))["revision_en"]


# --- Reglas por tarea ------------------------------------------------------------------------

def test_alineacion_sin_reglas_de_texto(app, eppa_pbd, catalogo):  # noqa: F811
    texto = prompt_alineacion(app, eppa_pbd, catalogo["profe"])
    assert "texto plano" not in texto.lower() and "150 palabras" not in texto and "200 palabras" not in texto
    assert "solo JSON" in texto


def test_ideas_con_reglas_de_texto(app, eppa_pbd, catalogo):  # noqa: F811
    texto = _prompt_ideas(app, eppa_pbd, catalogo["profe"])
    assert "texto plano" in texto.lower() and "150 palabras" in texto
    assert "solo JSON" not in texto


def test_con_groq_el_esquema_va_en_la_llamada_y_no_en_el_prompt(app, profe, eppa_pbd, rubrica_pbd,  # noqa: F811
                                                                 groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.respuestas = [_valida(rubrica_pbd)]
    r = _revisar(profe, eppa_pbd)
    assert r.status_code == 302 and _revision_guardada(app, eppa_pbd) is not None
    cuerpo = groq_guion.peticiones[0]
    formato = cuerpo["response_format"]
    assert formato["type"] == "json_schema" and formato["json_schema"]["strict"] is True
    esquema = formato["json_schema"]["schema"]
    assert esquema["additionalProperties"] is False and set(esquema["required"]) == {"resumen", "eslabones", "items"}
    assert '"required"' not in cuerpo["messages"][0]["content"]  # el esquema ya no se pega en el prompt


def test_en_modo_manual_el_esquema_sigue_en_el_prompt(app, eppa_pbd, catalogo):  # noqa: F811
    assert '"eslabones"' in prompt_alineacion(app, eppa_pbd, catalogo["profe"])


def test_si_groq_falla_el_prompt_para_copiar_trae_el_esquema(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.codigo = 429
    html = _revisar(profe, eppa_pbd).get_data(as_text=True)
    assert "Copiar prompt" in html and "&#34;eslabones&#34;" in html


# --- JSON inválido: un reintento y luego un error amable ---------------------------------------

def test_json_invalido_reintenta_una_vez_y_muestra_error_amable(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.respuestas = ['{"eslabones": "no es una lista"}']
    r = _revisar(profe, eppa_pbd)
    assert r.status_code == 200
    assert len(groq_guion.peticiones) == 2
    reintento = groq_guion.peticiones[1]["messages"]
    assert [x["role"] for x in reintento] == ["user", "assistant", "user"]
    assert "formato" in reintento[2]["content"]
    html = r.get_data(as_text=True)
    assert "no logró armar la revisión" in html
    assert _revision_guardada(app, eppa_pbd) is None


def test_json_invalido_y_luego_valido_se_guarda(app, profe, eppa_pbd, rubrica_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.respuestas = ["no es json", _valida(rubrica_pbd)]
    assert _revisar(profe, eppa_pbd).status_code == 302
    assert len(groq_guion.peticiones) == 2 and _revision_guardada(app, eppa_pbd) is not None


@pytest.mark.parametrize("datos, error", [
    ({"eslabones": [], "items": []}, "eslabones: debe tener al menos 1 elemento"),
    ({"items": []}, "eslabones: falta este campo"),
])
def test_valida_con_jsonschema(datos, error):
    from app.eppa.revision_ia import ESQUEMA
    from app.services import ia
    assert error in ia.validar_esquema(datos, ESQUEMA)
