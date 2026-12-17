"""Elegir IA · M02 – Admin → IA: IA que se ofrecen a los docentes e IA por defecto de cada acción (cuatro opciones)."""
import json
import re

import pytest
from test_t13a_admin_ia import _config, _form, admin  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import ejecutar
from app.services import ia

TODAS = ["groq", "claude", "chatgpt", "gemini"]


def _con(**cambios):
    return {**_form(ia_proveedor_extraccion="claude", ia_proveedor_revision="claude",
                    ia_proveedor_instrumento="claude"), "ia_ofrecidas": TODAS, **cambios}


def test_muestra_las_cuatro_ia_y_las_ofrecidas(app, admin):  # noqa: F811
    html = admin.get("/admin/ia").data.decode()
    for nombre in ("Groq (respuesta automática)", "Claude (copiar y pegar)", "ChatGPT (copiar y pegar)",
                   "Gemini (copiar y pegar)"):
        assert nombre in html
    assert "IA que se ofrecen a los docentes" in html
    marcadas = re.findall(r'<input[^>]*name="ia_ofrecidas"[^>]*value="(\w+)"[^>]*checked', html)
    assert marcadas == TODAS
    assert re.search(r'name="ia_proveedor_revision"[^>]*value="claude"[^>]*checked', html)  # antes «manual»
    assert problemas(html) == []


def test_guardar_ofrecidas_y_defectos(app, admin):  # noqa: F811
    r = admin.post("/admin/ia", data=_con(ia_ofrecidas=["claude", "gemini", "groq"],
                                          ia_proveedor_ayuda="gemini", ia_proveedor_extraccion="chatgpt"),
                   follow_redirects=True)
    assert "Configuración de la IA guardada" in r.data.decode()
    assert _config(app, "ia_ofrecidas") == "groq,claude,gemini"
    with app.app_context():
        assert ia.ofrecidas() == ["groq", "claude", "gemini"]
        assert ia.proveedor_de("ideas") == "gemini"
        assert ia.proveedor_de("extraccion") == "chatgpt"


def test_el_valor_antiguo_manual_se_guarda_como_claude(app, admin):  # noqa: F811
    admin.post("/admin/ia", data=_con(ia_proveedor_ayuda="manual"))
    assert _config(app, "ia_proveedor_ayuda") == "claude"


@pytest.mark.parametrize("cambio, mensaje", [
    ({"ia_ofrecidas": []}, "Ofrece al menos una IA a los docentes."),
    ({"ia_ofrecidas": ["claude"], "ia_proveedor_ayuda": "groq"},
     "La IA por defecto de «Ayuda por sección» (Groq) no está entre las que se ofrecen."),
    ({"ia_ofrecidas": ["groq"], "ia_proveedor_revision": "claude"},
     "La IA por defecto de «Revisión de alineación» (Claude) no está entre las que se ofrecen."),
    ({"ia_proveedor_ayuda": "falso"}, "Elige un proveedor válido"),
])
def test_rechaza(app, admin, cambio, mensaje):  # noqa: F811
    r = admin.post("/admin/ia", data=_con(**cambio))
    assert r.status_code == 422 and mensaje in r.data.decode()
    assert _config(app, "ia_ofrecidas") is None


def test_extraccion_puede_no_estar_ofrecida(app, admin):  # noqa: F811
    """La extracción la usa solo el admin: su IA no tiene que estar entre las que se ofrecen a los docentes."""
    r = admin.post("/admin/ia", data=_con(ia_ofrecidas=["groq"], ia_proveedor_ayuda="groq",
                                          ia_proveedor_revision="groq", ia_proveedor_instrumento="groq",
                                          ia_proveedor_extraccion="gemini"))
    assert r.status_code == 302 and _config(app, "ia_proveedor_extraccion") == "gemini"


def test_uso_cuenta_las_pegadas_de_todas_las_ia(app, admin, crear_usuario):  # noqa: F811
    uid = crear_usuario(email="profe@colegio.cl", nombre="Profe Uso", roles=["profesor"])
    with app.app_context():
        for proveedor in ("manual", "claude", "chatgpt", "gemini", "groq"):
            ejecutar("INSERT INTO sugerencia_ia (usuario_id, accion, prompt_versiones, proveedor, modelo, estado) "
                     "VALUES (%s, 'ideas', %s, %s, %s, 'ok')", (uid, json.dumps({}), proveedor, proveedor))
    html = admin.get("/admin/uso").data.decode()
    fila = html[html.index("Profe Uso"):].split("</tr>")[0]
    assert ">4<" in fila  # pegadas: manual (antiguas), claude, chatgpt y gemini
