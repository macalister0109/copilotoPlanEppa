"""T12b – Carga del autochequeo y de los ejemplos de EPPA desde documentos/ (fuera del repo)."""
import pytest
from docx_minimo import crear_docx

from app.db import consultar, ejecutar
from app.semillas_colegio import leer_autochequeo, leer_eppa, leer_parrafos

# Estructura del AUTOCHEQUEO EPPA_2026.docx real (textos abreviados).
AUTOCHEQUEO = [
    "AUTOCHEQUEO PLANIFICACIÓN CMCH EPPA 2026", "Nivel/Curso:", "Docente: ",
    " ÍTEM", "Presente", "No Presente", "Puntaje", "Comentarios",
    "A.- DATOS: ", "Indica claramente nombre del profesor(es), y la asignatura.", "      (1pt)",
    "B.- TITULO:", "Indica claramente el título de la unidad de aprendizaje.        (1pt) ",
    "D.-ESTRATEGIA DE ENSEÑANZA:", "Nombra métodos activos como: ABP, ABJ, ABR, A+S, etc.", "  (1 pt)",
    "F. CONTENIDOS MINEDUC:",
    "F.1.- Objetivo MINEDUC:", "Indica los OA de las Bases Curriculares.     (1 pt)",
    "F.2.- Contenido declarativo relevante:", "Nombra los contenidos fundamentales.   (2 pt)",
    "H- META DE APRENDIZAJE:",
    "H1.- Redacta la meta indicando: tarea auténtica, habilidad y actitud.   (5 pt) ",
    "J.- ACTIVIDADES DEL ESTUDIANTE:",
    "H1. El estudiante realiza actividades coherentes a la meta parcial, con características DUA. (3pts)",
    "K.- EVALUACIONES:",
    "K1.- Indica con claridad el propósito de la evaluación.     (1pt)",
    "K2.- Los instrumentos son coherentes con las habilidades.   (1pt)",
    "N.- ASPECTOS FORMALES:", "No hay faltas de ortografía.   (1pt)",
    "     TOTAL       13    PTS", "OBSERVACIONES:", "FECHA DE REVISIÓN: ____",
]

EPPA = [
    "Estrategia para proyectos de aprendizaje - EPPA",
    "Datos", "NOMBRE PROFESOR: Docente Ejemplo", "ASIGNATURA: Programación", "CURSO: F",
    "B -  Título", "Automatización de tareas",
    "Duración", "24 horas pedagógicas",
    "Meta de aprendizaje", "Construir algoritmos con ciclos para un kiosco & su caja.",
    "Metas parciales de aprendizaje", "Comprender la iteración.", "Aplicar ciclos definidos.",
    "Actividades", "Actividad 1: Rompiendo la rutina", "Inicio: analogía de tareas diarias.",
    "Evaluaciones", "Formativa 1 (Lista de cotejo).",
    "Materiales Pedagógicos", "Laboratorio de computación",
    "Anexos Pedagógicos",
]


@pytest.fixture
def carpeta(tmp_path):
    sub = tmp_path / "Documentos2026"
    (sub / "documentos").mkdir(parents=True)
    (sub / "PBD" / "Fase 2").mkdir(parents=True)
    (sub / "Sistemas Operativos" / "Fase 2").mkdir(parents=True)
    crear_docx(sub / "documentos" / "AUTOCHEQUEO EPPA_2026.docx", AUTOCHEQUEO)
    crear_docx(sub / "PBD" / "Fase 2" / "EPPA 03 - PBD.docx", EPPA, con_respaldo=True)
    crear_docx(sub / "Sistemas Operativos" / "Fase 2" / "EPPA 03 - SO.docx",
               ["Datos", "ASIGNATURA: SO", "Duración", "12 horas", "Actividades", "Git en equipo."])
    return tmp_path


def _cargar(app, carpeta):
    return app.test_cli_runner().invoke(args=["cargar-semillas", str(carpeta)])


# --- Lectura del .docx -------------------------------------------------------------------

def test_lee_parrafos_sin_duplicar_cuadros_de_texto(tmp_path):
    ruta = crear_docx(tmp_path / "x.docx", ["Uno", "  ", "Dos & tres"], con_respaldo=True)
    assert leer_parrafos(ruta) == ["Uno", "Dos & tres"]


