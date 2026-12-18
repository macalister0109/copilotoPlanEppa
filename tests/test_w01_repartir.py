"""W01a – Repartir una respuesta de la IA en varios campos: esquema, limpieza y rutas (CA 1, 3)."""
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
from test_t25_listas import _filas
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar
from app.eppa import repartir
from app.services import prompts

V_OK = {"experiencia": "Experiencia: Los estudiantes asumen el desafío de la clínica del PC.",
        "inicio": "**Inicio**\nSe presenta el caso y se activan conocimientos previos.",
        "desarrollo": "## Desarrollo\nDesarrollo: En equipos recorren las actividades 1 a 3.",
        "cierre": "Comparten el producto final y reflexionan sobre la unidad."}


def _partes(html):
    """[(campo destino, texto)] de los botones «Agregar al final» de cada parte."""
    return [(c, html_mod.unescape(t)) for c, t in
            re.findall(r'data-ia-insertar="agregar"[^>]*data-ia-campo="([^"]*)"[^>]*data-ia-texto="([^"]*)"', html)]


def _filas_propuestas(html):
    return [json.loads(html_mod.unescape(v)) for v in re.findall(r'data-ia-fila="([^"]*)"', html)]


# --- Limpieza de encabezados (CA 3) ------------------------------------------------------------

@pytest.mark.parametrize("texto,nombres,esperado", [
    ("Inicio: Se presenta el caso.", ["Inicio"], "Se presenta el caso."),
    ("**Desarrollo**\nEn equipos trabajan.", ["Desarrollo"], "En equipos trabajan."),
    ("## Cierre\n\nComparten.", ["Cierre"], "Comparten."),
    ("DESARROLLO - En equipos.", ["Desarrollo"], "En equipos."),
    ("Desarrollo\nDesarrollo: repetido.", ["Desarrollo"], "repetido."),
    ("Meta de aprendizaje … Diseñar una red.", ["Meta de aprendizaje", "Meta parcial"], "Diseñar una red."),
    ("Meta parcial 2: Configurar el router.", ["Meta de aprendizaje", "Meta parcial"], "Configurar el router."),
    ("Que se evalua: el diagrama.", ["Qué se evalúa"], "el diagrama."),
    ("Evaluación: la pauta.", ["Evaluacion"], "la pauta."),
    # Una oración que empieza con la misma palabra no es un encabezado: queda igual.
    ("Desarrollo de un prototipo en equipos.", ["Desarrollo"], "Desarrollo de un prototipo en equipos."),
    ("Inicio", ["Inicio"], ""),
])
def test_quitar_encabezado(texto, nombres, esperado):
    assert repartir.quitar_encabezado(texto, nombres) == esperado


# --- Esquema y validación -----------------------------------------------------------------------

def test_esquema_v_una_propiedad_por_campo():
    e = repartir.esquema("v", {})
    assert list(e["properties"]) == ["experiencia", "inicio", "desarrollo", "cierre"]
    assert set(e["required"]) == set(e["properties"])


def test_esquema_k_con_enum_de_propositos_e_instrumentos():
    e = repartir.esquema("k", {"instrumentos": ["Rúbrica", "Pauta de cotejo"]})
    item = e["properties"]["evaluaciones"]["items"]["properties"]
    assert item["proposito"]["enum"] == ["diagnostica", "formativa", "sumativa"]
    assert item["instrumento"]["enum"] == ["Rúbrica", "Pauta de cotejo"]
    # Sin catálogo de instrumentos no hay enum vacío (sería un esquema inválido): texto libre.
    sin = repartir.esquema("k", {"instrumentos": []})
    assert "enum" not in sin["properties"]["evaluaciones"]["items"]["properties"]["instrumento"]


def test_validar_texto_que_queda_vacio_tras_limpiar():
    errores = repartir.validar("v", {**V_OK, "cierre": "Cierre:"})
    assert errores == ["cierre: queda vacío sin el título"]


def test_validar_horas_y_largo():
    errores = repartir.validar("j", {"actividades": [
        {"descripcion": "x" * 3000, "meta": 1, "horas": 2},
        {"descripcion": "Arman el cableado.", "meta": None, "horas": 0}]})
    assert "actividades[0].descripcion: es muy largo" in errores
    assert any(e.startswith("actividades[1].horas") for e in errores)


