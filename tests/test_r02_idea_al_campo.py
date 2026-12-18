"""R02 – Llevar una idea al campo: «Reemplazar», «Agregar al final» y «Deshacer» (CA 3, 4)."""
import html as html_mod
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.eppa.ayuda_ia import separar_ideas

SCRIPT = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "insertar_idea.js"
NODE = shutil.which("node")
LISTA = ("Tres opciones:\n"
         "- **Oración inicial** con un texto de Champagnat.\n"
         "  - Se conecta con la meta parcial 1.\n"
         "- Trabajo en *equipo* con roles rotativos.\n"
         "1. Cierre con una pregunta de servicio.\n"
         "Elige la que mejor calce.")


def _ideas(html):
    """[(modo, destino, texto)] de los botones para llevar la idea al campo."""
    return [(m, html_mod.unescape(t)) for m, t in
            re.findall(r'data-ia-insertar="(\w+)"[^>]*data-ia-texto="([^"]*)"', html)]


def _bloque(html):
    m = re.search(r'<section[^>]*class="[^"]*llevar-idea[^"]*"[^>]*>', html)
    return m.group(0) if m else ""


def test_separar_ideas():
    assert separar_ideas(LISTA) == [
        "Oración inicial con un texto de Champagnat.\n- Se conecta con la meta parcial 1.",
        "Trabajo en equipo con roles rotativos.",
        "Cierre con una pregunta de servicio."]
    assert separar_ideas("Un párrafo **sin lista**.\n\nY otro.") == ["Un párrafo sin lista.\n\nY otro."]
    assert separar_ideas("  ") == []


def test_ideas_con_campo_de_texto(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"campo": "sello_marista"}).get_data(as_text=True)
    bloque = _bloque(html)
    assert 'data-ia-destino="sello_marista"' in bloque and " hidden" in bloque  # solo con JavaScript
    assert "Llevar una idea a «Cómo se viven en la unidad»" in html
    ideas = _ideas(html)
    assert [m for m, _ in ideas] == ["reemplazar", "agregar"] * 3
    assert ideas[2][1] == "Trabajo en equipo con roles rotativos."
    assert html.count("data-ia-deshacer") == 1
    assert "js/insertar_idea.js" in html
    assert problemas(html) == []


def test_sin_lista_un_solo_par(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["Que cada clase parta con una oración breve."]
    html = profe.post(f"/eppa/{eppa}/ia/h/ideas", data={"campo": "meta"}).get_data(as_text=True)
    assert _ideas(html) == [("reemplazar", "Que cada clase parta con una oración breve."),
                            ("agregar", "Que cada clase parta con una oración breve.")]


@pytest.mark.parametrize("slug,accion,datos", [
    ("g", "ideas", {"campo": "rasgos_sel"}),                       # chips
    # Las filas que ya existen en I, J y K sí tienen botones desde W09a (test_w09a_llevar_ideas.py).
    ("g", "revisar", {"campo": "sello_marista"}),                  # «Revisa» no inserta
])
def test_sin_botones(app, profe, eppa, groq_guion, slug, accion, datos):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/{slug}/{accion}", data=datos).get_data(as_text=True)
    assert "[respuesta" not in html and _ideas(html) == [] and not _bloque(html)


def test_seccion_completa_elige_el_campo(app, profe, eppa, groq_guion):  # noqa: F811
    """Desde W09e, las ideas para la sección completa se llevan al campo que se elija en «Llevar a»."""
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/h/ideas", data={"meta": "Algo", "tarea_autentica": "Kiosco"}
                      ).get_data(as_text=True)
    assert len(_ideas(html)) == 6 and "data-ia-destino-campo" in html


def test_copiar_y_pegar_sin_botones(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"ia": "claude", "campo": "sello_marista"}
                      ).get_data(as_text=True)
    assert _ideas(html) == []


def test_el_script_no_guarda_por_otro_camino():
    texto = SCRIPT.read_text(encoding="utf-8")
    assert "innerHTML" not in texto and "fetch(" not in texto  # guarda el autoguardado, con version_edicion
    assert 'new Event("input", { bubbles: true })' in texto


@pytest.mark.skipif(NODE is None, reason="sin Node.js")
def test_insertar_sin_duplicar():
    casos = [
        ["", "Idea A", "agregar", "\n\n", 0],
        ["Texto previo", "Idea A", "agregar", "\n\n", 0],
        ["Texto previo\n\nIdea A", "Idea A", "agregar", "\n\n", 0],     # segunda vez: no duplica
        ["Texto previo\n\nIdea A  \n", "Idea A", "agregar", "\n\n", 0],
        ["Texto previo", "Idea A", "reemplazar", "\n\n", 0],
        ["Idea A", "Idea A", "reemplazar", "\n\n", 0],
        ["Título", "Otra idea", "agregar", " ", 0],
        ["Corto", "Una idea muy larga", "agregar", " ", 10],               # no cabe en el máximo
    ]
    codigo = (f"const {{insertar}} = require({json.dumps(str(SCRIPT))});"
              f"const casos = {json.dumps(casos)};"
              "console.log(JSON.stringify(casos.map(c => insertar(...c))));")
    salida = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", check=True)
    r = json.loads(salida.stdout)
    assert [(x["valor"], x["cambio"]) for x in r] == [
        ("Idea A", True),
        ("Texto previo\n\nIdea A", True),
        ("Texto previo\n\nIdea A", False),
        ("Texto previo\n\nIdea A  \n", False),
        ("Idea A", True),
        ("Idea A", False),
        ("Título Otra idea", True),
        ("Corto", False),
    ]
    assert r[2]["aviso"] == "Esa idea ya está al final del campo."
    assert "máximo 10 caracteres" in r[7]["aviso"]