def test_autochequeo(tmp_path):
    items = leer_autochequeo(crear_docx(tmp_path / "a.docx", AUTOCHEQUEO))
    assert [(i["seccion"], i["puntaje"]) for i in items] == [
        ("A", 1), ("B", 1), ("D", 1), ("F1", 1), ("F2", 2), ("H1", 5), ("J", 3),
        ("K1", 1), ("K2", 1), ("N", 1)]
    por = {i["seccion"]: i["descripcion"] for i in items}
    assert por["A"] == "Indica claramente nombre del profesor(es), y la asignatura."
    assert por["F1"] == "Objetivo MINEDUC: Indica los OA de las Bases Curriculares."
    assert por["H1"] == "Redacta la meta indicando: tarea auténtica, habilidad y actitud."
    # En el original el ítem J dice "H1." por error: se respeta la sección del encabezado.
    assert por["J"].startswith("El estudiante realiza actividades coherentes")
    assert sum(i["puntaje"] for i in items) == 17


def test_eppa_por_seccion_sin_datos_personales(tmp_path):
    secciones = leer_eppa(crear_docx(tmp_path / "e.docx", EPPA, con_respaldo=True))
    assert set(secciones) == {"B", "C", "H", "I", "J", "K", "L"}  # sin A, M vacía
    assert secciones["I"] == "Comprender la iteración.\nAplicar ciclos definidos."
    assert secciones["H"] == "Construir algoritmos con ciclos para un kiosco & su caja."
    assert not any("Docente Ejemplo" in t for t in secciones.values())


# --- Comando flask cargar-semillas -----------------------------------------------------------

def test_comando_carga_rubrica_y_ejemplos(app, bd, carpeta):
    r = _cargar(app, carpeta)
    assert r.exit_code == 0, r.output
    assert "Autochequeo 2026: 10 ítems (17 pts)" in r.output
    assert "EPPA 03 - PBD: 7 secciones" in r.output and "EPPA 03 - SO: 2 secciones" in r.output
    with app.app_context():
        rubrica = consultar("SELECT version, seccion, puntaje_max, activa FROM rubrica_item")
        ejemplos = consultar("SELECT tipo, seccion, fuente, texto FROM ejemplo_eppa ORDER BY id")
    assert len(rubrica) == 10 and all(f["version"] == 2026 and f["activa"] for f in rubrica)
    assert len(ejemplos) == 9 and all(e["tipo"] == "EMTP" for e in ejemplos)
    assert {e["fuente"] for e in ejemplos} == {"EPPA 03 - PBD", "EPPA 03 - SO"}
    assert not any("NOMBRE PROFESOR" in e["texto"] for e in ejemplos)


def test_comando_es_idempotente(app, bd, carpeta):
    _cargar(app, carpeta)
    _cargar(app, carpeta)
    with app.app_context():
        assert len(consultar("SELECT id FROM rubrica_item")) == 10
        assert len(consultar("SELECT id FROM ejemplo_eppa")) == 9


def test_nueva_version_del_autochequeo_desactiva_la_anterior(app, bd, carpeta):
    with app.app_context():
        ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max) "
                 "VALUES (2025, 'A', 'Ítem viejo.', 1)")
    _cargar(app, carpeta)
    with app.app_context():
        viejo = consultar("SELECT activa FROM rubrica_item WHERE version = 2025")
    assert viejo == [{"activa": 0}]


def test_no_pisa_ejemplos_cargados_a_mano(app, bd, carpeta):
    with app.app_context():
        ejecutar("INSERT INTO ejemplo_eppa (tipo, seccion, texto, fuente) "
                 "VALUES ('FG', 'H', 'Ejemplo propio.', 'EPPA FG Lenguaje')")
    _cargar(app, carpeta)
    with app.app_context():
        assert consultar("SELECT texto FROM ejemplo_eppa WHERE fuente = 'EPPA FG Lenguaje'")


def test_carpeta_sin_archivos(app, bd, tmp_path):
    r = _cargar(app, tmp_path)
    assert r.exit_code != 0
    assert "No encontré" in r.output
