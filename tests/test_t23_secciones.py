"""T23 – Navegación entre secciones y secciones de texto de la EPPA (C12)."""
import json
import re

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.migraciones import CARPETA, _sentencias

ORDEN = ["a", "f", "bc", "h", "i", "d", "j", "k", "g", "elm", "revision"]


@pytest.fixture
def semillas(app, bd):
    """Chips (catalogo_opcion) y guía marista de la migración 008."""
    with app.app_context():
        for s in _sentencias((CARPETA / "008_prompts_y_catalogos_ia.sql").read_text(encoding="utf-8")):
            if s.startswith("INSERT"):
                ejecutar(s)


@pytest.fixture
def eppa(app, profe, catalogo, plan, semillas):  # noqa: F811
    profe.post(f"/eppa/nueva?plan={plan}", data={
        "periodo": "1", "numero": "3", "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        return consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]


def _fila(app, eppa_id):
    with app.app_context():
        return consultar_uno("SELECT * FROM eppa WHERE id = %s", (eppa_id,))


def test_eppa_abre_en_la_seccion_actual(profe, eppa):
    r = profe.get(f"/eppa/{eppa}")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/a")


def test_barra_de_progreso_en_orden(profe, eppa):
    html = profe.get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    enlaces = re.findall(rf'href="/eppa/{eppa}/([a-z]+)"[^>]*class="paso', html)
    assert enlaces == ORDEN
    assert 'aria-current="step"' in html
    actual = re.search(r'<a [^>]*aria-current="step"[^>]*>', html).group(0)
    assert f"/eppa/{eppa}/bc" in actual


@pytest.mark.parametrize("seccion", ORDEN)
def test_todas_las_secciones_abren(profe, eppa, seccion):
    assert profe.get(f"/eppa/{eppa}/{seccion}").status_code == 200


def test_seccion_inexistente(profe, eppa):
    assert profe.get(f"/eppa/{eppa}/z").status_code == 404
    assert profe.post(f"/eppa/{eppa}/z", data={}).status_code == 404


def test_no_docente_no_ve_ni_guarda(app, client, eppa, crear_usuario):
    client.post("/auth/logout")
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    assert client.get(f"/eppa/{eppa}/bc").status_code == 404
    assert client.post(f"/eppa/{eppa}/bc", data={"titulo": "Intruso"}).status_code == 404
    assert _fila(app, eppa)["titulo"] is None


def test_codocente_no_edita(app, client, eppa, crear_usuario):
    client.post("/auth/logout")
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, otra))
    login(client, email="otra@colegio.cl")
    assert client.get(f"/eppa/{eppa}/bc").status_code == 200
    assert client.post(f"/eppa/{eppa}/bc", data={"titulo": "Laberinto", "duracion_horas": "6"}).status_code == 403
    assert _fila(app, eppa)["titulo"] is None


def test_guarda_titulo_y_duracion(app, profe, eppa):
    antes = _fila(app, eppa)["version_edicion"]
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "  Resuelve el laberinto ", "duracion_horas": "12"})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/bc")
    fila = _fila(app, eppa)
    assert (fila["titulo"], fila["duracion_horas"]) == ("Resuelve el laberinto", 12)
    assert fila["version_edicion"] == antes + 1
    assert fila["seccion_actual"] == "B"
    assert "Resuelve el laberinto" in profe.get(f"/eppa/{eppa}/bc").get_data(as_text=True)


def test_guardar_y_seguir_va_a_la_siguiente(profe, eppa):
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": "", "seguir": "1"})
    assert r.headers["Location"].endswith(f"/eppa/{eppa}/h")
    r = profe.post(f"/eppa/{eppa}/g", data={"seguir": "1"})
    assert r.headers["Location"].endswith(f"/eppa/{eppa}/elm")


def test_vaciar_un_campo_guarda_null(app, profe, eppa):
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Algo", "tarea_autentica": "Otra"})
    profe.post(f"/eppa/{eppa}/h", data={"meta": "   ", "tarea_autentica": "Otra"})
    assert _fila(app, eppa)["meta"] is None


@pytest.mark.parametrize("datos, mensaje", [
    ({"titulo": "x" * 201}, "título"),
    ({"duracion_horas": "abc"}, "duración"),
    ({"duracion_horas": "0"}, "duración"),
    ({"duracion_horas": "500"}, "duración"),
])
def test_validaciones_bc(app, profe, eppa, datos, mensaje):
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "Bien", **datos})
    assert r.status_code == 200
    assert mensaje in r.get_data(as_text=True)
    assert _fila(app, eppa)["titulo"] is None


def test_texto_demasiado_largo(app, profe, eppa):
    r = profe.post(f"/eppa/{eppa}/h", data={"meta": "x" * 10001, "tarea_autentica": ""})
    assert r.status_code == 200 and "muy largo" in r.get_data(as_text=True)


