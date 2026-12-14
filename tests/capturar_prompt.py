"""Guarda el prompt de alineación de la EPPA de ejemplo en archivos (no es parte de la suite).

Uso:  PROMPT_SALIDA=docs/specs/archivo.txt python -m pytest tests/capturar_prompt.py
Escribe <archivo>.txt (modo manual, copiar a Claude) y <archivo>-groq.txt (Groq: el esquema va en la llamada).
La EPPA lleva el acuerdo "Esta unidad no incluye bases de datos".
"""
import os
from pathlib import Path

from eppa_programacion import ACUERDO, eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401

from app.db import ejecutar


def test_capturar(app, profe, eppa_pbd, catalogo):  # noqa: F811
    profe.post(f"/eppa/{eppa_pbd}/acuerdo", data={"acuerdo_alcance": ACUERDO, "volver": "revision"})
    salida = Path(os.environ.get("PROMPT_SALIDA", "prompt_alineacion.txt"))
    for sufijo, proveedor in (("", "manual"), ("-groq", "groq")):
        with app.app_context():
            ejecutar("INSERT INTO config (clave, valor) VALUES ('ia_proveedor_revision', %s) "
                     "ON DUPLICATE KEY UPDATE valor = %s", (proveedor, proveedor))
        texto = prompt_alineacion(app, eppa_pbd, catalogo["profe"])
        archivo = salida.with_name(salida.stem + sufijo + salida.suffix)
        archivo.write_text(texto, encoding="utf-8")
        print(f"\n{archivo}: {len(texto)} caracteres, ~{len(texto) // 4} tokens")
