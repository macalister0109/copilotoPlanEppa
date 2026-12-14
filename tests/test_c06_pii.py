"""Correcciones IA · T06 – Detector de datos de estudiantes: sin falsos positivos en títulos, «Enviar
igual» respetado (confirmado_pii=1) y registrado sin el texto, y guardar nunca se bloquea."""
import pytest
from eppa_programacion import TITULO, eppa_pbd, rubrica_pbd  # noqa: F401
from test_t09_ia import _config
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar
from app.eppa import modelo as m
from app.eppa import secciones as sec
from app.eppa.ayuda_ia import datos_de_estudiantes
from app.services import privacidad
from app.services.privacidad import detectar

G_CON_NOMBRE = {"sello_marista": "Presencia en el taller",
                "aprendizaje_de_todos": "Trabajará con Martina Rojas en parejas"}


@pytest.fixture
def falso(app):
    _config(app, "ia_proveedor_ayuda", "falso")


# --- Detector -------------------------------------------------------------------------------

@pytest.mark.parametrize("texto", [
    TITULO,
    "De la idea al algoritmo: Tu Primer Sistema Funcional",
    "Proyecto final: Mi Nueva Aplicación",
    "Unidad 2: El Gran Desafío del Mundo Digital",
])
def test_palabras_comunes_no_son_nombres(texto):
    assert detectar(texto) == []


def test_sigue_detectando_nombres_reales():
    assert [h["texto"] for h in detectar("Trabajará con Martina Rojas en parejas")] == ["Martina Rojas"]


def test_lista_mantenible_en_archivo():
    assert privacidad.ARCHIVO_PALABRAS.name == "palabras_no_nombres.txt"
    palabras = privacidad.ARCHIVO_PALABRAS.read_text(encoding="utf-8").split()
    assert {"tu", "mi", "primer", "primera", "nuevo", "sistema", "mundo"} <= {p.lower() for p in palabras}


def test_no_revisa_titulo_materiales_ni_anexos(app, profe, eppa):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET titulo = 'Con Martina Rojas', materiales = 'Guía de Martina Rojas', "
                 "anexos = 'Pauta de Pedro Soto', sello_marista = 'Lo guía Ana Pérez' WHERE id = %s", (eppa,))
        hallazgos = datos_de_estudiantes(m.obtener(eppa, consultar_uno("SELECT id FROM usuario")["id"]),
                                         sec.POR_SLUG["g"])
    assert [h["texto"] for h in hallazgos] == ["Ana Pérez"]


# --- Enviar igual -------------------------------------------------------------------------------

def test_aviso_ofrece_enviar_igual_con_la_marca_nueva(app, profe, eppa, falso):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data=G_CON_NOMBRE).get_data(as_text=True)
    assert "aviso-privacidad" in html and 'name="confirmado_pii" value="1"' in html


def test_con_confirmado_pii_llega_a_la_ia_y_se_registra(app, profe, eppa, falso):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={**G_CON_NOMBRE, "confirmado_pii": "1"}).get_data(as_text=True)
    assert "[respuesta falsa]" in html and "aviso-privacidad" not in html
    with app.app_context():
        filas = consultar("SELECT * FROM pii_confirmacion")
        usuario = consultar_uno("SELECT id FROM usuario WHERE email = 'profe@colegio.cl'")["id"]
    assert len(filas) == 1
    assert (filas[0]["usuario_id"], filas[0]["eppa_id"], filas[0]["seccion"]) == (usuario, eppa, "g")
    assert filas[0]["creado_en"] is not None
    assert set(filas[0]) == {"id", "usuario_id", "eppa_id", "seccion", "creado_en"}  # sin el texto


def test_revision_con_confirmado_pii(app, profe, eppa_pbd):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET aprendizaje_de_todos = 'Apoyo a Martina Rojas' WHERE id = %s", (eppa_pbd,))
    assert "aviso-privacidad" in profe.post(f"/eppa/{eppa_pbd}/revision", data={}).get_data(as_text=True)
    html = profe.post(f"/eppa/{eppa_pbd}/revision", data={"confirmado_pii": "1"}).get_data(as_text=True)
    assert "Copiar prompt" in html
    with app.app_context():
        assert consultar_uno("SELECT seccion FROM pii_confirmacion")["seccion"] == "revision"


def test_sin_aviso_no_se_registra(app, profe, eppa, falso):  # noqa: F811
    profe.post(f"/eppa/{eppa}/ia/g/ideas", data={"sello_marista": "Presencia", "aprendizaje_de_todos": "Tutorías"})
    with app.app_context():
        assert consultar("SELECT id FROM pii_confirmacion") == []


# --- Guardar nunca se bloquea ---------------------------------------------------------------------

def test_guardar_y_seguir_funciona_con_un_nombre(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/g", data={**G_CON_NOMBRE, "seguir": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/elm")
    r = profe.post(f"/eppa/{eppa}/g", data=G_CON_NOMBRE)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/g")
    with app.app_context():
        assert consultar_uno("SELECT aprendizaje_de_todos FROM eppa WHERE id = %s",
                             (eppa,))["aprendizaje_de_todos"] == G_CON_NOMBRE["aprendizaje_de_todos"]


def test_con_aviso_activo_los_botones_de_guardar_siguen_ahi(app, profe, eppa, falso):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/ia/g/ideas", data=G_CON_NOMBRE).get_data(as_text=True)
    assert "aviso-privacidad" in html
    assert 'name="seguir" value="1"' in html and ">Guardar</button>" in html
