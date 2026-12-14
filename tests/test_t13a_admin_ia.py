"""T13a – Administración de la IA (C23, C24): /admin/ia (proveedor, modelo, límite) y /admin/uso."""
import json
import secrets
from pathlib import Path

import pytest
from conftest import login

from app.db import consultar_uno, ejecutar
from app.services import ia, uso_ia


@pytest.fixture
def admin(app, client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _config(app, clave):
    with app.app_context():
        fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (clave,))
        return fila["valor"] if fila else None


def _form(**cambios):
    datos = {"ia_proveedor_ayuda": "groq", "ia_proveedor_extraccion": "manual",
             "ia_proveedor_revision": "manual", "ia_modelo": "openai/gpt-oss-120b",
             "ia_limite_diario_default": "40"}
    datos.update(cambios)
    return datos


def test_solo_admin(app, client, crear_usuario):
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client)
    for url in ("/admin/ia", "/admin/uso"):
        assert client.get(url).status_code == 403
    assert client.post("/admin/ia", data=_form()).status_code == 403


def test_muestra_los_valores_vigentes_y_enlaces(app, admin):
    inicio = admin.get("/admin/").get_data(as_text=True)
    assert 'href="/admin/ia"' in inicio and 'href="/admin/uso"' in inicio
    html = admin.get("/admin/ia").get_data(as_text=True)
    assert 'value="openai/gpt-oss-120b"' in html          # el modelo por defecto
    assert 'value="40"' in html                          # el límite por defecto
    assert "Ayuda por sección" in html and "Extracción de programas" in html
    assert "Revisión de alineación" in html


def test_guardar_cambia_el_proveedor_y_el_limite(app, admin):
    r = admin.post("/admin/ia", data=_form(ia_proveedor_ayuda="manual", ia_proveedor_revision="groq",
                                           ia_modelo="llama-3.3-70b-versatile",
                                           ia_limite_diario_default="12"), follow_redirects=True)
    assert "Configuración de la IA guardada" in r.get_data(as_text=True)
    assert _config(app, "ia_proveedor_ayuda") == "manual"
    assert _config(app, "ia_proveedor_revision") == "groq"
    assert _config(app, "ia_modelo") == "llama-3.3-70b-versatile"
    with app.app_context():
        assert ia.proveedor_de("ideas") == "manual"
        assert ia.proveedor_de("alineacion") == "groq"
        uid = consultar_uno("SELECT id FROM usuario WHERE email = 'admin@colegio.cl'")["id"]
        assert uso_ia.limite_diario(uid) == 12


@pytest.mark.parametrize("cambio, mensaje", [
    ({"ia_proveedor_ayuda": "falso"}, "proveedor"),
    ({"ia_modelo": ""}, "modelo"),
    ({"ia_modelo": "modelo con espacios"}, "modelo"),
    ({"ia_limite_diario_default": "-1"}, "límite"),
    ({"ia_limite_diario_default": "muchas"}, "límite"),
    ({"ia_limite_diario_default": "5000"}, "límite"),
])
def test_valores_invalidos_no_se_guardan(app, admin, cambio, mensaje):
    r = admin.post("/admin/ia", data=_form(**cambio))
    assert r.status_code == 422
    assert mensaje in r.get_data(as_text=True).lower()
    assert _config(app, "ia_proveedor_ayuda") is None     # nada se guardó


def test_ninguna_clave_en_html_ni_js(app, admin):
    secreto = "gsk_" + secrets.token_urlsafe(24)
    app.config["OPENAI_COMPAT_API_KEY"] = secreto
    html = admin.get("/admin/ia").get_data(as_text=True)
    assert "La clave de Groq está configurada" in html
    paginas = [html] + [admin.get(u).get_data(as_text=True) for u in ("/admin/", "/admin/uso")]
    estaticos = Path(app.static_folder) / "js"
    paginas += [admin.get(f"/static/js/{js.name}").get_data(as_text=True) for js in estaticos.glob("*.js")]
    assert all(secreto not in p and secreto[:12] not in p for p in paginas)
    app.config["OPENAI_COMPAT_API_KEY"] = ""
    assert "No hay clave de Groq" in admin.get("/admin/ia").get_data(as_text=True)


def test_uso_por_usuario_y_dia(app, admin, crear_usuario):
    uid = crear_usuario(email="profe@colegio.cl", nombre="Profe Uso", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO uso_ia (usuario_id, fecha, llamadas, tokens_entrada, tokens_salida) "
                 "VALUES (%s, CURDATE(), 7, 1500, 300), (%s, CURDATE() - INTERVAL 1 DAY, 2, 10, 5)",
                 (uid, uid))
        for proveedor, estado in (("manual", "ok"), ("manual", "ok"), ("groq", "error")):
            ejecutar("INSERT INTO sugerencia_ia (usuario_id, accion, prompt_versiones, proveedor, modelo, "
                     "estado) VALUES (%s, 'ideas', %s, %s, %s, %s)",
                     (uid, json.dumps({}), proveedor, proveedor, estado))
    html = admin.get("/admin/uso").get_data(as_text=True)
    assert "Profe Uso" in html
    fila_hoy = html[html.index("Profe Uso"):].split("</tr>")[0]
    assert ">7<" in fila_hoy and ">2<" in fila_hoy and ">1<" in fila_hoy   # llamadas, pegadas, errores
    assert "1.500" in fila_hoy                                            # tokens de entrada
    assert html.count("Profe Uso") == 2                                   # hoy y ayer


def test_uso_vacio(admin):
    html = admin.get("/admin/uso").get_data(as_text=True)
    assert "Nadie ha usado la IA" in html
