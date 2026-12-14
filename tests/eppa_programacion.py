"""EPPA de ejemplo de las pruebas del piloto (correcciones IA, 2026-12-14).

Módulo "Programación y bases de datos" (EMTP), 3° F, período 1. OA 1 con su texto oficial (menciona
bases de datos), AE 1.1 (algoritmos y diagramas de flujo) y el OA genérico C. Tiene completas A, F, B/C y H;
I, D, J, K, G, E, L y M quedan vacías. El acuerdo con el docente: la unidad no incluye bases de datos.

Uso en un test:  from eppa_programacion import eppa_pbd  (más las fixtures compartidas de T20, T21 y T23).
"""
import pytest

from app.db import consultar_uno, ejecutar

OA1 = ("Desarrollar programas y rutinas de baja y mediana complejidad que involucren estructuras y bases "
       "de datos, utilizando lenguajes de programación y herramientas de desarrollo de software.")
AE1 = "Construye algoritmos y diagramas de flujo, en forma estructurada."
OA_C = ("Realizar las tareas de manera prolija, cumpliendo plazos establecidos y estándares de calidad, y "
        "buscando alternativas y soluciones cuando se presentan problemas pertinentes a las funciones desempeñadas.")
TITULO = "De la idea al algoritmo: tu Primer Sistema Funcional"
ACUERDO = "Esta unidad no incluye bases de datos."

# Autochequeo del colegio (abreviado): un ítem por sección del formato oficial.
AUTOCHEQUEO = [
    ("B", "El título es atractivo y resume el desafío", 1),
    ("C", "La duración es realista", 1),
    ("D", "La estrategia es una metodología activa coherente con la meta", 2),
    ("E", "La descripción resume la unidad", 1),
    ("F1", "Los OA corresponden al período según el plan anual", 2),
    ("G", "Se declaran el énfasis colegial y el sello marista", 2),
    ("H", "La meta declara habilidad, contenido, actitud y tarea auténtica", 3),
    ("I", "Las metas parciales son progresivas y llevan a la meta", 3),
    ("J", "Cada actividad apoya una meta parcial y considera el DUA", 3),
    ("K", "Las evaluaciones son coherentes con la meta", 3),
    ("L", "Se indican los materiales", 1),
    ("M", "Se adjuntan los anexos", 1),
]
VACIAS = {"D", "E", "G", "I", "J", "K", "L", "M"}


@pytest.fixture
def rubrica_pbd(app, bd):
    with app.app_context():
        return {sec: ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max) "
                              "VALUES (2026, %s, %s, %s)", (sec, desc, pts))
                for sec, desc, pts in AUTOCHEQUEO}


@pytest.fixture
def eppa_pbd(app, profe, catalogo, semillas, rubrica_pbd):
    """Id de la EPPA de ejemplo (la profesora `profe` es su responsable)."""
    _, ids = catalogo["programa"]("PBD", oas=[("OA 1", "OA", [("1.1", AE1)]), ("OA C", "OA_generico", [])])
    with app.app_context():
        ejecutar("UPDATE objetivo SET texto = %s WHERE id = %s", (OA1, ids["OA 1"]))
        ejecutar("UPDATE objetivo SET texto = %s WHERE id = %s", (OA_C, ids["OA C"]))
        programa_id = consultar_uno("SELECT id FROM programa ORDER BY id DESC LIMIT 1")["id"]
        plan = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "VALUES (%s, %s, %s, 2026)", (catalogo["profe"], catalogo["asig"]["PBD"], programa_id))
        ejecutar("INSERT INTO plan_anual_curso (plan_anual_id, curso_id) VALUES (%s, %s)",
                 (plan, catalogo["cursos"]["3F"]))
        for oa, ae in ((ids["OA 1"], ids["OA 1/1.1"]), (ids["OA C"], None)):
            ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id, aprendizaje_esperado_id) "
                     "VALUES (%s, 1, %s, %s)", (plan, oa, ae))
    profe.post(f"/eppa/nueva?plan={plan}", data={"periodo": "1", "numero": "1",
                                                  "cursos": [str(catalogo["cursos"]["3F"])]})
    with app.app_context():
        eppa = consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]
    profe.post(f"/eppa/{eppa}/f", data={"contenido_declarativo": "Algoritmos, diagramas de flujo, "
                                        "variables, condicionales y ciclos."})
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": TITULO, "duracion_horas": "20"})
    profe.post(f"/eppa/{eppa}/h", data={
        "meta": "Diseñar y programar un sistema sencillo que resuelva un problema del curso, usando "
                "algoritmos y diagramas de flujo, con perseverancia ante el error.",
        "tarea_autentica": "Un programa de turnos para el laboratorio de 3° F."})
    with app.app_context():  # después de guardar F (su formulario reemplaza los OA elegidos)
        for oa, ae in ((ids["OA 1"], ids["OA 1/1.1"]), (ids["OA C"], None)):
            ejecutar("INSERT INTO eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id) VALUES (%s, %s, %s)",
                     (eppa, oa, ae))
    return eppa


def prompt_alineacion(app, eppa_id, usuario_id):
    """El prompt de la revisión de alineación tal como sale hoy para esta EPPA."""
    from app.eppa import modelo as m
    from app.eppa import revision_ia as rev
    with app.app_context():
        return rev.armar_pedido(m.obtener(eppa_id, usuario_id), usuario_id).prompt