# --- Con Groq: esquema estricto y partes en el panel (CA 1) ------------------------------------------

def _pedir(profe, eppa, slug, **extra):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/ia/{slug}/ideas", data={"repartir": "1", **extra}).get_data(as_text=True)


def test_v_con_groq_reparte_en_los_cuatro_campos(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps(V_OK)]
    html = _pedir(profe, eppa, "v")
    pedido = groq_guion.peticiones[0]
    formato = pedido["response_format"]["json_schema"]
    assert formato["strict"] is True
    assert list(formato["schema"]["properties"]) == ["experiencia", "inicio", "desarrollo", "cierre"]
    partes = _partes(html)
    assert [c for c, _ in partes] == ["experiencia", "inicio", "desarrollo", "cierre"]
    textos = dict(partes)
    assert textos["inicio"] == "Se presenta el caso y se activan conocimientos previos."
    assert textos["desarrollo"] == "En equipos recorren las actividades 1 a 3."
    for campo, texto in partes:  # CA 3: ningún valor empieza con el nombre de su campo
        assert not texto.lower().startswith(campo)
    assert "data-ia-llevar-todo" in html
    assert '"experiencia":' not in html.split('class="panel-ia')[1]  # no se muestra el JSON crudo
    assert "Pide un ajuste" not in html  # el ajuste es para las respuestas en texto (R03)
    assert problemas(html) == []
    with app.app_context():
        fila = consultar_uno("SELECT accion, prompt_versiones FROM sugerencia_ia ORDER BY id DESC LIMIT 1")
    versiones = json.loads(fila["prompt_versiones"])
    assert fila["accion"] == "ideas" and versiones["armado"] == prompts.VERSION_ARMADO >= 4
    assert versiones["repartir"] == repartir.VERSION >= 1


def test_sin_repartir_sigue_como_antes(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["- Una idea."]
    profe.post(f"/eppa/{eppa}/ia/v/ideas", data={"campo": "inicio"})
    assert "response_format" not in groq_guion.peticiones[0]


def test_repartir_solo_con_dame_ideas(app, profe, eppa, groq_guion):  # noqa: F811
    """`repartir=1` con otra acción (revisar) sigue en texto. W09b sumó BC, H, D, G y ELM."""
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["- Una observación."]
    html = profe.post(f"/eppa/{eppa}/ia/g/revisar", data={"repartir": "1"}).get_data(as_text=True)
    assert "response_format" not in groq_guion.peticiones[0]
    assert "data-ia-llevar-todo" not in html


def test_boton_propuesta_para_la_seccion(profe, eppa):  # noqa: F811
    for slug in ("v", "i", "j", "k"):
        html = profe.get(f"/eppa/{eppa}/{slug}").get_data(as_text=True)
        assert 'name="repartir" value="1"' in html, slug


def _metas(profe, eppa, textos):  # noqa: F811
    profe.post(f"/eppa/{eppa}/i", data=_filas([{"id": "", "texto": t} for t in textos]))


def test_j_filas_con_meta_resuelta_por_numero(app, profe, eppa, groq_guion):  # noqa: F811
    _metas(profe, eppa, ["Conocer los componentes.", "Armar el equipo."])
    with app.app_context():
        ids = [f["id"] for f in consultar("SELECT id FROM eppa_meta_parcial WHERE eppa_id = %s ORDER BY orden",
                                          (eppa,))]
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"actividades": [
        {"descripcion": "Actividad 1: Identifican componentes en un equipo real.", "meta": 1, "horas": 2},
        {"descripcion": "Arman un equipo en parejas.", "meta": 7, "horas": 1.5}]})]
    html = _pedir(profe, eppa, "j")
    filas = _filas_propuestas(html)
    assert filas == [
        {"descripcion": "Identifican componentes en un equipo real.", "meta": str(ids[0]), "horas": "2"},
        {"descripcion": "Arman un equipo en parejas.", "meta": "", "horas": "1,5"}]
    assert "La meta parcial 7 no existe" in html
    assert html.count('data-ia-insertar="fila"') == 2
    assert problemas(html) == []


