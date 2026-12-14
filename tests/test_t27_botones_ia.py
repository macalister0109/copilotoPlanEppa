"""T27 – Botones "Dame ideas" y "Revisa lo que escribí" por sección (C15, C16)."""
import json
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar
from app.services import ia


def _config(app, clave, valor):
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES (%s, %s) ON DUPLICATE KEY UPDATE valor = %s",
                 (clave, valor, valor))


@pytest.fixture
def groq_falso(app):
    """El adaptador falso responde con un eco del prompt: así se ve qué datos se enviaron."""
    _config(app, "ia_proveedor_ayuda", "falso")


def _version(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT version_edicion FROM eppa WHERE id = %s", (eppa,))["version_edicion"]


def _sugerencias(app):
    with app.app_context():
        return consultar("SELECT * FROM sugerencia_ia ORDER BY id")


def _pedir(client, eppa, slug="bc", accion="ideas", **datos):  # noqa: F811
    return client.post(f"/eppa/{eppa}/ia/{slug}/{accion}", data=datos)


@pytest.mark.parametrize("slug", ["bc", "h", "i", "d", "j", "v", "k", "g", "elm"])
def test_botones_en_las_secciones_de_texto(profe, eppa, slug):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/{slug}").get_data(as_text=True)
    assert f'formaction="/eppa/{eppa}/ia/{slug}/ideas"' in html
    assert f'formaction="/eppa/{eppa}/ia/{slug}/revisar"' in html
    assert "Dame ideas" in html and "Revisa lo que escribí" in html


@pytest.mark.parametrize("slug", ["a", "f", "revision"])
def test_sin_botones(profe, eppa, slug):  # noqa: F811
    assert "/ia/" not in profe.get(f"/eppa/{eppa}/{slug}").get_data(as_text=True)


def test_ideas_guarda_primero_y_responde(app, profe, eppa, groq_falso, catalogo):  # noqa: F811
    v = _version(app, eppa)
    r = _pedir(profe, eppa, titulo="Laberinto", duracion_horas="10", version_edicion=str(v))
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "[respuesta falsa]" in html  # la respuesta, en el panel
    with app.app_context():
        e = consultar_uno("SELECT titulo, duracion_horas FROM eppa WHERE id = %s", (eppa,))
    assert (e["titulo"], e["duracion_horas"]) == ("Laberinto", 10)  # lo escrito, no la IA
    assert re.search(r'id="titulo"[^>]*value="Laberinto"', html)
    (s,) = _sugerencias(app)
    assert (s["usuario_id"], s["eppa_id"], s["seccion"], s["accion"], s["proveedor"]) == (
        catalogo["profe"], eppa, "bc", "ideas", "falso")
    versiones = json.loads(s["prompt_versiones"])
    assert {"sistema_base", "marco_marista", "contexto_EMTP", "seccion_B", "seccion_C", "accion_ideas"} <= set(versiones)


def test_prompt_lleva_el_contexto_de_la_eppa(app, profe, eppa, groq_falso, catalogo):  # noqa: F811
    with app.app_context():
        oa = consultar_uno("SELECT id FROM objetivo WHERE codigo = 'OA 1'")["id"]
        ae = consultar_uno("SELECT id FROM aprendizaje_esperado WHERE codigo = '1.1'")["id"]
        ejecutar("INSERT INTO eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id) VALUES (%s, %s, %s)",
                 (eppa, oa, ae))
    profe.post(f"/eppa/{eppa}/i", data={"id-0": "", "texto-0": "Comprende algoritmos"})
    html = _pedir(profe, eppa, "h", "revisar", meta="Programar un juego", tarea_autentica="Kiosco").get_data(as_text=True)
    for esperado in ("Programación y bases de datos", "Período: 1", "3° F",
                     "Construye algoritmos y diagramas de flujo",  # texto oficial del AE elegido
                     "Comprende algoritmos", "Programar un juego", "Kiosco",
                     "=== DATOS ===", "Sección a trabajar: H · Meta de aprendizaje"):
        assert esperado in html, esperado


def test_sin_oa_elegidos_usa_los_del_periodo(app, profe, eppa, groq_falso):  # noqa: F811
    html = _pedir(profe, eppa, "h", "ideas", meta="", tarea_autentica="").get_data(as_text=True)
    assert "OA del período según el plan" in html and "Construye algoritmos" in html


def test_manual_ofrece_copiar_y_guarda_lo_pegado(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "manual")
    html = _pedir(profe, eppa, titulo="X").get_data(as_text=True)
    assert "Copiar prompt" in html and "=== INSTRUCCIONES ===" in html
    assert f'action="/eppa/{eppa}/ia/bc/ideas"' in html  # el panel guarda en la misma ruta
    assert _sugerencias(app) == []
    r = profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"respuesta": "Tres títulos: ..."},
                   headers={"Accept": "application/json"})
    assert r.get_json() == {"ok": True, "texto": "Tres títulos: ...", "errores": []}
    (s,) = _sugerencias(app)
    assert (s["proveedor"], s["respuesta"], s["seccion"], s["eppa_id"]) == ("manual", "Tres títulos: ...", "bc", eppa)


