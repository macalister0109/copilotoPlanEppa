"""N02 – La página recuerda el campo con el cursor, muestra «Ideas para: …» y envía `campo` (CA 6, 7)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _filas
from test_t27_botones_ia import _config, _pedir
from test_t35_accesibilidad import problemas

SCRIPT = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "ideas_campo.js"
NODE = shutil.which("node")


def _ideas_para(html):
    m = re.search(r'id="ideas-para"[^>]*>(.*?)</p>', html, re.S)
    assert m, "falta «Ideas para»"
    return re.sub(r"<[^>]+>", "", m.group(1)).strip()


def test_sin_cursor_muestra_el_primer_campo_vacio(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/g").get_data(as_text=True)
    assert _ideas_para(html) == "Ideas para: Competencia para el aprendizaje (énfasis colegial)"
    assert re.search(r'<p[^>]*id="ideas-para"[^>]*aria-live="polite"', html)
    assert re.search(r'<input type="hidden" name="campo" id="campo-ia" value="">', html)
    # El script recibe las etiquetas de los campos de la sección.
    m = re.search(r"data-campos='([^']*)'", html)
    assert json.loads(m.group(1).replace("&#34;", '"'))["sello_marista"] == "Cómo se viven en la unidad"
    assert "js/ideas_campo.js" in html
    assert problemas(html) == []


def test_lista_sin_filas(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)
    assert _ideas_para(html) == "Ideas para: Actividad 1 (nueva)"
    assert problemas(html) == []


def test_despues_de_pedir_recuerda_el_campo(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "falso")
    html = _pedir(profe, eppa, "g", "ideas", campo="sello_marista").get_data(as_text=True)
    assert _ideas_para(html) == "Ideas para: Cómo se viven en la unidad"
    assert 'name="campo" id="campo-ia" value="sello_marista"' in html
    html = _pedir(profe, eppa, "i", "ideas", campo="texto-0",
                  **_filas([{"id": "", "texto": "Comprende algoritmos"}])).get_data(as_text=True)
    assert _ideas_para(html) == "Ideas para: Meta parcial 1"


def test_todo_lleno_dice_la_seccion(app, profe, eppa):  # noqa: F811
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Programar un juego", "tarea_autentica": "Kiosco"})
    assert _ideas_para(profe.get(f"/eppa/{eppa}/h").get_data(as_text=True)) == "Ideas para: la sección completa"


def test_el_script_es_estatico_y_sin_innerhtml():
    texto = SCRIPT.read_text(encoding="utf-8")
    assert "campo-ia" in texto and "ideas-para" in texto and "focusin" in texto
    assert "innerHTML" not in texto


@pytest.mark.skipif(NODE is None, reason="sin Node.js")
def test_etiqueta_del_campo_en_el_script():
    campos = {"sello_marista": "Cómo se viven en la unidad", "rasgos_sel": "Rasgos del estilo marista"}
    casos = [("sello_marista", None, False), ("rasgos_sel", None, False), ("ia", None, False),
             ("descripcion-2", "Actividad 3", False), ("texto-1", "Meta parcial 2", True), ("id-0", "Actividad 1", False)]
    codigo = (f"const {{etiqueta}} = require({json.dumps(str(SCRIPT))});"
              f"const c = {json.dumps(campos)}; const casos = {json.dumps(casos)};"
              "console.log(JSON.stringify(casos.map(([n, t, nueva]) => etiqueta(n, c, t, nueva))));")
    salida = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(salida.stdout) == ["Cómo se viven en la unidad", "Rasgos del estilo marista", None,
                                         "Actividad 3", "Meta parcial 2 (nueva)", None]
