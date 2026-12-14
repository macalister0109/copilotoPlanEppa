"""Guarda el prompt de alineación de la EPPA de ejemplo en un archivo (no es parte de la suite).

Uso:  PROMPT_SALIDA=docs/specs/archivo.txt python -m pytest tests/capturar_prompt.py
"""
import os
from pathlib import Path

from eppa_programacion import eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401


def test_capturar(app, eppa_pbd, catalogo):  # noqa: F811
    texto = prompt_alineacion(app, eppa_pbd, catalogo["profe"])
    salida = Path(os.environ.get("PROMPT_SALIDA", "prompt_alineacion.txt"))
    salida.write_text(texto, encoding="utf-8")
    print(f"\n{salida}: {len(texto)} caracteres, ~{len(texto) // 4} tokens")