def test_pegar_sin_js_vuelve_a_la_seccion(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/ia/h/revisar", data={"respuesta": "Bien encaminada."})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/h")


def test_error_de_validacion_no_llama_a_la_ia(app, profe, eppa, groq_falso):  # noqa: F811
    r = _pedir(profe, eppa, titulo="X", duracion_horas="abc")
    assert r.status_code == 200 and "duración" in r.get_data(as_text=True)
    assert _sugerencias(app) == []


def test_limite_diario_ofrece_copiar(app, profe, eppa, groq_falso):  # noqa: F811
    _config(app, "ia_limite_diario_default", "0")
    html = _pedir(profe, eppa, titulo="X").get_data(as_text=True)
    assert "Llegaste al límite" in html and "Copiar prompt" in html


def test_falta_plantilla(app, profe, eppa, groq_falso):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE prompt_plantilla SET activa = FALSE WHERE clave = 'accion_ideas'")
    r = _pedir(profe, eppa, titulo="X")
    assert r.status_code == 200 and "Falta la plantilla activa" in r.get_data(as_text=True)


def test_conflicto_no_llama(app, profe, eppa, groq_falso):  # noqa: F811
    v = _version(app, eppa)
    with app.app_context():
        ejecutar("UPDATE eppa SET version_edicion = version_edicion + 1 WHERE id = %s", (eppa,))
    assert _pedir(profe, eppa, titulo="X", version_edicion=str(v)).status_code == 409
    assert _sugerencias(app) == []


@pytest.mark.parametrize("ruta", ["a/ideas", "f/ideas", "revision/ideas", "zz/ideas", "bc/otra"])
def test_rutas_invalidas(profe, eppa, ruta):  # noqa: F811
    assert profe.post(f"/eppa/{eppa}/ia/{ruta}", data={}).status_code == 404


def test_solo_el_responsable(app, client, eppa, crear_usuario, groq_falso):  # noqa: F811
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')", (eppa, ana))
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    assert _pedir(client, eppa, titulo="X").status_code == 403
    assert "/ia/" not in client.get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    client.post("/auth/logout")
    login(client, email="otra@colegio.cl")
    assert _pedir(client, eppa, titulo="X").status_code == 404
    assert _sugerencias(app) == []


def test_cerrada(app, profe, eppa, groq_falso):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    assert _pedir(profe, eppa, titulo="X").status_code == 409


def test_armar_acepta_secciones_combinadas(app, semillas):  # noqa: F811
    from app.services import prompts
    with app.app_context():
        texto, versiones = prompts.armar("ideas", seccion="ELM", tipo="EMTP", datos={"x": "y"})
    assert {"seccion_E", "seccion_L", "seccion_M"} <= set(versiones)
    assert "Sección E" in texto and "Sección M" in texto
    with pytest.raises(ValueError):
        with app.app_context():
            prompts.armar("ideas", seccion="BZ", tipo="EMTP")
    assert ia.ACCIONES["ideas"] == "ia_proveedor_ayuda"
