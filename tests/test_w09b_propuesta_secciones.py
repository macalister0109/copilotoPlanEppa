"""W09b – «Propuesta para toda la sección» también en BC, H, D, G y ELM (CA 19).

Las casillas (D y G) solo se proponen del catálogo y se marcan con «Marcar estas»: nunca desmarcan.
"""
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

from app.db import consultar_uno, ejecutar
from app.eppa import repartir
from app.services import prompts


def _chips(app, tipo, textos):
    with app.app_context():
        for n, t in enumerate(textos):
            ejecutar("INSERT IGNORE INTO catalogo_opcion (tipo, texto, orden, activo) VALUES (%s, %s, %s, 1)",
                     (tipo, t, n))


def _pedir(profe, eppa, slug, **extra):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/ia/{slug}/ideas", data={"repartir": "1", **extra}).get_data(as_text=True)


def _partes(html):
    return [(c, html_mod.unescape(t)) for c, t in
            re.findall(r'data-ia-insertar="agregar"[^>]*data-ia-campo="([^"]*)"[^>]*data-ia-texto="([^"]*)"', html)]


def _marcar(html):
    return {c: json.loads(html_mod.unescape(v)) for c, v in
            re.findall(r'data-ia-insertar="marcar"[^>]*data-ia-campo="([^"]*)"[^>]*data-ia-opciones="([^"]*)"', html)}


# --- Esquema y validación ----------------------------------------------------------------------------

def test_secciones_con_propuesta():
    assert set(repartir.SECCIONES) == {"bc", "h", "d", "g", "elm", "v", "i", "j", "k"}


@pytest.mark.parametrize("slug,claves", [
    ("bc", ["titulo"]),
    ("h", ["meta", "tarea_autentica"]),
    ("elm", ["descripcion", "materiales", "anexos"]),
])
def test_esquema_de_campos_de_texto(slug, claves):
    e = repartir.esquema(slug, {})
    assert list(e["properties"]) == claves
    assert set(e["required"]) == set(claves) and e["additionalProperties"] is False


def test_esquema_de_casillas_con_enum_del_catalogo():
    e = repartir.esquema("g", {"enfasis_sel": ["Pensamiento crítico", "Colaboración"],
                               "rasgos_sel": ["Sencillez", "Amor al trabajo"]})
    assert list(e["properties"]) == ["enfasis_sel", "enfasis_detalle", "rasgos_sel", "sello_marista",
                                     "aprendizaje_de_todos"]
    enfasis = e["properties"]["enfasis_sel"]
    assert enfasis["type"] == "array" and enfasis["items"]["enum"] == ["Pensamiento crítico", "Colaboración"]


def test_casillas_sin_catalogo_no_van_en_el_esquema():
    """Un enum vacío sería un esquema inválido: sin catálogo, la IA no propone casillas."""
    e = repartir.esquema("d", {"estrategias_sel": []})
    assert list(e["properties"]) == ["estrategia"]
    assert "estrategias_sel" not in repartir.formato_para_prompt("d", {"estrategias_sel": []})


def test_validar_titulo_largo_y_anexos_opcionales():
    assert repartir.validar("bc", {"titulo": "x" * 201}) == ["titulo: es muy largo"]
    assert repartir.validar("bc", {"titulo": "Título: "}) == ["titulo: queda vacío sin el título"]
    assert repartir.validar("elm", {"descripcion": "La unidad…", "materiales": "Proyector", "anexos": ""}) == []


def test_validar_casilla_que_no_esta_en_el_catalogo():
    """Lo pegado no pasa por el esquema de Groq: lo que no está en el catálogo se informa."""
    errores = repartir.validar("d", {"estrategias_sel": ["ABP", "Inventada"], "estrategia": "Por proyectos."},
                               {"estrategias_sel": ["ABP", "Gamificación"]})
    assert errores == ["estrategias_sel: «Inventada» no está entre las opciones"]


# --- Con Groq ------------------------------------------------------------------------------------------

