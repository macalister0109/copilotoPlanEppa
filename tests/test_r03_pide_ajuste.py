"""R03 y R04 – «Pide un ajuste»: continúa la conversación con Groq, con los mismos controles (CA 5, 6, 7)."""
import html as html_mod
import json
import re

from conftest import login
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar

PRIMERA = "- Oración inicial con un texto de Champagnat."


def _conversacion(html):
    m = re.search(r'name="conversacion" value="([^"]*)"', html)
    assert m, "falta el formulario de ajuste"
    return json.loads(html_mod.unescape(m.group(1)))


def _ideas(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = [PRIMERA]
    return profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"campo": "sello_marista"}).get_data(as_text=True)


def _ajustar(profe, eppa, conversacion, ajuste, accion="ideas", **extra):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/ia/g/{accion}/ajuste", data={
        "conversacion": json.dumps(conversacion), "ajuste": ajuste, "campo": "sello_marista", "ia": "groq", **extra})


def _sugerencias(app):
    with app.app_context():
        return consultar("SELECT accion, prompt_versiones, prompt FROM sugerencia_ia ORDER BY id")


def test_la_respuesta_ofrece_ajustar(app, profe, eppa, groq_guion):  # noqa: F811
    html = _ideas(app, profe, eppa, groq_guion)
    assert f'action="/eppa/{eppa}/ia/g/ideas/ajuste#ayuda-ia"' in html
    assert _conversacion(html) == [{"role": "assistant", "content": PRIMERA}]
    assert "Pide un ajuste" in html and "Quedan 4" in html
    assert problemas(html) == []


def test_ajuste_continua_la_conversacion(app, profe, eppa, groq_guion):  # noqa: F811
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    with app.app_context():
        version = consultar_uno("SELECT version_edicion FROM eppa WHERE id = %s", (eppa,))["version_edicion"]
    groq_guion.respuestas = ["- Oración breve al inicio, ligada a la meta."]
    html = _ajustar(profe, eppa, conv, "más corto").get_data(as_text=True)
    mensajes = groq_guion.peticiones[-1]["messages"]
    assert [m["role"] for m in mensajes] == ["user", "assistant", "user"]
    assert mensajes[0]["content"] == groq_guion.peticiones[0]["messages"][0]["content"]  # el prompt original
    assert mensajes[1]["content"] == PRIMERA and mensajes[2]["content"] == "más corto"
    assert "Oración breve al inicio" in html and "Quedan 3" in html
    assert _conversacion(html) == conv + [
        {"role": "user", "content": "más corto"},
        {"role": "assistant", "content": "- Oración breve al inicio, ligada a la meta."}]
    assert "más corto" in html.split("Prompt enviado")[1]  # la transparencia incluye la conversación
    assert 'data-ia-insertar="agregar"' in html  # la idea ajustada también se puede llevar al campo
    ultima = _sugerencias(app)[-1]
    assert json.loads(ultima["prompt_versiones"])["ajuste"] == 1 and "más corto" in ultima["prompt"]
    with app.app_context():  # el ajuste no toca la sección
        assert consultar_uno("SELECT version_edicion FROM eppa WHERE id = %s", (eppa,))["version_edicion"] == version
    assert problemas(html) == []


def test_privacidad_del_ajuste(app, profe, eppa, groq_guion):  # noqa: F811
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    llamadas = len(groq_guion.peticiones)
    html = _ajustar(profe, eppa, conv, "que mencione a 12.345.678-5").get_data(as_text=True)
    assert len(groq_guion.peticiones) == llamadas  # no salió nada
    assert "12.345.678-5" in html and "Enviar igual" in html
    assert _conversacion(html) == conv  # la conversación se conserva
    _ajustar(profe, eppa, conv, "que mencione a 12.345.678-5", confirmado_pii="1")
    assert len(groq_guion.peticiones) == llamadas + 1
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM pii_confirmacion WHERE eppa_id = %s", (eppa,))["n"] == 1


def test_terminos_excluidos_y_citas_en_el_ajuste(app, profe, eppa, groq_guion):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET acuerdo_alcance = 'Sin bases de datos.', terminos_excluidos = 'bases de datos' "
                 "WHERE id = %s", (eppa,))
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    groq_guion.respuestas = ["- Usar bases de datos.", "- Usar tablas en papel."]
    html = _ajustar(profe, eppa, conv, "algo más práctico").get_data(as_text=True)
    reintento = groq_guion.peticiones[-1]["messages"]
    assert [m["role"] for m in reintento] == ["user", "assistant", "user", "assistant", "user"]
    assert "bases de datos" in reintento[-1]["content"]  # el corrector
    assert "Usar tablas en papel" in html


def test_maximo_de_ajustes(app, profe, eppa, groq_guion):  # noqa: F811
    _config(app, "ia_max_ajustes", "1")
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    html = _ajustar(profe, eppa, conv, "más corto").get_data(as_text=True)
    assert "Llegaste al máximo de ajustes" in html and 'name="ajuste"' not in html
    llamadas = len(groq_guion.peticiones)
    conv2 = _conversacion(html)
    html = _ajustar(profe, eppa, conv2, "otra vez").get_data(as_text=True)  # el servidor lo revisa igual
    assert len(groq_guion.peticiones) == llamadas and "Llegaste al máximo de ajustes" in html