def test_k_filas(app, profe, eppa, groq_guion):  # noqa: F811
    with app.app_context():
        ejecutar("INSERT IGNORE INTO catalogo_opcion (tipo, texto, orden, activo) VALUES ('instrumento', 'Rúbrica', 1, 1)")
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"evaluaciones": [
        {"proposito": "formativa", "instrumento": "Rúbrica", "actividad": None,
         "que_evalua": "Qué se evalúa: el diagrama de red."}]})]
    html = _pedir(profe, eppa, "k")
    esquema = groq_guion.peticiones[0]["response_format"]["json_schema"]["schema"]
    assert "Rúbrica" in esquema["properties"]["evaluaciones"]["items"]["properties"]["instrumento"]["enum"]
    assert _filas_propuestas(html) == [
        {"proposito": "formativa", "instrumento": "Rúbrica", "actividad": "", "que_evalua": "el diagrama de red."}]


# --- Copiar y pegar: el esquema va en el prompt y se valida al pegar (CA 1) ------------------------

def test_copiar_y_pegar_lleva_el_formato_en_el_prompt(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = _pedir(profe, eppa, "v")
    prompt = html_mod.unescape(re.search(r'class="form-control panel-ia-prompt[^>]*>(.*?)</textarea>',
                                         html, re.S).group(1))
    assert '"experiencia"' in prompt and '"cierre"' in prompt
    assert "Responde ÚNICAMENTE con el JSON" in prompt
    assert 'name="repartir" value="1"' in html.split("panel-ia-prompt")[-1]  # el formulario de pegar


def test_pegar_respuesta_invalida_muestra_errores(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/v/ideas", data={
        "repartir": "1", "ia": "claude", "respuesta": '{"experiencia": "Solo una."}'}).get_data(as_text=True)
    assert "falta este campo" in html
    assert "data-ia-insertar" not in html


def test_pegar_respuesta_valida_muestra_las_partes(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    pegado = "Aquí va:\n```json\n" + json.dumps(V_OK, ensure_ascii=False) + "\n```"
    html = profe.post(f"/eppa/{eppa}/ia/v/ideas", data={
        "repartir": "1", "ia": "claude", "respuesta": pegado}).get_data(as_text=True)
    assert [c for c, _ in _partes(html)] == ["experiencia", "inicio", "desarrollo", "cierre"]
    assert dict(_partes(html))["experiencia"] == "Los estudiantes asumen el desafío de la clínica del PC."
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM sugerencia_ia")["n"] == 1


def test_sin_sesion_no_reparte(app, eppa):  # noqa: F811
    """`repartir` no salta los permisos de la ruta (solo el responsable pide a la IA)."""
    r = app.test_client().post(f"/eppa/{eppa}/ia/v/ideas", data={"repartir": "1"})
    assert r.status_code in (302, 401, 403)


# --- W01b: el script del panel (CA 2, 4) -----------------------------------------------------------

SCRIPT = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "repartir_ia.js"
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="sin Node.js")
def test_funciones_puras_del_script():
    codigo = (f"const r = require({json.dumps(str(SCRIPT))});"
              "console.log(JSON.stringify(["
              "r.renombrar('descripcion-3', 7), r.renombrar('id-0', 2), r.renombrar('borrar:3', 7),"
              "r.renombrar('version_edicion', 4), r.renombrar('', 1),"
              "r.siguienteIndice(['id-0', 'texto-0', 'id-4', 'texto-4', 'version_edicion', 'csrf_token']),"
              "r.siguienteIndice([]),"
              "r.vacia({texto: '  '}), r.vacia({descripcion: '', meta: '3'})]));")
    salida = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(salida.stdout) == ["descripcion-7", "id-2", "borrar:7", "version_edicion", "", 5, 0,
                                         True, False]


def test_script_sin_innerhtml_ni_camino_propio_a_la_bd():
    js = SCRIPT.read_text(encoding="utf-8")
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js
    assert "fetch(" not in js  # guarda el autoguardado de siempre, con version_edicion
    assert 'new Event("input"' in js


def test_botones_ocultos_sin_javascript(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps(V_OK)]
    html = _pedir(profe, eppa, "v")
    bloques = re.findall(r"<div[^>]*data-ia-botones[^>]*>", html)
    assert bloques and all(" hidden" in b for b in bloques)
    # El texto de cada parte se lee sin JavaScript.
    assert "Se presenta el caso y se activan conocimientos previos." in html
    assert html.index("js/insertar_idea.js") < html.index("js/repartir_ia.js")


