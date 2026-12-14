"""T35 – Móvil y accesibilidad (C26): recorre las páginas de la app y revisa el HTML servido.

En cada página: idioma, un solo h1, ids únicos, todo control de formulario con su etiqueta,
botones y enlaces con texto, sin anchos fijos que rompan los 375 px, y la tabla dentro de un
contenedor con scroll propio. Además, el contraste de los colores institucionales (WCAG AA).
La revisión visual a 375 px es aparte y opcional: tests/test_t35_visual_375.py."""
import re
from pathlib import Path

import pytest
from conftest import login
from lxml import html as lhtml
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t32_exportar_texto import _llenar

from app.db import consultar_uno
from app.eppa.secciones import SECCIONES

CSS = Path(__file__).resolve().parent.parent / "app" / "static" / "app.css"
_ANCHO_FIJO = re.compile(r"(?:^|;)\s*(?:min-)?width\s*:\s*(\d+)px")
_SIN_ETIQUETA = {"hidden", "submit", "button", "reset", "image"}


def problemas(html):
    """Lista de problemas de accesibilidad del HTML de una página."""
    doc = lhtml.fromstring(html)
    salida = []
    if doc.get("lang") != "es-CL":
        salida.append("<html> sin lang=es-CL")
    h1 = doc.xpath("//h1")
    if len(h1) != 1:
        salida.append(f"{len(h1)} h1 (debe haber uno)")
    ids = doc.xpath("//@id")
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        salida.append(f"ids repetidos: {repetidos}")
    etiquetados = set(doc.xpath("//label/@for"))
    for c in doc.xpath("//input | //select | //textarea"):
        if c.tag == "input" and (c.get("type") or "text") in _SIN_ETIQUETA:
            continue
        if c.get("hidden") is not None:
            continue
        if (c.get("id") in etiquetados or c.get("aria-label") or c.get("aria-labelledby")
                or c.xpath("ancestor::label")):
            continue
        salida.append(f"control sin etiqueta: {c.tag} name={c.get('name')!r}")
    for b in doc.xpath("//button | //a[@href]"):
        texto = " ".join(b.text_content().split())
        if not (texto or b.get("aria-label") or b.get("title")):
            salida.append(f"{b.tag} sin texto: {lhtml.tostring(b)[:80]!r}")
    for img in doc.xpath("//img[not(@alt)]"):
        salida.append(f"imagen sin alt: {img.get('src')}")
    for el in doc.xpath("//*[@style]"):
        for ancho in _ANCHO_FIJO.findall(el.get("style")):
            if int(ancho) > 340:
                salida.append(f"ancho fijo de {ancho}px en <{el.tag}>")
    for tabla in doc.xpath("//table[not(ancestor::*[contains(concat(' ', @class, ' '), ' table-responsive ')])]"):
        salida.append("tabla fuera de .table-responsive (scroll horizontal en el celular)")
    return salida


def _revisar(cliente, urls):
    errores = {}
    for url in urls:
        r = cliente.get(url)
        assert r.status_code == 200, (url, r.status_code)
        encontrados = problemas(r.get_data(as_text=True))
        if encontrados:
            errores[url] = encontrados
    assert errores == {}


def test_paginas_publicas(client):
    _revisar(client, ["/auth/login"])


def test_paginas_del_docente(app, profe, eppa, catalogo, plan, crear_usuario):  # noqa: F811
    _llenar(app, eppa, catalogo, crear_usuario)
    urls = ["/", "/eppa", f"/eppa/nueva?plan={plan}", "/eppa/nueva", "/planes", f"/planes/{plan}",
            "/cuenta/clave", f"/eppa/{eppa}/exportar", f"/eppa/{eppa}/docentes"]
    urls += [f"/eppa/{eppa}/{s.slug}" for s in SECCIONES]
    urls += [f"/eppa/{eppa}/j?agregar=1", f"/eppa/{eppa}/k?agregar=1"]
    _revisar(profe, urls)
    assert "js/pasos.js" in profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)   # paso actual a la vista
    # El codocente ve las secciones en solo lectura.
    profe.post("/auth/logout")
    login(profe, email="ana@colegio.cl")
    _revisar(profe, [f"/eppa/{eppa}/{s.slug}" for s in SECCIONES])


def test_paginas_del_admin(app, client, catalogo, semillas):  # noqa: F811
    programa_id, _ = catalogo["programa"]("PBD")
    login(client, email="admin@colegio.cl")
    with app.app_context():
        usuario = consultar_uno("SELECT id FROM usuario ORDER BY id LIMIT 1")["id"]
        asignatura = consultar_uno("SELECT id FROM asignatura_modulo ORDER BY id LIMIT 1")["id"]
    urls = ["/admin/", "/admin/usuarios", f"/admin/usuarios/{usuario}", "/admin/usuarios/importar",
            "/admin/especialidades", "/admin/asignaturas", f"/admin/asignaturas/{asignatura}", "/admin/cursos",
            "/admin/plantilla-eppa", "/admin/ia", "/admin/uso", "/admin/prompts", "/admin/prompts/seccion_H",
            "/admin/prompts/seccion_H/nueva", "/admin/rubrica", "/admin/ejemplos", "/admin/opciones",
            "/programas", "/programas/nuevo", f"/programas/{programa_id}"]
    _revisar(client, urls)


# --- Contraste (WCAG 2.1 AA: 4,5:1 texto normal; 3:1 texto grande y bordes de foco) ---------

def _variables():
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6})", CSS.read_text(encoding="utf-8")))


def _luminancia(hexa):
    def canal(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(hexa[i:i + 2]) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("texto, fondo, minimo, donde", [
    ("#FFFFFF", "azul", 4.5, "banda, botón azul y paso actual"),
    ("#FFFFFF", "azul-claro", 4.5, "botón azul al pasar el mouse"),
    ("dorado", "azul", 4.5, "«EPPA» en la marca y elementos dorados sobre azul"),
    ("azul", "dorado", 4.5, "botón dorado («Salir»)"),
    ("dorado-oscuro", "#FFFFFF", 4.5, "etiqueta de sección y referencia marista"),
    ("dorado-oscuro", "#FFFFFF", 3.0, "contorno de foco sobre fondo blanco"),
    ("dorado", "azul", 3.0, "contorno de foco sobre la banda azul"),
    ("dorado", "tarjeta-oscura", 3.0, "contorno de foco en modo oscuro"),
    ("dorado", "tarjeta-oscura", 4.5, "etiqueta de sección en modo oscuro"),
    ("#FFFFFF", "azul-boton-oscuro", 4.5, "botón azul en modo oscuro"),
    ("#FFFFFF", "azul-boton-oscuro-hover", 4.5, "botón azul en modo oscuro, al pasar el mouse"),
    ("azul-boton-oscuro", "tarjeta-oscura", 1.8, "el botón azul se distingue de la tarjeta oscura"),
])
def test_contraste(texto, fondo, minimo, donde):
    colores = _variables() | {"tarjeta-oscura": "#12203d"}
    a, b = (colores.get(c, c) for c in (texto, fondo))
    assert contraste(a, b) >= minimo, f"{donde}: {contraste(a, b):.2f}:1 < {minimo}:1"
