"""R05 y R06 – Glosario del modelo: migración 026, Administración → Glosario y «¿Qué significa…?» (CA 8, 9)."""
import re
from pathlib import Path

import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar

PROPUESTA = {
    "Objetivo de aprendizaje": "f", "Alineamiento curricular": "f,h,k", "Meta de aprendizaje": "h,i",
    "Tarea auténtica": "h", "Problema auténtico": "h", "Aprendizaje situado": "h,j", "Aprendizaje profundo": "h,i",
    "Socioconstructivismo": "d,j", "Métodos activos": "d,j", "Aprendizaje significativo": "j",
    "Evaluación formativa": "k", "Evaluación para el aprendizaje": "k", "Competencia": "g",
    "Recursos de aprendizaje": "elm",
}


MIGRACION = Path(__file__).resolve().parents[1] / "migrations" / "026_glosario.sql"


@pytest.fixture(autouse=True)
def terminos_iniciales(app, bd):
    """Cada test parte con la BD vacía (conftest): se vuelven a cargar los términos tal como los deja la 026."""
    insert = re.search(r"INSERT INTO glosario_termino.*?;", MIGRACION.read_text(encoding="utf-8"), re.S).group(0)
    with app.app_context():
        ejecutar(insert)


@pytest.fixture
def admin(client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _termino(app, nombre):
    with app.app_context():
        return consultar_uno("SELECT * FROM glosario_termino WHERE termino = %s", (nombre,))


def _definir(app, nombre, definicion, activo=True):
    with app.app_context():
        ejecutar("UPDATE glosario_termino SET definicion = %s, activo = %s WHERE termino = %s",
                 (definicion, activo, nombre))


# --- R05: migración y administración ----------------------------------------------------

def test_migracion_crea_los_14_sin_definicion(app):
    with app.app_context():
        filas = consultar("SELECT termino, definicion, secciones, activo FROM glosario_termino")
    assert {f["termino"]: f["secciones"] for f in filas} == PROPUESTA
    assert all(f["definicion"] is None and f["activo"] for f in filas)  # nada inventado


def test_solo_admin(app, profe):  # noqa: F811
    t = _termino(app, "Competencia")
    for url in ("/admin/glosario", f"/admin/glosario/{t['id']}", f"/admin/glosario/{t['id']}/activo"):
        assert profe.post(url, data={}).status_code == 403
    assert profe.get("/admin/glosario").status_code == 403


def test_lista_y_accesible(admin):
    html = admin.get("/admin/glosario").get_data(as_text=True)
    for nombre in PROPUESTA:
        assert nombre in html
    assert "Sin definición: no se muestra" in html
    assert problemas(html) == []
    assert 'href="/admin/glosario"' in admin.get("/admin/").get_data(as_text=True)


def test_editar(app, admin):
    t = _termino(app, "Meta de aprendizaje")
    r = admin.post(f"/admin/glosario/{t['id']}", data={
        "termino": "Meta de aprendizaje", "definicion": "  Lo que el estudiante logrará.\nSegunda línea.  ",
        "secciones": ["h", "i", "k"], "orden": "3"})
    assert r.status_code == 302
    t = _termino(app, "Meta de aprendizaje")
    assert (t["definicion"], t["secciones"], t["orden"]) == ("Lo que el estudiante logrará.\nSegunda línea.",
                                                           "h,i,k", 3)
    r = admin.post(f"/admin/glosario/{t['id']}", data={"termino": "Meta de aprendizaje", "definicion": "",
                                                       "secciones": ["h"], "orden": "3"})
    assert r.status_code == 302 and _termino(app, "Meta de aprendizaje")["definicion"] is None  # vacía → NULL


@pytest.mark.parametrize("cambios,mensaje", [
    ({"termino": "  "}, "Escribe el término"),
    ({"termino": "x" * 81}, "hasta 80 caracteres"),
    ({"termino": "Competencia"}, "Ya existe"),
    ({"secciones": ["h", "zz"]}, "Elige secciones válidas"),
    ({"orden": "mil"}, "El orden"),
    ({"definicion": "x" * 2001}, "hasta 2000 caracteres"),
])
def test_validacion(app, admin, cambios, mensaje):
    t = _termino(app, "Meta de aprendizaje")
    datos = {"termino": "Meta de aprendizaje", "definicion": "Algo", "secciones": ["h"], "orden": "1", **cambios}
    r = admin.post(f"/admin/glosario/{t['id']}", data=datos)
    assert r.status_code == 422 and mensaje in r.get_data(as_text=True)
    assert _termino(app, "Meta de aprendizaje")["definicion"] is None


def test_agregar_y_desactivar(app, admin):
    r = admin.post("/admin/glosario", data={"termino": "Retroalimentación", "definicion": "",
                                            "secciones": ["k"], "orden": "20"})
    assert r.status_code == 302
    t = _termino(app, "Retroalimentación")
    assert (t["secciones"], t["definicion"], t["activo"]) == ("k", None, 1)
    assert admin.post(f"/admin/glosario/{t['id']}/activo").status_code == 302
    assert _termino(app, "Retroalimentación")["activo"] == 0
    assert admin.post("/admin/glosario/999999").status_code == 404


# --- R06: «¿Qué significa…?» en la guía de la sección ---------------------------------------

def _glosario(html):
    """[(término, definición)] del bloque «¿Qué significa…?»."""
    m = re.search(r"¿Qué significa…\?</h2>(.*?)</ul>", html, re.S)
    if not m:
        return []
    return [(re.sub(r"\s+", " ", t).strip(), d.strip()) for t, d in
            re.findall(r"<summary[^>]*>(.*?)</summary>\s*<p[^>]*>(.*?)</p>", m.group(1), re.S)]


def test_sin_definiciones_no_hay_bloque(profe, eppa):  # noqa: F811
    assert "¿Qué significa" not in profe.get(f"/eppa/{eppa}/h").get_data(as_text=True)


def test_terminos_definidos_de_la_seccion(app, profe, eppa):  # noqa: F811
    _definir(app, "Meta de aprendizaje", "Lo que el estudiante <logrará>.")
    _definir(app, "Tarea auténtica", "   ")                     # solo espacios: no se muestra
    _definir(app, "Problema auténtico", "Un problema real.", activo=False)  # inactivo: no se muestra
    _definir(app, "Evaluación formativa", "Evalúa para aprender.")
    html = profe.get(f"/eppa/{eppa}/h").get_data(as_text=True)
    assert _glosario(html) == [("Meta de aprendizaje", "Lo que el estudiante &lt;logrará&gt;.")]
    assert re.search(r"<details[^>]*>\s*<summary[^>]*>\s*Meta de aprendizaje", html)  # sin JavaScript
    assert problemas(html) == []
    assert _glosario(profe.get(f"/eppa/{eppa}/i").get_data(as_text=True))[0][0] == "Meta de aprendizaje"
    assert _glosario(profe.get(f"/eppa/{eppa}/k").get_data(as_text=True)) == [
        ("Evaluación formativa", "Evalúa para aprender.")]
