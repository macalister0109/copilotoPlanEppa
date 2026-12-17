"""Instrumentos · J01 – El prompt para copiar exige la respuesta solo en JSON (al final, después de DATOS)."""
import pytest
from test_i03_esquemas_instrumentos import RUBRICA
from test_i04_generar_instrumento import _pegar, _url, evaluacion  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.eppa import instrumentos as ins
from app.eppa import modelo as m
from app.services import instrumentos as tipos_ins

CIERRE = "=== FORMATO DE LA RESPUESTA (obligatorio) ==="


@pytest.mark.parametrize("tipo", list(tipos_ins.TIPOS))
@pytest.mark.parametrize("proveedor", ["claude", "chatgpt", "gemini"])
def test_prompt_para_copiar_termina_exigiendo_json(app, eppa, evaluacion, catalogo, tipo, proveedor):  # noqa: F811
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        pedido = ins.armar_pedido(e, ins.evaluacion(eppa, evaluacion), tipo, catalogo["profe"], proveedor=proveedor)
    texto = pedido.para_copiar()
    assert texto.index("=== DATOS ===") < texto.index(CIERRE)
    final = texto[texto.index(CIERRE):]
    assert "Responde ÚNICAMENTE con el JSON" in final and "```json" in final
    assert "No conviertas el instrumento en tablas" in final
    assert texto.rstrip().endswith("responde de nuevo el JSON completo.")


def test_groq_no_lleva_el_cierre(app, eppa, evaluacion, catalogo):  # noqa: F811
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        pedido = ins.armar_pedido(e, ins.evaluacion(eppa, evaluacion), "rubrica", catalogo["profe"], proveedor="groq")
    assert CIERRE not in pedido.prompt          # va estructurado
    assert CIERRE in pedido.para_copiar()       # pero si cae a copiar y pegar, sí


def test_panel_ayuda_a_pedir_solo_el_json(profe, eppa, evaluacion):  # noqa: F811
    html = profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "rubrica", "ia": "chatgpt"}).data.decode()
    assert "Si la IA respondió con texto o tablas, pídele: «Responde solo con el JSON, en un bloque de código»." in html
    assert CIERRE in html
    assert 'aria-describedby="panel-ia-ayuda-pegar"' in html


def test_json_en_bloque_se_guarda(app, profe, eppa, evaluacion):  # noqa: F811
    assert _pegar(profe, eppa, evaluacion, "rubrica", RUBRICA).get_json()["ok"]
