"""T28 – Protección de datos de estudiantes antes de enviar a la IA (riesgo 1)."""
import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar, consultar_uno, ejecutar
from app.services.privacidad import detectar


# --- Detector ------------------------------------------------------------------------------

@pytest.mark.parametrize("texto, esperado", [
    ("Apoyo a 12.345.678-5 en la guía", "12.345.678-5"),
    ("rut 12345678-5", "12345678-5"),
    ("el 9.876.543-K necesita más tiempo", "9.876.543-K"),
    ("la alumna Sofía necesita apoyo", "Sofía"),
    ("el estudiante Pedro González trabaja lento", "Pedro González"),
    ("los estudiantes Tomás y Javiera", "Tomás"),
    ("se sentará con su compañera Antonia Muñoz", "Antonia Muñoz"),
    ("Durante la clase trabajará con Martina Rojas en parejas", "Martina Rojas"),
])
def test_detecta(texto, esperado):
    assert esperado in [h["texto"] for h in detectar(texto)]


@pytest.mark.parametrize("texto", [
    "Aprendizaje Basado en Proyectos (ABP) con el Kiosquito",
    "Usaremos Google Classroom y Visual Studio Code.",
    "Vivir el estilo a la manera de María, como enseñó Champagnat.",
    "Durante el año 2026-1 trabajaremos el AE 1.4 y el OA 2.",
    "Los estudiantes con TEA trabajan en parejas; quienes más les cuesta reciben tutoría.",
    "Programación y Bases de Datos: Diagramas de Flujo.",
    "Luego Programan el juego. Después Presentan su producto.",
    "",
])
def test_no_detecta(texto):
    assert detectar(texto) == []


# --- En los botones de IA -------------------------------------------------------------------

def _config(app, clave, valor):
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES (%s, %s) ON DUPLICATE KEY UPDATE valor = %s",
                 (clave, valor, valor))


def _sugerencias(app):
    with app.app_context():
        return consultar("SELECT id FROM sugerencia_ia")


@pytest.fixture
def groq(app):
    _config(app, "ia_proveedor_ayuda", "falso")


DATOS_G = {"sello_marista": "Presencia en el taller",
           "aprendizaje_de_todos": "La alumna Sofía (12.345.678-5) necesita más tiempo"}


def test_detiene_el_envio_y_avisa(app, profe, eppa, groq):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/ia/g/ideas", data=DATOS_G)
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "aviso-privacidad" in html and "Sofía" in html and "12.345.678-5" in html
    assert 'name="confirmar_privacidad"' in html and f'formaction="/eppa/{eppa}/ia/g/ideas"' in html
    assert "[respuesta falsa]" not in html and _sugerencias(app) == []
    with app.app_context():  # lo escrito sí se guardó
        assert consultar_uno("SELECT aprendizaje_de_todos FROM eppa WHERE id = %s",
                             (eppa,))["aprendizaje_de_todos"] == DATOS_G["aprendizaje_de_todos"]


def test_enviar_igual(app, profe, eppa, groq):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/ia/g/ideas", data={**DATOS_G, "confirmar_privacidad": "1"})
    assert "[respuesta falsa]" in r.get_data(as_text=True)
    assert len(_sugerencias(app)) == 1


def test_tambien_antes_de_mostrar_el_prompt(app, profe, eppa):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "manual")
    html = profe.post(f"/eppa/{eppa}/ia/g/revisar", data=DATOS_G).get_data(as_text=True)
    assert "datos de estudiantes" in html and "=== INSTRUCCIONES ===" not in html


def test_revisa_toda_la_eppa_no_solo_la_seccion(app, profe, eppa, groq):  # noqa: F811
    profe.post(f"/eppa/{eppa}/h", data={"meta": "Que el estudiante Pedro González programe", "tarea_autentica": "x"})
    html = profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"titulo": "Laberinto"}).get_data(as_text=True)
    assert "Pedro González" in html and _sugerencias(app) == []


def test_sin_datos_sigue_normal(app, profe, eppa, groq):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/ia/bc/ideas", data={"titulo": "Resuelve el laberinto"}).get_data(as_text=True)
    assert "[respuesta falsa]" in html and "aviso-privacidad" not in html


def test_aviso_fijo_en_actividades(profe, eppa):  # noqa: F811
    assert "No escribas nombres ni datos de estudiantes" in profe.get(f"/eppa/{eppa}/j").get_data(as_text=True)
    assert "No escribas nombres ni datos de estudiantes" in profe.get(f"/eppa/{eppa}/g").get_data(as_text=True)