def test_reemplazar_fila_ofrece_las_filas_existentes(app, profe, eppa, groq_guion):  # noqa: F811
    _metas(profe, eppa, ["Conocer los componentes.", "Armar el equipo."])
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"metas": [{"texto": "Meta parcial 3: Probar el equipo armado."}]})]
    with app.app_context():  # el formulario de la sección viaja con sus filas (se guarda antes de pedir)
        metas = consultar("SELECT id, texto FROM eppa_meta_parcial WHERE eppa_id = %s ORDER BY orden", (eppa,))
    html = _pedir(profe, eppa, "i", **_filas([{"id": str(m["id"]), "texto": m["texto"]} for m in metas]))
    assert _filas_propuestas(html) == [{"texto": "Probar el equipo armado."}] * 2  # agregar y reemplazar
    opciones = re.findall(r'<option value="(\d+)">(Meta parcial \d+: [^<]*)</option>', html)
    assert opciones == [("0", "Meta parcial 1: Conocer los componentes."),
                        ("1", "Meta parcial 2: Armar el equipo.")]
    assert problemas(html) == []


# --- W01b en un navegador real (Chrome sin ventana, como T35) -------------------------------------

CHROME = (shutil.which("chrome") or shutil.which("google-chrome") or shutil.which("chromium")
          or next((r for r in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                               r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
                   if Path(r).is_file()), None))
STATIC = (Path(__file__).resolve().parent.parent / "app" / "static").as_uri()

# Hace clic como el docente y deja en <pre id="resultado"> lo que quedó en el formulario.
CLICS = """<script>
window.addEventListener('load', () => setTimeout(() => {
  const form = document.querySelector('form[data-autoguardado]');
  const filas = () => form.querySelectorAll('li.fila-lista').length;
  const valor = (n) => (form.querySelector(`[name="${n}"]`) || {}).value;
  const nombres = () => Array.from(form.elements).map(e => e.name).filter(n => /^(id|descripcion|meta|horas)-/.test(n));
  const clic = (sel) => document.querySelector(sel).click();
  const r = {antes: filas(), visibles: !document.querySelector('[data-ia-botones]').hidden};
  clic('[data-ia-insertar="fila"]');
  r.tras_agregar = filas(); r.nombres = nombres(); r.desc = valor('descripcion-2'); r.meta = valor('meta-2');
  r.horas = valor('horas-2'); r.id_nueva = valor('id-2'); r.titulo = form.querySelectorAll('li.fila-lista h3')[2].textContent;
  clic('[data-ia-deshacer]');
  r.tras_deshacer = filas();
  clic('[data-ia-llevar-todo]');
  r.tras_todo = filas();
  clic('[data-ia-deshacer]');
  r.tras_deshacer_todo = filas();
  document.querySelector('[data-ia-fila-destino]').value = '0';
  clic('[data-ia-insertar="reemplazar-fila"]');
  r.reemplazada = valor('descripcion-0'); r.estado = document.querySelector('[data-ia-estado]').textContent;
  clic('[data-ia-deshacer]');
  r.restaurada = valor('descripcion-0');
  const pre = document.createElement('pre'); pre.id = 'resultado'; pre.textContent = JSON.stringify(r);
  document.body.appendChild(pre);
}, 300));
</script>"""


