"""Aviso de horas · A03 – eppa_fase.js recalcula la línea mientras se escribe, con las mismas frases que fases.linea."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.eppa import fases

SCRIPT = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "eppa_fase.js"
NODE = shutil.which("node")


def test_el_script_existe_y_no_es_inline():
    texto = SCRIPT.read_text(encoding="utf-8")
    assert "duracion_horas-fase" in texto and "duracion_horas-linea" in texto
    assert "innerHTML" not in texto  # el texto va con textContent


@pytest.mark.skipif(NODE is None, reason="sin Node.js")
def test_mismas_frases_que_el_servidor():
    casos = [(d, hf, otras) for hf in (44.57, 43.71, 10.0, 57.43) for otras in (0, 8, 20, 46)
             for d in ("", "abc", "0", "1", "5", "12", "22", "23", "24", "30", "200")]
    codigo = (f"const {{linea}} = require({json.dumps(str(SCRIPT))});"
              f"const casos = {json.dumps(casos)};"
              f"console.log(JSON.stringify(casos.map(([d, hf, o]) => linea(d, hf, o, {fases.MARGEN}))));")
    salida = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", check=True)
    obtenidas = json.loads(salida.stdout)
    esperadas = [fases.linea(int(d) if d.isdigit() and int(d) >= 1 else None, hf, otras) for d, hf, otras in casos]
    assert obtenidas == esperadas
