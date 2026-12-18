"""R01 – Transparencia: «Lo que recibió la IA» y «Prompt enviado» bajo cada respuesta automática (CA 1, 2)."""
import html as html_mod
import json
import re

import pytest
from conftest import login
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_i03_esquemas_instrumentos import RUBRICA
from test_i04_generar_instrumento import _url, evaluacion  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config
from test_t30_revision_ia import _respuesta, rubrica  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar

RECIBIO, ENVIADO = "Lo que recibió la IA", "Prompt enviado"


def _bloque(html, titulo):
    """Contenido (sin etiquetas, con entidades resueltas) del <details> cuyo <summary> es `titulo`."""
    m = re.search(r"<details([^>]*)>\s*<summary[^>]*>\s*" + re.escape(titulo) + r"\s*</summary>(.*?)</details>",
                  html, re.S)
    assert m, f"falta el bloque «{titulo}»"
    assert "open" not in m.group(1), "debe partir cerrado"
    return html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(2)))


def _ultima(app, accion):
    with app.app_context():
        return consultar_uno("SELECT id, prompt FROM sugerencia_ia WHERE accion = %s ORDER BY id DESC LIMIT 1",
                             (accion,))


def test_migracion_agrega_la_columna(app):
    with app.app_context():
        cols = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM sugerencia_ia")}
    assert "prompt" in cols and cols["prompt"]["Null"] == "YES"


def test_ideas_con_groq_muestra_lo_enviado(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    html = profe.post(f"/eppa/{eppa}/ia/h/ideas", data={"meta": "Programar un juego"}).get_data(as_text=True)
    enviado = groq_guion.peticiones[0]["messages"][0]["content"]
    recibio = _bloque(html, RECIBIO)
    assert "Meta de aprendizaje (H): Programar un juego" in recibio and "Período: 1" in recibio
    assert "=== INSTRUCCIONES ===" not in recibio  # solo los insumos
    assert _bloque(html, ENVIADO).strip() == enviado.strip()
    assert "openai/gpt-oss-120b" not in html  # ni el modelo ni la clave
    assert _ultima(app, "ideas")["prompt"] == enviado  # queda en el registro
    assert problemas(html) == []


def test_copiar_y_pegar_no_agrega_los_bloques(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/h/ideas", data={"ia": "claude"}).get_data(as_text=True)
    assert RECIBIO not in html and ENVIADO not in html
    assert "=== INSTRUCCIONES ===" in html  # el prompt ya está a la vista para copiar


def test_lo_pegado_registra_el_prompt_copiado(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    profe.post(f"/eppa/{eppa}/ia/h/ideas", data={"ia": "claude", "respuesta": "Una idea pegada"})
    assert "=== INSTRUCCIONES ===" in _ultima(app, "ideas")["prompt"]


def test_alineacion_con_groq_muestra_lo_enviado(app, profe, eppa, rubrica, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.respuestas = [_respuesta(rubrica)]
    r = profe.post(f"/eppa/{eppa}/revision")
    assert r.status_code == 302
    sug = _ultima(app, "alineacion")
    assert f"sugerencia={sug['id']}" in r.headers["Location"]
    html = profe.get(r.headers["Location"]).get_data(as_text=True)
    assert groq_guion.peticiones[0]["messages"][0]["content"].strip() in _bloque(html, ENVIADO)
    assert "Programar un juego" in _bloque(html, RECIBIO)
    assert problemas(html) == []


def test_instrumento_con_groq_muestra_lo_enviado(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    groq_guion.respuestas = [json.dumps(RUBRICA)]
    r = profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "rubrica"})
    assert r.status_code == 302
    sug = _ultima(app, "instrumento")
    assert f"sugerencia={sug['id']}" in r.headers["Location"]
    html = profe.get(r.headers["Location"]).get_data(as_text=True)
    assert groq_guion.peticiones[0]["messages"][0]["content"].strip() in _bloque(html, ENVIADO)
    assert "Diseñar un algoritmo de turnos para Gesta" in _bloque(html, RECIBIO)
    assert "esquema" in html  # aviso: el formato JSON viajó aparte
    assert problemas(html) == []


def test_sugerencia_ajena_o_invalida_no_se_muestra(app, profe, eppa, rubrica, groq_guion,  # noqa: F811
                                                    crear_usuario):
    usar_groq(app, "revision")
    groq_guion.respuestas = [_respuesta(rubrica)]
    profe.post(f"/eppa/{eppa}/revision")
    sug = _ultima(app, "alineacion")
    for valor in ("abc", "999999", str(sug["id"] + 1)):
        assert ENVIADO not in profe.get(f"/eppa/{eppa}/revision?sugerencia={valor}").get_data(as_text=True)
    # Un codocente que abre el enlace no ve el prompt de otro docente.
    profe.post("/auth/logout")
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, otra))
    login(profe, email="otra@colegio.cl")
    r = profe.get(f"/eppa/{eppa}/revision?sugerencia={sug['id']}")
    assert r.status_code == 200 and ENVIADO not in r.get_data(as_text=True)