def test_guarda_meta_y_cierre(app, profe, eppa):
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Programar un juego", "tarea_autentica": "Kiosco del colegio"})
    profe.post(f"/eppa/{eppa}/elm", data={"descripcion": "Resumen", "materiales": "PC, proyector",
                                          "anexos": "https://ejemplo.cl/guia"})
    fila = _fila(app, eppa)
    assert (fila["meta"], fila["tarea_autentica"]) == ("Programar un juego", "Kiosco del colegio")
    assert (fila["descripcion"], fila["materiales"], fila["anexos"]) == (
        "Resumen", "PC, proyector", "https://ejemplo.cl/guia")
    assert fila["seccion_actual"] == "E"


def test_estrategia_con_chips(app, profe, eppa):
    html = profe.get(f"/eppa/{eppa}/d").get_data(as_text=True)
    assert "Aprendizaje Basado en Proyectos (ABP)" in html and 'type="checkbox"' in html
    profe.post(f"/eppa/{eppa}/d", data={
        "estrategias_sel": ["Aprendizaje Basado en Proyectos (ABP)", "Aprendizaje + Servicio (A+S)"],
        "estrategia": "ABP: el Kiosquito"})
    fila = _fila(app, eppa)
    assert json.loads(fila["estrategias_sel"]) == [
        "Aprendizaje Basado en Proyectos (ABP)", "Aprendizaje + Servicio (A+S)"]
    assert fila["estrategia"] == "ABP: el Kiosquito"
    html = profe.get(f"/eppa/{eppa}/d").get_data(as_text=True)
    assert re.search(r'value="Aprendizaje \+ Servicio \(A\+S\)"[^>]*checked', html)


def test_opcion_inexistente_se_rechaza(app, profe, eppa):
    r = profe.post(f"/eppa/{eppa}/d", data={"estrategias_sel": ["Inventada"]})
    assert r.status_code == 400
    assert _fila(app, eppa)["estrategias_sel"] is None


def test_opcion_desactivada_se_conserva(app, profe, eppa):
    profe.post(f"/eppa/{eppa}/d", data={"estrategias_sel": ["Aula invertida"]})
    with app.app_context():
        ejecutar("UPDATE catalogo_opcion SET activo = FALSE WHERE texto = 'Aula invertida'")
    html = profe.get(f"/eppa/{eppa}/d").get_data(as_text=True)
    assert re.search(r'value="Aula invertida"[^>]*checked', html)
    assert profe.post(f"/eppa/{eppa}/d", data={"estrategias_sel": ["Aula invertida"]}).status_code == 302


def test_sello_marista(app, profe, eppa):
    html = profe.get(f"/eppa/{eppa}/g").get_data(as_text=True)
    assert "Guía rápida del estilo marista" in html
    assert "Presencia" in html and "MEM 99–102" in html
    assert "Autonomía" in html  # chips de énfasis
    profe.post(f"/eppa/{eppa}/g", data={
        "enfasis_sel": ["Autonomía"], "enfasis_detalle": "Planifican su trabajo",
        "rasgos_sel": ["Presencia", "Espíritu de familia"], "sello_marista": "Revisión uno a uno",
        "aprendizaje_de_todos": "Tutoría entre pares"})
    fila = _fila(app, eppa)
    assert json.loads(fila["enfasis_sel"]) == ["Autonomía"]
    assert json.loads(fila["rasgos_sel"]) == ["Presencia", "Espíritu de familia"]
    assert (fila["sello_marista"], fila["aprendizaje_de_todos"]) == ("Revisión uno a uno", "Tutoría entre pares")


def test_chips_de_otro_tipo_no_valen(profe, eppa):
    assert profe.post(f"/eppa/{eppa}/g", data={"rasgos_sel": ["Autonomía"]}).status_code == 400


def test_guia_de_cada_seccion(profe, eppa):
    html = profe.get(f"/eppa/{eppa}/h").get_data(as_text=True)
    assert "Para qué sirve" in html and "tarea auténtica" in html


def test_marca_secciones_completas(profe, eppa):
    def completas():
        html = profe.get(f"/eppa/{eppa}/a").get_data(as_text=True)
        return set(re.findall(rf'href="/eppa/{eppa}/([a-z]+)"[^>]*class="paso[^"]*completa', html))
    assert "bc" not in completas()
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X"})
    assert "bc" not in completas()  # falta la duración
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": "8"})
    assert {"a", "bc"} <= completas()


def test_eppa_cerrada_no_se_edita(app, profe, eppa):
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa,))
    html = profe.get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    assert "cerrada" in html and "<fieldset disabled" in html
    r = profe.post(f"/eppa/{eppa}/bc", data={"titulo": "Cambio"})
    assert r.status_code == 409
    assert _fila(app, eppa)["titulo"] is None