def test_cero_ajustes_no_ofrece_el_cuadro(app, profe, eppa, groq_guion):  # noqa: F811
    _config(app, "ia_max_ajustes", "0")
    html = _ideas(app, profe, eppa, groq_guion)
    assert 'name="ajuste"' not in html


def test_limite_de_groq_conserva_la_conversacion(app, profe, eppa, groq_guion):  # noqa: F811
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    groq_guion.codigo = 429
    groq_guion.error = {"error": {"message": "Rate limit reached on tokens per minute (TPM). "
                                             "Please try again in 7.5s."}}
    html = _ajustar(profe, eppa, conv, "más corto").get_data(as_text=True)
    assert "Groq llegó a su límite por minuto" in html and "Intenta el ajuste más tarde." in html
    assert "copia el prompt" not in html.lower()
    assert PRIMERA in html and _conversacion(html) == conv  # sigue la respuesta anterior


def test_cupo_diario(app, profe, eppa, groq_guion, catalogo):  # noqa: F811
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    with app.app_context():
        ejecutar("UPDATE usuario SET limite_ia_diario = 1 WHERE id = %s", (catalogo["profe"],))
    llamadas = len(groq_guion.peticiones)
    html = _ajustar(profe, eppa, conv, "más corto").get_data(as_text=True)
    assert len(groq_guion.peticiones) == llamadas and "Llegaste al límite de 1 consulta" in html
    assert _conversacion(html) == conv


def test_revisar_tambien(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    html = profe.post(f"/eppa/{eppa}/ia/g/revisar", data={"sello_marista": "Algo"}).get_data(as_text=True)
    assert f'action="/eppa/{eppa}/ia/g/revisar/ajuste#ayuda-ia"' in html
    html = _ajustar(profe, eppa, _conversacion(html), "solo lo más importante", accion="revisar")
    assert html.status_code == 200 and 'data-ia-insertar' not in html.get_data(as_text=True)


def test_copiar_y_pegar_sin_cuadro(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"ia": "claude"}).get_data(as_text=True)
    assert 'name="ajuste"' not in html
    assert "Para ajustar la respuesta, pídelo en la conversación de Claude." in html


def test_entradas_invalidas(app, profe, eppa, groq_guion):  # noqa: F811
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    url = f"/eppa/{eppa}/ia/g/ideas/ajuste"
    base = {"conversacion": json.dumps(conv), "ajuste": "x", "ia": "groq"}
    assert profe.post(url, data={**base, "conversacion": "no es json"}).status_code == 400
    assert profe.post(url, data={**base, "conversacion": json.dumps([{"role": "system", "content": "x"}])}
                      ).status_code == 400
    assert profe.post(url, data={**base, "conversacion": "[]"}).status_code == 400
    assert profe.post(url, data={**base, "ia": "claude"}).status_code == 400  # solo con Groq
    assert profe.post(url, data={**base, "ajuste": "  "}).status_code == 400
    assert profe.post(url, data={**base, "ajuste": "x" * 501}).status_code == 400
    assert profe.post(f"/eppa/{eppa}/ia/a/ideas/ajuste", data=base).status_code == 404
    assert profe.post(f"/eppa/{eppa}/ia/g/otra/ajuste", data=base).status_code == 404


def test_codocente_no_ajusta(app, profe, eppa, groq_guion, crear_usuario):  # noqa: F811
    conv = _conversacion(_ideas(app, profe, eppa, groq_guion))
    profe.post("/auth/logout")
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, otra))
    login(profe, email="otra@colegio.cl")
    assert _ajustar(profe, eppa, conv, "más corto").status_code == 403


# --- R04: Administración → IA ------------------------------------------------------

def _form_admin(**cambios):
    datos = {"ia_proveedor_ayuda": "groq", "ia_proveedor_extraccion": "claude", "ia_proveedor_revision": "claude",
             "ia_proveedor_instrumento": "claude", "ia_limite_diario_default": "40",
             "ia_ofrecidas": ["groq", "claude", "chatgpt", "gemini"], "ia_max_ajustes": "4"}
    datos.update(cambios)
    return datos


def test_admin_configura_el_maximo(app, client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", roles=["admin"])
    login(client, email="admin@colegio.cl")
    html = client.get("/admin/ia").get_data(as_text=True)
    assert 'name="ia_max_ajustes"' in html and 'value="4"' in html
    assert problemas(html) == []
    for malo in ("-1", "11", "dos", ""):
        assert client.post("/admin/ia", data=_form_admin(ia_max_ajustes=malo)).status_code == 422
    assert client.post("/admin/ia", data=_form_admin(ia_max_ajustes="6")).status_code == 302
    with app.app_context():
        assert consultar_uno("SELECT valor FROM config WHERE clave = 'ia_max_ajustes'")["valor"] == "6"
