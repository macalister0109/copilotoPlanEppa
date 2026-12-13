"""T25 – Secciones I, J y K enlazadas: metas parciales, actividades y evaluaciones (C12)."""
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar


def _metas(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar("SELECT id, orden, texto FROM eppa_meta_parcial WHERE eppa_id = %s ORDER BY orden",
                         (eppa,))


def _actividades(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar("SELECT id, orden, meta_parcial_id, descripcion, horas FROM eppa_actividad "
                         "WHERE eppa_id = %s ORDER BY orden", (eppa,))


def _evaluaciones(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar("SELECT id, actividad_id, proposito, instrumento, que_evalua FROM eppa_evaluacion "
                         "WHERE eppa_id = %s ORDER BY id", (eppa,))


def _filas(prefijo_campos):
    """{'id-0': '', 'texto-0': 'a', ...} desde [{'id': '', 'texto': 'a'}, ...]."""
    datos = {}
    for i, fila in enumerate(prefijo_campos):
        for k, v in fila.items():
            datos[f"{k}-{i}"] = v
    return datos


def _guardar_metas(profe, eppa, textos, **extra):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/i", data={**_filas([{"id": "", "texto": t} for t in textos]), **extra})


def test_metas_parciales(app, profe, eppa):  # noqa: F811
    r = _guardar_metas(profe, eppa, ["Comprende algoritmos", "", "Programa condicionales"])
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/i")
    metas = _metas(app, eppa)
    assert [(m["orden"], m["texto"]) for m in metas] == [(1, "Comprende algoritmos"), (2, "Programa condicionales")]
    with app.app_context():
        e = consultar_uno("SELECT seccion_actual, version_edicion FROM eppa WHERE id = %s", (eppa,))
    assert (e["seccion_actual"], e["version_edicion"]) == ("I", 2)
    html = profe.get(f"/eppa/{eppa}/i").get_data(as_text=True)
    assert "Programa condicionales" in html and f'name="id-1" value="{metas[1]["id"]}"' in html


def test_editar_conserva_ids(app, profe, eppa):  # noqa: F811
    _guardar_metas(profe, eppa, ["Uno", "Dos"])
    uno, dos = _metas(app, eppa)
    profe.post(f"/eppa/{eppa}/i", data=_filas([{"id": str(dos["id"]), "texto": "Dos editada"},
                                               {"id": str(uno["id"]), "texto": "Uno"}]))
    assert [(m["id"], m["orden"], m["texto"]) for m in _metas(app, eppa)] == [
        (dos["id"], 1, "Dos editada"), (uno["id"], 2, "Uno")]


def test_agregar_guarda_y_ofrece_fila_vacia(app, profe, eppa):  # noqa: F811
    r = _guardar_metas(profe, eppa, ["Uno"], accion="agregar")
    assert r.status_code == 302
    assert len(_metas(app, eppa)) == 1
    html = profe.get(r.headers["Location"]).get_data(as_text=True)
    assert 'name="texto-1"' in html  # fila nueva vacía


def test_borrar_fila(app, profe, eppa):  # noqa: F811
    _guardar_metas(profe, eppa, ["Uno", "Dos", "Tres"])
    metas = _metas(app, eppa)
    datos = _filas([{"id": str(m["id"]), "texto": m["texto"]} for m in metas])
    profe.post(f"/eppa/{eppa}/i", data={**datos, "accion": "borrar:1"})
    assert [(m["orden"], m["texto"]) for m in _metas(app, eppa)] == [(1, "Uno"), (2, "Tres")]


def test_fila_existente_vaciada_se_borra(app, profe, eppa):  # noqa: F811
    _guardar_metas(profe, eppa, ["Uno", "Dos"])
    uno, dos = _metas(app, eppa)
    profe.post(f"/eppa/{eppa}/i", data=_filas([{"id": str(uno["id"]), "texto": "Uno"},
                                               {"id": str(dos["id"]), "texto": "  "}]))
    assert [m["texto"] for m in _metas(app, eppa)] == ["Uno"]


def test_id_ajeno_no_se_acepta(app, profe, eppa, catalogo, plan):  # noqa: F811
    profe.post(f"/eppa/nueva?plan={plan}", data={"periodo": "2", "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        otra = consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]
    _guardar_metas(profe, otra, ["De la otra EPPA"])
    ajena = _metas(app, otra)[0]["id"]
    r = profe.post(f"/eppa/{eppa}/i", data=_filas([{"id": str(ajena), "texto": "Robada"}]))
    assert r.status_code == 400
    assert _metas(app, otra)[0]["texto"] == "De la otra EPPA"
    assert profe.post(f"/eppa/{eppa}/i", data={"id-0": "abc", "texto-0": "x"}).status_code == 400


def test_actividades_enlazadas_a_metas(app, profe, eppa):  # noqa: F811
    _guardar_metas(profe, eppa, ["Comprende", "Aplica"])
    m1, m2 = _metas(app, eppa)
    html = profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)
    assert "Meta 2: Aplica" in html
    r = profe.post(f"/eppa/{eppa}/j", data=_filas([
        {"id": "", "descripcion": "Juego de algoritmos", "meta": str(m1["id"]), "horas": "2"},
        {"id": "", "descripcion": "Programa el kiosco", "meta": str(m2["id"]), "horas": "4"}]))
    assert r.status_code == 302
    acts = _actividades(app, eppa)
    assert [(a["descripcion"], a["meta_parcial_id"], a["horas"]) for a in acts] == [
        ("Juego de algoritmos", m1["id"], 2), ("Programa el kiosco", m2["id"], 4)]
    html = profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)
    assert re.search(rf'<option value="{m2["id"]}" selected', html)
    assert "Suman 6 h" in html


def test_horas_contra_duracion(app, profe, eppa):  # noqa: F811
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": "8"})
    profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": "A", "meta": "", "horas": "6"}]))
    assert "Suman 6 h de las 8 h" in profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)


@pytest.mark.parametrize("fila, mensaje", [
    ({"descripcion": "A", "meta": "", "horas": "0"}, "Actividad 1: revisa las horas"),
    ({"descripcion": "A", "meta": "", "horas": "x"}, "Actividad 1: revisa las horas"),
    ({"descripcion": "", "meta": "", "horas": "3"}, "Actividad 1: describe la actividad"),
])
def test_validaciones_actividad(app, profe, eppa, fila, mensaje):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", **fila}]))
    assert r.status_code == 200 and mensaje in r.get_data(as_text=True)
    assert _actividades(app, eppa) == []


def test_meta_ajena_no_se_acepta(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": "A", "meta": "999999", "horas": ""}]))
    assert r.status_code == 400


def test_borrar_meta_deja_actividad_sin_meta(app, profe, eppa):  # noqa: F811
    _guardar_metas(profe, eppa, ["Uno"])
    (m,) = _metas(app, eppa)
    profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": "A", "meta": str(m["id"]), "horas": ""}]))
    profe.post(f"/eppa/{eppa}/i", data={"id-0": str(m["id"]), "texto-0": "Uno", "accion": "borrar:0"})
    assert _actividades(app, eppa)[0]["meta_parcial_id"] is None
    assert "sin meta parcial" in profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)


def test_evaluaciones(app, profe, eppa):  # noqa: F811
    profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": "Juego", "meta": "", "horas": ""}]))
    (a,) = _actividades(app, eppa)
    html = profe.get(f"/eppa/{eppa}/k").get_data(as_text=True)
    assert "Rúbrica" in html and "Formativa" in html and "Actividad 1: Juego" in html
    r = profe.post(f"/eppa/{eppa}/k", data=_filas([
        {"id": "", "proposito": "formativa", "instrumento": "Rúbrica", "actividad": str(a["id"]),
         "que_evalua": "Diagramas de flujo"}]))
    assert r.status_code == 302
    (ev,) = _evaluaciones(app, eppa)
    assert (ev["actividad_id"], ev["proposito"], ev["instrumento"], ev["que_evalua"]) == (
        a["id"], "formativa", "Rúbrica", "Diagramas de flujo")


@pytest.mark.parametrize("fila, codigo, mensaje", [
    ({"proposito": "", "instrumento": "Rúbrica"}, 200, "Evaluación 1: elige el propósito"),
    ({"proposito": "formativa", "instrumento": ""}, 200, "Evaluación 1: elige el instrumento"),
    ({"proposito": "otra", "instrumento": "Rúbrica"}, 400, ""),
    ({"proposito": "formativa", "instrumento": "Inventado"}, 400, ""),
])
def test_validaciones_evaluacion(app, profe, eppa, fila, codigo, mensaje):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/k", data=_filas([{"id": "", "actividad": "", "que_evalua": "x", **fila}]))
    assert r.status_code == codigo and mensaje in r.get_data(as_text=True)
    assert _evaluaciones(app, eppa) == []


def test_fila_k_vacia_se_ignora(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/k", data=_filas([{"id": "", "proposito": "", "instrumento": "",
                                                       "actividad": "", "que_evalua": ""}]))
    assert r.status_code == 302 and _evaluaciones(app, eppa) == []


def test_seguir_y_completa(app, profe, eppa):  # noqa: F811
    r = _guardar_metas(profe, eppa, ["Uno"], seguir="1")
    assert r.headers["Location"].endswith(f"/eppa/{eppa}/d")
    html = profe.get(f"/eppa/{eppa}/a").get_data(as_text=True)
    assert re.search(rf'href="/eppa/{eppa}/i"[^>]*class="paso[^"]*completa', html)


def test_cerrada_y_no_docente(app, client, eppa, crear_usuario):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    assert _guardar_metas(client, eppa, ["Uno"]).status_code == 409
    client.post("/auth/logout")
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    assert _guardar_metas(client, eppa, ["Uno"]).status_code == 404
    assert _metas(app, eppa) == []
