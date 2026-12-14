"""T30 – Revisión de alineación con IA (C17, C19): prompt para Claude y JSON pegado."""
import json

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def rubrica(app, semillas, eppa):  # noqa: F811
    """Ítems H1 y J1 (y uno inactivo). H y J tienen contenido: lo vacío no se puntúa (correcciones IA, T04)."""
    with app.app_context():
        ejecutar("UPDATE eppa SET meta = 'Programar un juego' WHERE id = %s", (eppa,))
        ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, descripcion) VALUES (%s, 1, 'Prototipo')", (eppa,))
        return {
            "H1": ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max) "
                           "VALUES (2026, 'H1', 'La meta declara la tarea auténtica', 2)"),
            "J1": ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max) "
                           "VALUES (2026, 'J1', 'Cada actividad apoya una meta parcial', 3)"),
            "viejo": ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max, activa) "
                              "VALUES (2025, 'H1', 'Ítem antiguo', 2, FALSE)"),
        }


def _respuesta(rubrica, **cambios):
    datos = {
        "resumen": "La EPPA está bien encaminada.",
        "eslabones": [
            {"eslabon": "OA → meta", "estado": "ok", "comentario": "La meta apunta al OA 1.", "pregunta": None},
            {"eslabon": "Actividades → evaluaciones", "estado": "ajustar",
             "comentario": "La actividad 2 no se evalúa.", "pregunta": "¿Cómo sabrás si la lograron?"},
        ],
        "items": [
            {"item_id": rubrica["H1"], "puntaje": 1, "comentario": "Clara."},
            {"item_id": rubrica["J1"], "puntaje": 5, "comentario": "Falta enlazar una actividad."},
        ],
    }
    datos.update(cambios)
    return "Aquí va mi revisión:\n```json\n" + json.dumps(datos, ensure_ascii=False) + "\n```"


def _fila(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT revision_json, revision_puntaje, revision_en, version_edicion "
                             "FROM eppa WHERE id = %s", (eppa,))


def _pegar(client, eppa, texto, json_=True):  # noqa: F811
    return client.post(f"/eppa/{eppa}/revision", data={"respuesta": texto},
                       headers={"Accept": "application/json"} if json_ else {})


