"""W09e: las ideas para la sección completa (sin cursor y con todo lleno) también se pueden llevar: a su único
campo de texto o, si hay varios, al que se elija en «Llevar a». Casillas, horas y filas de I, J y K no cambian."""
import html as html_mod
import json
import re
import subprocess

import pytest
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_r02_idea_al_campo import LISTA, _bloque, _ideas
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _filas
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas
from test_w01_repartir import CHROME, STATIC

# Todo lleno (casillas incluidas, del catálogo de la migración 008): sin cursor, las ideas son para la sección.
G_LLENA = {"enfasis_sel": "Autonomía", "enfasis_detalle": "Debates", "rasgos_sel": "Presencia",
           "sello_marista": "Trabajo en equipo", "aprendizaje_de_todos": "Tutoría entre pares"}
D_LLENA = {"estrategias_sel": "Aprendizaje Basado en Proyectos (ABP)", "estrategia": "ABP: el kiosco del colegio."}


def _opciones(html):
    m = re.search(r"<select[^>]*data-ia-destino-campo[^>]*>(.*?)</select>", html, re.S)
    return re.findall(r'<option value="([^"]*)"', m.group(1)) if m else []


def _ocultos(html):
    m = re.search(r'<form[^>]*>((?:(?!</form>).)*name="respuesta")', html, re.S)
    return dict(re.findall(r'type="hidden" name="(\w+)" value="([^"]*)"', m.group(1))) if m else {}


def test_g_seccion_completa_con_groq_elige_el_campo(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data=G_LLENA).get_data(as_text=True)
    assert [m for m, _ in _ideas(html)] == ["reemplazar", "agregar"] * 3
    assert _opciones(html) == ["enfasis_detalle", "sello_marista", "aprendizaje_de_todos"]
    assert "Llevar a" in html
    assert problemas(html) == []


def test_d_seccion_completa_un_solo_campo(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/d/ideas", data=D_LLENA).get_data(as_text=True)
    assert 'data-ia-destino="estrategia"' in _bloque(html)
    assert _opciones(html) == []  # un solo campo de texto: sin selector
    assert len(_ideas(html)) == 6


def test_d_seccion_completa_pegada_de_claude(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/d/ideas", data={"ia": "claude", **D_LLENA}).get_data(as_text=True)
    assert _ocultos(html).get("llevar") == "1" and _ocultos(html).get("campo") == ""
    html = profe.post(f"/eppa/{eppa}/ia/d/ideas", data={"ia": "claude", "campo": "", "llevar": "1",
                                                         "respuesta": LISTA}).get_data(as_text=True)
    assert 'data-ia-destino="estrategia"' in _bloque(html)
    assert len(_ideas(html)) == 6


def test_lista_sin_cursor_sigue_sin_botones(app, profe, eppa, groq_guion):  # noqa: F811
    profe.post(f"/eppa/{eppa}/i", data=_filas([{"id": "", "texto": "Conocer los componentes."}]))
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/i/ideas", data={}).get_data(as_text=True)
    assert _ideas(html) == [] and not _bloque(html)


# --- En un navegador real: elegir el campo, reemplazar y deshacer ----------------------------------------

CLICS = """<script>
window.addEventListener('load', () => setTimeout(() => {
  const v = (id) => document.getElementById(id).value;
  const sel = document.querySelector('[data-ia-destino-campo]');
  const r = {visible: !document.querySelector('section.llevar-idea').hidden};
  sel.value = 'aprendizaje_de_todos'; sel.dispatchEvent(new Event('change', {bubbles: true}));
  document.querySelector('[data-ia-insertar="reemplazar"]').click();
  r.aprendizaje = v('aprendizaje_de_todos'); r.sello = v('sello_marista');
  r.estado = document.querySelector('[data-ia-estado]').textContent;
  sel.value = 'sello_marista'; sel.dispatchEvent(new Event('change', {bubbles: true}));
  document.querySelector('[data-ia-deshacer]').click();
  r.tras_deshacer = [v('aprendizaje_de_todos'), v('sello_marista')];
  const pre = document.createElement('pre'); pre.id = 'resultado'; pre.textContent = JSON.stringify(r);
  document.body.appendChild(pre);
}, 300));
</script>"""


@pytest.mark.skipif(CHROME is None, reason="sin Chrome")
def test_elegir_campo_en_el_navegador(app, profe, eppa, groq_guion, tmp_path):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [LISTA]
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data=G_LLENA).get_data(as_text=True)
    html = html.replace('"/static/', f'"{STATIC}/').replace("</body>", CLICS + "</body>")
    archivo = tmp_path / "g.html"
    archivo.write_text(html, encoding="utf-8")
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
                          "--virtual-time-budget=4000", "--dump-dom", archivo.as_uri()],
                         capture_output=True, text=True, encoding="utf-8", timeout=60).stdout
    r = json.loads(html_mod.unescape(re.search(r'<pre id="resultado">(.*?)</pre>', dom, re.S).group(1)))
    assert r["visible"] is True
    assert r["aprendizaje"].startswith("Oración inicial") and r["sello"] == "Trabajo en equipo"
    assert "Aprendizaje de todos" in r["estado"]
    # «Deshacer» devuelve el campo donde se llevó la idea, aunque después se elija otro.
    assert r["tras_deshacer"] == ["Tutoría entre pares", "Trabajo en equipo"]
