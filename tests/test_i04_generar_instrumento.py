"""Instrumentos · I04 – Desde cada evaluación de K: elegir el tipo, generar con IA (manual o Groq) y guardar."""
import json

import pytest
from conftest import login
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_i03_esquemas_instrumentos import PRUEBA, RUBRICA
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar


@pytest.fixture
def evaluacion(app, eppa):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET meta = 'Diseñar un algoritmo de turnos para Gesta', "
                 "tarea_autentica = 'Algoritmo de turnos equitativo', "
                 "acuerdo_alcance = 'Esta unidad no incluye bases de datos.' WHERE id = %s", (eppa,))
        act = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, descripcion) "
                       "VALUES (%s, 1, 'Diagrama de flujo de la asignación')", (eppa,))
        return ejecutar("INSERT INTO eppa_evaluacion (eppa_id, actividad_id, proposito, instrumento, que_evalua) "
                        "VALUES (%s, %s, 'sumativa', 'Rúbrica', 'Funcionalidad y equidad del algoritmo')",
                        (eppa, act))


def _url(eppa, evaluacion, resto=""):  # noqa: F811
    return f"/eppa/{eppa}/k/{evaluacion}/instrumento{resto}"


def _guardado(app, evaluacion):
    with app.app_context():
        return consultar_uno("SELECT * FROM eppa_instrumento WHERE evaluacion_id = %s", (evaluacion,))


def _pegar(profe, eppa, evaluacion, tipo, datos):  # noqa: F811
    texto = datos if isinstance(datos, str) else "```json\n" + json.dumps(datos, ensure_ascii=False) + "\n```"
    return profe.post(_url(eppa, evaluacion, f"/respuesta?tipo={tipo}"), data={"respuesta": texto},
                      headers={"Accept": "application/json"})


def test_k_ofrece_crear_y_luego_ver(app, profe, eppa, evaluacion):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/k").get_data(as_text=True)
    assert f'href="{_url(eppa, evaluacion)}"' in html and "Crear instrumento" in html
    _pegar(profe, eppa, evaluacion, "rubrica", RUBRICA)
    assert "Ver instrumento" in profe.get(f"/eppa/{eppa}/k").get_data(as_text=True)


def test_tipo_sugerido_segun_k(profe, eppa, evaluacion):  # noqa: F811
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert '<option value="rubrica" selected>' in html and "Prueba escrita" in html


def test_prompt_manual_con_la_eppa(profe, eppa, evaluacion):  # noqa: F811
    r = profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "prueba"})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for esperado in ("Copiar prompt", "Evaluación a instrumentar", "Funcionalidad y equidad del algoritmo",
                     "Diagrama de flujo de la asignación", "Sumativa", "Diseñar un algoritmo de turnos para Gesta",
                     "Algoritmo de turnos equitativo", "Esta unidad no incluye bases de datos.",
                     "Prueba escrita: entre 10 y 20 ítems", "&#34;respuestas&#34;", "____"):
        assert esperado in html, esperado
    assert f'action="{_url(eppa, evaluacion, "/respuesta?tipo=prueba")}"' in html


def test_pegar_json_valido_guarda(app, profe, eppa, evaluacion):  # noqa: F811
    r = _pegar(profe, eppa, evaluacion, "prueba", PRUEBA)
    datos = r.get_json()
    assert datos["ok"] and datos["redirigir"].endswith(_url(eppa, evaluacion))
    fila = _guardado(app, evaluacion)
    assert (fila["tipo"], fila["titulo"], fila["exigencia"]) == ("prueba", "Prueba", 60)
    assert json.loads(fila["contenido"])["items"][2]["respuestas"] == ["pasos", "ordenados"]


def test_pegar_cloze_sin_espacios_no_guarda(app, profe, eppa, evaluacion):  # noqa: F811
    malo = json.loads(json.dumps(PRUEBA))
    malo["items"][2]["enunciado"] = "Un algoritmo es un conjunto de pasos ordenados."
    datos = _pegar(profe, eppa, evaluacion, "prueba", malo).get_json()
    assert not datos["ok"] and any("____" in e for e in datos["errores"])
    assert _guardado(app, evaluacion) is None


def test_volver_a_generar_reemplaza_y_conserva_la_exigencia(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "prueba", PRUEBA)
    with app.app_context():
        ejecutar("UPDATE eppa_instrumento SET exigencia = 70 WHERE evaluacion_id = %s", (evaluacion,))
    _pegar(profe, eppa, evaluacion, "rubrica", RUBRICA)
    fila = _guardado(app, evaluacion)
    assert (fila["tipo"], fila["exigencia"]) == ("rubrica", 70)


def test_con_groq_genera_y_guarda_en_un_paso(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    malo = json.loads(json.dumps(PRUEBA))
    malo["items"][2]["respuestas"] = ["pasos"]
    groq_guion.respuestas = [json.dumps(malo), json.dumps(PRUEBA)]
    r = profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "prueba"})
    # R01: la recarga lleva ?sugerencia=<id> para mostrar lo enviado.
    assert r.status_code == 302 and r.headers["Location"].split("?")[0].endswith(_url(eppa, evaluacion))
    assert len(groq_guion.peticiones) == 2  # el cloze sin calzar se reintenta una vez
    assert groq_guion.peticiones[0]["response_format"]["type"] == "json_schema"
    assert _guardado(app, evaluacion)["tipo"] == "prueba"


def test_tipo_invalido(profe, eppa, evaluacion):  # noqa: F811
    assert profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "otro"}).status_code == 400


def test_evaluacion_de_otra_eppa_es_404(app, profe, eppa, evaluacion):  # noqa: F811
    with app.app_context():
        otra = ejecutar("INSERT INTO eppa_evaluacion (eppa_id, proposito, instrumento) "
                        "SELECT id, 'formativa', 'Rúbrica' FROM eppa WHERE id <> %s LIMIT 1", (eppa,))
    assert profe.get(f"/eppa/{eppa}/k/{evaluacion + 999}/instrumento").status_code == 404
    assert otra in (0, None) or profe.get(f"/eppa/{eppa}/k/{otra}/instrumento").status_code == 404


def test_codocente_ve_pero_no_genera(app, client, eppa, evaluacion, crear_usuario):  # noqa: F811
    client.post("/auth/logout")
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, otra))
    login(client, email="otra@colegio.cl")
    assert client.get(_url(eppa, evaluacion)).status_code == 200
    assert client.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "rubrica"}).status_code == 403
    assert _pegar(client, eppa, evaluacion, "rubrica", RUBRICA).status_code == 403


def test_eppa_cerrada_no_genera(app, profe, eppa, evaluacion):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    assert profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "rubrica"}).status_code == 403


@pytest.mark.parametrize("tipo, datos", [("rubrica", RUBRICA), ("prueba", PRUEBA)])
def test_pagina_accesible_con_y_sin_instrumento(profe, eppa, evaluacion, tipo, datos):  # noqa: F811
    from test_t35_accesibilidad import problemas
    assert problemas(profe.get(_url(eppa, evaluacion)).get_data(as_text=True)) == []
    assert problemas(profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": tipo}).get_data(as_text=True)) == []
    _pegar(profe, eppa, evaluacion, tipo, datos)
    assert problemas(profe.get(_url(eppa, evaluacion)).get_data(as_text=True)) == []