def test_pagina_ofrece_revisar(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert f'action="/eppa/{eppa}/revision#ayuda-ia"' in html and "Armar prompt de revisión" in html


def test_prompt_para_copiar(app, profe, eppa, rubrica):  # noqa: F811
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Programar un juego", "tarea_autentica": "Kiosco"})
    r = profe.post(f"/eppa/{eppa}/revision", data={})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for esperado in ("Copiar prompt", "Tarea: revisión de alineación", "Programar un juego",
                     f"[{rubrica['H1']}] H1: La meta declara la tarea auténtica (máx. 2 pts)",
                     "Chequeos automáticos", "Falta completar", "&#34;eslabones&#34;"):
        assert esperado in html, esperado
    assert "Ítem antiguo" not in html
    assert f'action="/eppa/{eppa}/revision"' in html  # el panel pega en la misma ruta


def test_pegar_guarda_la_revision(app, profe, eppa, rubrica):  # noqa: F811
    antes = _fila(app, eppa)["version_edicion"]
    r = _pegar(profe, eppa, _respuesta(rubrica))
    j = r.get_json()
    assert j["ok"] is True and "4 de 5" in j["texto"]
    fila = _fila(app, eppa)
    assert float(fila["revision_puntaje"]) == 4.0  # 1 + 3 (5 se ajusta al máximo del ítem)
    assert fila["revision_en"] is not None
    assert fila["version_edicion"] == antes  # revisar no edita la EPPA
    guardada = json.loads(fila["revision_json"])
    assert [i["puntaje"] for i in guardada["items"]] == [1, 3]
    assert guardada["items"][1]["descripcion"] == "Cada actividad apoya una meta parcial"
    with app.app_context():
        s = consultar_uno("SELECT accion, seccion, eppa_id, proveedor FROM sugerencia_ia")
    assert (s["accion"], s["seccion"], s["eppa_id"], s["proveedor"]) == ("alineacion", "revision", eppa, "manual")


def test_pagina_muestra_la_ultima_revision(app, profe, eppa, rubrica):  # noqa: F811
    _pegar(profe, eppa, _respuesta(rubrica))
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    for esperado in ("La EPPA está bien encaminada.", "OA → meta", "¿Cómo sabrás si la lograron?",
                     "La meta declara la tarea auténtica", "4 de 5 pts", "Puntaje sugerido"):
        assert esperado in html, esperado
    assert f'href="/eppa/{eppa}/revision"' in html


def test_pegar_sin_js_redirige(app, profe, eppa, rubrica):  # noqa: F811
    r = _pegar(profe, eppa, _respuesta(rubrica), json_=False)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/revision")


@pytest.mark.parametrize("texto, error", [
    ("no es json", "JSON"),
    ('{"eslabones": []}', "items"),
    ("ITEM_AJENO", "no es un ítem del autochequeo"),
])
def test_respuesta_invalida_no_se_guarda(app, profe, eppa, rubrica, texto, error):  # noqa: F811
    if texto == "ITEM_AJENO":
        texto = _respuesta(rubrica, items=[{"item_id": rubrica["viejo"], "puntaje": 1}])
    j = _pegar(profe, eppa, texto).get_json()
    assert j["ok"] is False and error in " ".join(j["errores"])
    assert _fila(app, eppa)["revision_en"] is None


def test_codigos_inventados(app, profe, eppa, rubrica):  # noqa: F811
    texto = _respuesta(rubrica, eslabones=[{"eslabon": "OA → meta", "estado": "ajustar",
                                            "comentario": "Falta el OA 7 y el AE 9.9; el OA 1 está bien."}])
    assert _pegar(profe, eppa, texto).get_json()["ok"]
    guardada = json.loads(_fila(app, eppa)["revision_json"])
    assert guardada["codigos_desconocidos"] == ["OA 7", "AE 9.9"]
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "OA 7" in html and "no existen en el programa" in html


def test_codocente_revisa(app, client, eppa, rubrica, crear_usuario):  # noqa: F811
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'pie')", (eppa, ana))
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    assert client.post(f"/eppa/{eppa}/revision", data={}).status_code == 200
    assert _pegar(client, eppa, _respuesta(rubrica)).get_json()["ok"]
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    client.post("/auth/logout")
    login(client, email="otra@colegio.cl")
    assert client.post(f"/eppa/{eppa}/revision", data={}).status_code == 404


def test_privacidad_antes_del_prompt(app, profe, eppa, rubrica):  # noqa: F811
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Que la alumna Sofía programe", "tarea_autentica": "x"})
    html = profe.post(f"/eppa/{eppa}/revision", data={}).get_data(as_text=True)
    assert "aviso-privacidad" in html and "Sofía" in html and "Copiar prompt" not in html
    html = profe.post(f"/eppa/{eppa}/revision", data={"confirmar_privacidad": "1"}).get_data(as_text=True)
    assert "Copiar prompt" in html


def test_revision_completa_el_paso(app, profe, eppa, rubrica):  # noqa: F811
    _pegar(profe, eppa, _respuesta(rubrica))
    html = profe.get(f"/eppa/{eppa}/a").get_data(as_text=True)
    assert f'href="/eppa/{eppa}/revision" class="paso completa"' in html


def test_proveedor_automatico_invalido_muestra_errores(app, profe, eppa, rubrica):  # noqa: F811
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES ('ia_proveedor_revision', 'falso')")
    html = profe.post(f"/eppa/{eppa}/revision", data={}).get_data(as_text=True)
    assert "no tiene el formato esperado" in html
    assert _fila(app, eppa)["revision_en"] is None
    with app.app_context():
        assert len(consultar("SELECT id FROM sugerencia_ia")) == 1