@pytest.mark.skipif(CHROME is None, reason="sin Chrome")
def test_filas_en_el_navegador(app, profe, eppa, groq_guion, tmp_path):  # noqa: F811
    _metas(profe, eppa, ["Conocer los componentes.", "Armar el equipo."])
    profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": "Observan un equipo abierto.",
                                                "meta": "", "horas": "1"},
                                               {"id": "", "descripcion": "Dibujan sus partes.",
                                                "meta": "", "horas": "1"}]))
    with app.app_context():
        acts = consultar("SELECT id, descripcion FROM eppa_actividad WHERE eppa_id = %s ORDER BY orden", (eppa,))
        metas = [m["id"] for m in consultar("SELECT id FROM eppa_meta_parcial WHERE eppa_id = %s ORDER BY orden",
                                            (eppa,))]
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps({"actividades": [
        {"descripcion": "Arman un equipo en parejas.", "meta": 2, "horas": 1.5},
        {"descripcion": "Prueban el equipo armado.", "meta": 2, "horas": None}]})]
    html = _pedir(profe, eppa, "j", **_filas([{"id": str(a["id"]), "descripcion": a["descripcion"], "meta": "",
                                               "horas": "1"} for a in acts]))
    html = html.replace('"/static/', f'"{STATIC}/').replace("</body>", CLICS + "</body>")
    archivo = tmp_path / "j.html"
    archivo.write_text(html, encoding="utf-8")
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
                          "--virtual-time-budget=4000", "--dump-dom", archivo.as_uri()],
                         capture_output=True, text=True, encoding="utf-8", timeout=60).stdout
    r = json.loads(html_mod.unescape(re.search(r'<pre id="resultado">(.*?)</pre>', dom, re.S).group(1)))
    assert r["visibles"] is True
    assert (r["antes"], r["tras_agregar"], r["tras_deshacer"]) == (2, 3, 2)
    assert (r["desc"], r["meta"], r["horas"], r["id_nueva"]) == ("Arman un equipo en parejas.", str(metas[1]),
                                                                  "1,5", "")
    assert r["titulo"].strip() == "Actividad 3"
    assert {"id-2", "descripcion-2", "meta-2", "horas-2"} <= set(r["nombres"])
    assert (r["tras_todo"], r["tras_deshacer_todo"]) == (4, 2)  # un solo «Deshacer» quita las dos
    assert r["reemplazada"] == "Arman un equipo en parejas." and "reemplazaste" in r["estado"]
    assert r["restaurada"] == "Observan un equipo abierto."


CLICS_V = """<script>
window.addEventListener('load', () => setTimeout(() => {
  const v = (id) => document.getElementById(id).value;
  const clic = (sel) => document.querySelector(sel).click();
  const estado = () => document.querySelector('[data-ia-estado]').textContent;
  const r = {};
  clic('[data-ia-insertar="agregar"][data-ia-campo="inicio"]');
  r.inicio = v('inicio');
  clic('[data-ia-insertar="agregar"][data-ia-campo="inicio"]');
  r.inicio_otra_vez = v('inicio'); r.aviso = estado();
  clic('[data-ia-llevar-todo]');
  r.todo = ['experiencia', 'inicio', 'desarrollo', 'cierre'].map(v);
  clic('[data-ia-deshacer]');
  r.tras_deshacer = ['experiencia', 'inicio', 'desarrollo', 'cierre'].map(v);
  const pre = document.createElement('pre'); pre.id = 'resultado'; pre.textContent = JSON.stringify(r);
  document.body.appendChild(pre);
}, 300));
</script>"""


@pytest.mark.skipif(CHROME is None, reason="sin Chrome")
def test_campos_v_en_el_navegador(app, profe, eppa, groq_guion, tmp_path):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [json.dumps(V_OK)]
    html = _pedir(profe, eppa, "v", experiencia="Lo que ya estaba.")
    html = html.replace('"/static/', f'"{STATIC}/').replace("</body>", CLICS_V + "</body>")
    archivo = tmp_path / "v.html"
    archivo.write_text(html, encoding="utf-8")
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
                          "--virtual-time-budget=4000", "--dump-dom", archivo.as_uri()],
                         capture_output=True, text=True, encoding="utf-8", timeout=60).stdout
    r = json.loads(html_mod.unescape(re.search(r'<pre id="resultado">(.*?)</pre>', dom, re.S).group(1)))
    inicio = "Se presenta el caso y se activan conocimientos previos."
    assert r["inicio"] == r["inicio_otra_vez"] == inicio
    assert "ya está al final de «Inicio»" in r["aviso"]
    assert r["todo"] == ["Lo que ya estaba.\n\nLos estudiantes asumen el desafío de la clínica del PC.", inicio,
                         "En equipos recorren las actividades 1 a 3.",
                         "Comparten el producto final y reflexionan sobre la unidad."]
    assert r["tras_deshacer"] == ["Lo que ya estaba.", inicio, "", ""]  # deshace solo el «Llevar todo»