def test_h_con_groq_reparte_en_meta_y_tarea(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"meta": "Meta de aprendizaje: Diagnosticar fallas de un PC.",
                                         "tarea_autentica": "**Tarea auténtica**\nAtender la clínica del PC."})]
    html = _pedir(profe, eppa, "h")
    assert groq_guion.peticiones[0]["response_format"]["json_schema"]["strict"] is True
    assert _partes(html) == [("meta", "Diagnosticar fallas de un PC."),
                             ("tarea_autentica", "Atender la clínica del PC.")]
    assert "data-ia-llevar-todo" in html
    assert problemas(html) == []
    with app.app_context():
        fila = consultar_uno("SELECT prompt_versiones FROM sugerencia_ia ORDER BY id DESC LIMIT 1")
    versiones = json.loads(fila["prompt_versiones"])
    assert versiones["repartir"] == repartir.VERSION >= 2
    assert versiones["armado"] == prompts.VERSION_ARMADO >= 7


def test_g_con_groq_propone_casillas_y_textos(app, profe, eppa, groq_guion):  # noqa: F811
    _chips(app, "enfasis", ["Pensamiento crítico", "Colaboración"])
    _chips(app, "rasgo_marista", ["Sencillez", "Amor al trabajo"])
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({
        "enfasis_sel": ["Colaboración"], "enfasis_detalle": "Trabajo en equipos con roles.",
        "rasgos_sel": ["Sencillez", "Amor al trabajo"], "sello_marista": "Se viven al servir a la comunidad.",
        "aprendizaje_de_todos": "Apoyos visuales y tutoría entre pares."}, ensure_ascii=False)]
    html = _pedir(profe, eppa, "g")
    esquema = groq_guion.peticiones[0]["response_format"]["json_schema"]["schema"]
    rasgos = esquema["properties"]["rasgos_sel"]["items"]["enum"]  # la migración ya trae rasgos: van todos
    assert {"Sencillez", "Amor al trabajo"} <= set(rasgos)
    assert _marcar(html) == {"enfasis_sel": ["Colaboración"], "rasgos_sel": ["Sencillez", "Amor al trabajo"]}
    assert [c for c, _ in _partes(html)] == ["enfasis_detalle", "sello_marista", "aprendizaje_de_todos"]
    assert "Marcar estas" in html
    assert problemas(html) == []


def test_bc_no_propone_la_duracion(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"titulo": "Título: La clínica del PC"})]
    html = _pedir(profe, eppa, "bc")
    assert _partes(html) == [("titulo", "La clínica del PC")]
    assert "duracion_horas" not in groq_guion.peticiones[0]["response_format"]["json_schema"]["schema"]["properties"]


# --- Copiar y pegar ----------------------------------------------------------------------------------

def test_d_copiar_y_pegar(app, profe, eppa):  # noqa: F811
    _chips(app, "estrategia", ["ABP", "Gamificación"])
    _config(app, "ia_proveedor_ayuda", "claude")
    html = _pedir(profe, eppa, "d")
    prompt = html_mod.unescape(re.search(r'class="form-control panel-ia-prompt[^>]*>(.*?)</textarea>',
                                         html, re.S).group(1))
    assert '"estrategias_sel"' in prompt and "«ABP»" in prompt
    pegado = "```json\n" + json.dumps({"estrategias_sel": ["ABP"], "estrategia": "Cómo la aplicarás: El kiosco."},
                                      ensure_ascii=False) + "\n```"
    html = _pedir(profe, eppa, "d", ia="claude", respuesta=pegado)
    assert _marcar(html) == {"estrategias_sel": ["ABP"]}
    assert _partes(html) == [("estrategia", "El kiosco.")]


def test_d_pegado_con_casilla_inventada_muestra_el_error(app, profe, eppa):  # noqa: F811
    _chips(app, "estrategia", ["ABP"])
    _config(app, "ia_proveedor_ayuda", "claude")
    pegado = json.dumps({"estrategias_sel": ["Clase invertida"], "estrategia": "Texto."})
    html = _pedir(profe, eppa, "d", ia="claude", respuesta=pegado)
    assert "estrategias_sel[0]: debe ser uno de ABP" in html  # el enum del esquema se valida también al pegar
    assert "data-ia-insertar" not in html


