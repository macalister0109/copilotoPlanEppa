"""T26 – Autoguardado y conflicto entre codocentes (C13, C14c)."""
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar


def _fila(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT * FROM eppa WHERE id = %s", (eppa,))


def _version(app, eppa):  # noqa: F811
    return _fila(app, eppa)["version_edicion"]


@pytest.fixture
def ana(app, eppa, crear_usuario):  # noqa: F811
    """Otro docente que aparece como autor de la última versión (simulado por SQL: desde T22b
    los codocentes no editan, pero el aviso nombra a quien haya guardado)."""
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana Pérez", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, ana))
    return ana


def _ana_guarda(app, eppa, ana, titulo="De Ana"):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET titulo = %s, actualizado_por = %s, version_edicion = version_edicion + 1 "
                 "WHERE id = %s", (titulo, ana, eppa))


def test_formulario_lleva_la_version(app, profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    assert f'name="version_edicion" value="{_version(app, eppa)}"' in html
    assert 'data-autoguardado="/eppa/%d/autoguardar"' % eppa in html
    assert "js/autoguardado.js" in html


def test_guardar_con_version_actual(app, profe, eppa):  # noqa: F811
    v = _version(app, eppa)
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "Mío", "version_edicion": str(v)})
    assert r.status_code == 302 and _version(app, eppa) == v + 1


def test_conflicto_no_sobrescribe(app, profe, eppa, ana):  # noqa: F811
    v = _version(app, eppa)
    _ana_guarda(app, eppa, ana)
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "Mío", "version_edicion": str(v)})
    assert r.status_code == 409
    html = r.get_data(as_text=True)
    assert "Ana Pérez" in html and "sobrescrib" in html and "Recargar" in html
    assert 'value="Mío"' in html  # conserva lo que escribí
    assert f'name="version_edicion" value="{v + 1}"' in html  # guardar de nuevo = sobrescribir
    assert _fila(app, eppa)["titulo"] == "De Ana"
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "Mío", "version_edicion": str(v + 1)})
    assert r.status_code == 302 and _fila(app, eppa)["titulo"] == "Mío"


def test_conflicto_en_f_y_en_listas(app, profe, eppa, ana):  # noqa: F811
    v = _version(app, eppa)
    _ana_guarda(app, eppa, ana)
    r = profe.post(f"/eppa/{eppa}/f", data={"contenido_declarativo": "Mío", "version_edicion": str(v)})
    assert r.status_code == 409 and _fila(app, eppa)["contenido_declarativo"] is None
    r = profe.post(f"/eppa/{eppa}/i", data={"id-0": "", "texto-0": "Mía", "version_edicion": str(v)})
    assert r.status_code == 409 and "Mía" in r.get_data(as_text=True)
    with app.app_context():
        assert consultar("SELECT id FROM eppa_meta_parcial WHERE eppa_id = %s", (eppa,)) == []


def test_autoguardar(app, profe, eppa):  # noqa: F811
    v = _version(app, eppa)
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={
        "seccion": "h", "meta": "Meta autoguardada", "tarea_autentica": "", "version_edicion": str(v)})
    assert r.status_code == 200
    assert r.get_json() == {"ok": True, "version": v + 1}
    fila = _fila(app, eppa)
    assert (fila["meta"], fila["seccion_actual"]) == ("Meta autoguardada", "H")


def test_autoguardar_conflicto(app, profe, eppa, ana):  # noqa: F811
    v = _version(app, eppa)
    _ana_guarda(app, eppa, ana)
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "Mío",
                                                       "version_edicion": str(v)})
    assert r.status_code == 409
    j = r.get_json()
    assert j["conflicto"] is True and j["version"] == v + 1 and "Ana Pérez" in j["mensaje"]
    assert _fila(app, eppa)["titulo"] == "De Ana"


def test_autoguardar_mismo_usuario_en_otra_pestana(app, profe, eppa):  # noqa: F811
    v = _version(app, eppa)
    profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "Pestaña 1", "version_edicion": str(v)})
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "Pestaña 2",
                                                       "version_edicion": str(v)})
    assert r.status_code == 409 and "otra pestaña" in r.get_json()["mensaje"]


def test_autoguardar_errores(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "X", "duracion_horas": "abc",
                                                       "version_edicion": str(_version(app, eppa))})
    assert r.status_code == 422
    assert "duración" in r.get_json()["errores"][0]


def test_autoguardar_listas_devuelve_ids(app, profe, eppa):  # noqa: F811
    v = _version(app, eppa)
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={
        "seccion": "i", "id-0": "", "texto-0": "Uno", "id-1": "", "texto-1": "", "id-2": "", "texto-2": "Tres",
        "version_edicion": str(v)})
    j = r.get_json()
    with app.app_context():
        metas = consultar("SELECT id, texto FROM eppa_meta_parcial WHERE eppa_id = %s ORDER BY orden", (eppa,))
    assert j["ids"] == {"0": metas[0]["id"], "1": "", "2": metas[1]["id"]}
    # el siguiente autoguardado usa los ids: no duplica
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={
        "seccion": "i", "id-0": str(metas[0]["id"]), "texto-0": "Uno editada", "id-2": str(metas[1]["id"]),
        "texto-2": "Tres", "version_edicion": str(j["version"])})
    assert r.status_code == 200
    with app.app_context():
        assert [m["texto"] for m in consultar("SELECT texto FROM eppa_meta_parcial WHERE eppa_id = %s "
                                              "ORDER BY orden", (eppa,))] == ["Uno editada", "Tres"]


def test_autoguardar_f(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "f", "contenido_declarativo": "Algoritmos",
                                                       "version_edicion": str(_version(app, eppa))})
    assert r.status_code == 200 and _fila(app, eppa)["contenido_declarativo"] == "Algoritmos"


@pytest.mark.parametrize("seccion, codigo", [("a", 404), ("revision", 404), ("zz", 404), ("", 404)])
def test_autoguardar_secciones_sin_formulario(profe, eppa, seccion, codigo):  # noqa: F811
    assert profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": seccion}).status_code == codigo


def test_autoguardar_cerrada_y_ajena(app, client, eppa, crear_usuario):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    r = client.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "X"})
    assert r.status_code == 409 and r.get_json()["cerrada"] is True
    client.post("/auth/logout")
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    assert client.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "bc", "titulo": "X"}).status_code == 404


def test_autoguardar_opcion_invalida(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/autoguardar", data={"seccion": "d", "estrategias_sel": ["Inventada"]})
    assert r.status_code == 400


def test_js_no_usa_innerhtml():
    with open("app/static/js/autoguardado.js", encoding="utf-8") as f:
        js = f.read()
    assert "innerHTML" not in js
    assert re.search(r"5000", js)  # debounce de 5 s
    assert "X-CSRFToken" in js
