"""Formato EPA · E03 – `exportar_epa.armar(eppa)`: los bloques del sistema nuevo, en su orden y sin «·».

Fixture: la EPPA de Programación y bases de datos (3° F), con evaluaciones de los tres propósitos.
"""
import pytest
from eppa_programacion import TITULO, eppa_pbd, rubrica_pbd  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401

from app.db import ejecutar
from app.eppa.modelo import obtener
from app.services import exportar, exportar_epa

TITULOS = ["Antecedentes generales", "Unidad", "Duración", "Contenidos Mineduc", "Tarea auténtica",
           "Meta de aprendizaje", "Evaluaciones Formativas", "Evaluaciones Sumativas",
           "Experiencia", "Inicio", "Desarrollo", "Cierre", "Anexos Pedagógicos"]


@pytest.fixture
def completa(app, eppa_pbd, catalogo):  # noqa: F811
    with app.app_context():
        a1 = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, descripcion) VALUES (%s, 1, 'Diagrama')",
                      (eppa_pbd,))
        a2 = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, descripcion) VALUES (%s, 2, 'Programa')",
                      (eppa_pbd,))
        for act, proposito, instrumento, que in (
                (None, "diagnostica", "Prueba estructurada", "Ideas previas sobre algoritmos."),
                (a1, "formativa", "Pauta de cotejo", "Uso de secuencias y condicionales."),
                (a2, "sumativa", "Rúbrica", "Funcionalidad y equidad del algoritmo.")):
            ejecutar("INSERT INTO eppa_evaluacion (eppa_id, actividad_id, proposito, instrumento, que_evalua) "
                     "VALUES (%s, %s, %s, %s, %s)", (eppa_pbd, act, proposito, instrumento, que))
        ejecutar("UPDATE eppa SET experiencia = 'Asumen el desafío de Gesta.', inicio = 'Se presenta el desafío.', "
                 "materiales = 'Notebooks\nProyector', anexos = 'Classroom de la clase' WHERE id = %s", (eppa_pbd,))
    return eppa_pbd


def _bloques(app, eppa_id):
    with app.app_context():
        return {b["titulo"]: b for b in exportar_epa.armar(obtener(eppa_id, _profe(eppa_id)))}


def _profe(eppa_id):
    from app.db import consultar_uno
    return consultar_uno("SELECT responsable_id FROM eppa WHERE id = %s", (eppa_id,))["responsable_id"]


def test_bloques_en_el_orden_del_sistema_nuevo(app, completa):
    with app.app_context():
        bloques = exportar_epa.armar(obtener(completa, _profe(completa)))
    assert [b["titulo"] for b in bloques] == TITULOS
    assert [b["titulo"] for b in bloques if b["grupo"] == "Eventos de aprendizaje"] == [
        "Experiencia", "Inicio", "Desarrollo", "Cierre"]


def test_contenido_de_cada_bloque(app, completa):
    b = _bloques(app, completa)
    antecedentes = b["Antecedentes generales"]["texto"]
    assert antecedentes.splitlines()[1] == "Programación y bases de datos"
    assert "Nivel Tercero Medio" in antecedentes and "Período 1, 2026" in antecedentes
    assert b["Unidad"]["texto"] == TITULO
    assert b["Duración"]["texto"] == "20 hrs."
    assert b["Contenidos Mineduc"]["texto"].startswith("OA 1: ")
    assert b["Tarea auténtica"]["texto"] == "Un programa de turnos para el laboratorio de 3° F."
    assert b["Meta de aprendizaje"]["texto"].startswith("Diseñar y programar")
    assert b["Experiencia"]["texto"] == "Asumen el desafío de Gesta."
    assert b["Desarrollo"]["texto"] == ""
    assert b["Anexos Pedagógicos"]["texto"] == "Notebooks\nProyector\nClassroom de la clase"


def test_evaluaciones_separadas_y_sin_punto_medio(app, completa):
    b = _bloques(app, completa)
    formativas = b["Evaluaciones Formativas"]["texto"]
    assert "Diagnóstica - Prueba estructurada: Ideas previas sobre algoritmos." in formativas
    assert "Pauta de cotejo - actividad 1: Uso de secuencias y condicionales." in formativas
    assert b["Evaluaciones Sumativas"]["texto"] == "Rúbrica - actividad 2: Funcionalidad y equidad del algoritmo."
    assert all("·" not in x["texto"] for x in b.values())


def test_el_formato_a_m_no_cambia(app, completa):
    with app.app_context():
        eppa = obtener(completa, _profe(completa))
        cuadros = exportar.armar_eppa_a_m(eppa)
    assert [c["letra"] for c in cuadros] == list("ABCDEFGHIJKLM")
    assert any("Formativa · Pauta de cotejo · actividad 1" in p for c in cuadros for p in c["parrafos"])