def test_elm_pegado(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    pegado = json.dumps({"descripcion": "Descripción: La unidad aborda…", "materiales": "Proyector y PC.",
                         "anexos": ""})
    html = _pedir(profe, eppa, "elm", ia="claude", respuesta=pegado)
    assert _partes(html) == [("descripcion", "La unidad aborda…"), ("materiales", "Proyector y PC.")]


# --- El botón -----------------------------------------------------------------------------------------

def test_boton_en_todas_las_secciones_con_ia(profe, eppa):  # noqa: F811
    for slug in ("bc", "h", "d", "g", "elm"):
        html = profe.get(f"/eppa/{eppa}/{slug}").get_data(as_text=True)
        assert 'name="repartir" value="1"' in html, slug


# --- El script ------------------------------------------------------------------------------------------

SCRIPT = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "repartir_ia.js"
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="sin Node.js")
def test_por_marcar_no_desmarca():
    codigo = (f"const r = require({json.dumps(str(SCRIPT))});"
              "console.log(JSON.stringify(["
              "r.porMarcar([{value: 'ABP', checked: true}, {value: 'Gamificación', checked: false},"
              "             {value: 'Clase invertida', checked: false}], ['ABP', 'Gamificación', 'Otra'])]));")
    salida = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(salida.stdout) == [["Gamificación"]]


# --- «Marcar estas» en un navegador real (como W01) -------------------------------------------------------

from test_w01_repartir import CHROME, STATIC  # noqa: E402

CLICS_G = """<script>
window.addEventListener('load', () => setTimeout(() => {
  const marcadas = (n) => Array.from(document.querySelectorAll(`input[name="${n}"]:checked`)).map(c => c.value);
  const clic = (sel) => document.querySelector(sel).click();
  const estado = () => document.querySelector('[data-ia-estado]').textContent;
  const r = {antes: marcadas('enfasis_sel')};
  clic('[data-ia-insertar="marcar"][data-ia-campo="enfasis_sel"]');
  r.tras_marcar = marcadas('enfasis_sel'); r.aviso = estado();
  clic('[data-ia-insertar="marcar"][data-ia-campo="enfasis_sel"]');
  r.otra_vez = estado();
  clic('[data-ia-deshacer]');
  r.tras_deshacer = marcadas('enfasis_sel');
  clic('[data-ia-llevar-todo]');
  r.todo = [marcadas('enfasis_sel'), marcadas('rasgos_sel'), document.getElementById('sello_marista').value];
  const pre = document.createElement('pre'); pre.id = 'resultado'; pre.textContent = JSON.stringify(r);
  document.body.appendChild(pre);
}, 300));
</script>"""


@pytest.mark.skipif(CHROME is None, reason="sin Chrome")
def test_marcar_casillas_en_el_navegador(app, profe, eppa, groq_guion, tmp_path):  # noqa: F811
    _chips(app, "enfasis", ["Pensamiento crítico", "Colaboración"])
    _chips(app, "rasgo_marista", ["Sencillez"])
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({
        "enfasis_sel": ["Colaboración", "Pensamiento crítico"], "enfasis_detalle": "Equipos con roles.",
        "rasgos_sel": ["Sencillez"], "sello_marista": "Sirven a la comunidad.",
        "aprendizaje_de_todos": "Tutoría entre pares."}, ensure_ascii=False)]
    html = _pedir(profe, eppa, "g", enfasis_sel="Pensamiento crítico")  # ya marcada antes de pedir
    html = html.replace('"/static/', f'"{STATIC}/').replace("</body>", CLICS_G + "</body>")
    archivo = tmp_path / "g.html"
    archivo.write_text(html, encoding="utf-8")
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
                          "--virtual-time-budget=4000", "--dump-dom", archivo.as_uri()],
                         capture_output=True, text=True, encoding="utf-8", timeout=60).stdout
    r = json.loads(html_mod.unescape(re.search(r'<pre id="resultado">(.*?)</pre>', dom, re.S).group(1)))
    assert r["antes"] == ["Pensamiento crítico"]
    assert sorted(r["tras_marcar"]) == ["Colaboración", "Pensamiento crítico"] and "marcaste 1" in r["aviso"]
    assert "ya estaban marcadas" in r["otra_vez"]
    assert r["tras_deshacer"] == ["Pensamiento crítico"]  # deshacer no quita la que ya tenías
    assert sorted(r["todo"][0]) == ["Colaboración", "Pensamiento crítico"]
    assert r["todo"][1] == ["Sencillez"] and r["todo"][2] == "Sirven a la comunidad."
