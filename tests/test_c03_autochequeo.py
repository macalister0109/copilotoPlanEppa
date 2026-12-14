"""Correcciones IA · T03 – El autochequeo va una sola vez en el prompt y el log registra su tamaño."""
import logging

from eppa_programacion import AUTOCHEQUEO, VACIAS, eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from test_t09_ia import _config
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401

from app.services import ia


def test_cada_item_una_sola_vez(app, eppa_pbd, catalogo):  # noqa: F811
    texto = prompt_alineacion(app, eppa_pbd, catalogo["profe"])
    for seccion, descripcion, _ in AUTOCHEQUEO:
        veces = texto.count(descripcion)
        assert veces <= 1, (descripcion, veces)
        if seccion not in VACIAS:
            assert veces == 1, descripcion
    assert "Autochequeo del colegio:" not in texto  # la lista simple sin item_id ya no va


def test_log_con_el_tamano_del_prompt(app, bd, caplog):
    _config(app, "ia_proveedor_ayuda", "falso")
    with app.app_context(), caplog.at_level(logging.INFO):
        ia.pedir(ia.armar_pedido("ideas", "x" * 400))
    assert "prompt ideas: 400 caracteres, ~100 tokens" in caplog.text
