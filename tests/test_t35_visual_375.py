"""T35 – Revisión visual a 375 px (C26) con Chrome sin ventana. Es lenta, así que es opcional:

    REVISION_VISUAL=1 python -m pytest tests/test_t35_visual_375.py

Cada página se guarda en un HTML dentro de un iframe de 375 px (Chrome sin ventana no baja de
500 px) y un script mide si algo se sale del ancho. Las capturas de J, K, D, revisión, plan,
usuarios y cursos quedan en la carpeta temporal del test para mirarlas."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t32_exportar_texto import _llenar

from app.db import consultar_uno
from app.eppa.secciones import SECCIONES

CHROME = (shutil.which("chrome") or shutil.which("google-chrome") or shutil.which("chromium")
          or next((r for r in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                               r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
                   if os.path.isfile(r)), None))
STATIC = (Path(__file__).resolve().parent.parent / "app" / "static").as_uri()

pytestmark = pytest.mark.skipif(not (os.environ.get("REVISION_VISUAL") and CHROME),
                                reason="revisión visual opcional: REVISION_VISUAL=1 y Chrome instalado")
MEDIR = """<script>
window.addEventListener('load', () => setTimeout(() => {
  const w = document.documentElement.clientWidth, fuera = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width && r.right > w + 1 && !el.closest('.table-responsive, .pasos, .texto-pagina, pre')) {
      fuera.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
                 (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).join('.') : '') +
                 ' →' + Math.round(r.right));
    }
  }
  const medida = JSON.stringify({w, sw: document.documentElement.scrollWidth, fuera: fuera.slice(0, 8)});
  (window.parent !== window ? window.parent.document.body : document.body).setAttribute('data-medida', medida);
}, 300));
</script>"""


def _medir(cliente, url, nombre, salida, foto=False):
    html = cliente.get(url).get_data(as_text=True)
    html = html.replace('"/static/', f'"{STATIC}/').replace("</body>", MEDIR + "</body>")
    archivo = salida / f"{nombre}.html"
    archivo.write_text(html, encoding="utf-8")
    marco = salida / f"{nombre}-375.html"
    marco.write_text(f'<!DOCTYPE html><html><body style="margin:0"><iframe src="{archivo.name}" '
                     f'style="width:375px;height:1400px;border:0"></iframe></body></html>', encoding="utf-8")
    archivo = marco
    base = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=600,1400",
            "--allow-file-access-from-files", "--virtual-time-budget=4000"]
    dom = subprocess.run(base + ["--dump-dom", archivo.as_uri()], capture_output=True, text=True,
                         encoding="utf-8", timeout=60).stdout
    if foto:
        subprocess.run(base + [f"--screenshot={salida / (nombre + '.png')}", archivo.as_uri()],
                       capture_output=True, timeout=60)
    m = re.search(r"data-medida=\"([^\"]+)\"", dom)
    return json.loads(m.group(1).replace("&quot;", '"')) if m else {"error": "sin medida"}


def test_375(app, profe, eppa, catalogo, plan, crear_usuario, tmp_path):  # noqa: F811
    print(f"Capturas en {tmp_path}")
    _llenar(app, eppa, catalogo, crear_usuario)
    paginas = {"panel": "/", "mis_eppa": "/eppa", "planes": "/planes", "plan": f"/planes/{plan}",
               "nueva": f"/eppa/nueva?plan={plan}", "exportar": f"/eppa/{eppa}/exportar",
               "docentes": f"/eppa/{eppa}/docentes", "clave": "/cuenta/clave"}
    paginas |= {f"sec_{s.slug}": f"/eppa/{eppa}/{s.slug}" for s in SECCIONES}
    resultados = {n: _medir(profe, u, n, tmp_path, foto=n in ("sec_j", "sec_k", "sec_d", "sec_revision", "plan"))
                  for n, u in paginas.items()}
    profe.post("/auth/logout")
    login(profe, email="admin@colegio.cl")
    programa_id, _ = catalogo["programa"]("SO")
    for n, u in {"admin": "/admin/", "usuarios": "/admin/usuarios", "cursos": "/admin/cursos",
                 "asignaturas": "/admin/asignaturas", "ia": "/admin/ia", "uso": "/admin/uso",
                 "prompts": "/admin/prompts", "rubrica": "/admin/rubrica", "ejemplos": "/admin/ejemplos",
                 "opciones": "/admin/opciones", "programas": "/programas",
                 "programa": f"/programas/{programa_id}"}.items():
        resultados[n] = _medir(profe, u, n, tmp_path, foto=n in ("cursos", "usuarios"))
    (tmp_path / "resultados.json").write_text(json.dumps(resultados, indent=1, ensure_ascii=False), encoding="utf-8")
    malos = {n: r for n, r in resultados.items() if r.get("error") or r["sw"] > r["w"] or r["fuera"]}
    assert malos == {}
