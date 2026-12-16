"""Exportación en el formato «Estrategia para el aprendizaje - EPA» del sistema nuevo del colegio.

El docente pega la EPPA en ese sistema campo por campo: `armar(eppa)` devuelve un bloque por campo,
en el orden del sistema nuevo, cada uno {titulo, grupo, texto}. Este es el único lugar del mapeo EPPA → EPA.
Los textos no llevan «·»: el sistema nuevo lo convierte en «Â·».
"""
from .. import horas
from ..eppa import listas
from ..eppa import modelo as m
from ..eppa import secciones as sec
from ..db import consultar
# Módulo, no nombres: app.eppa importa este archivo mientras exportar aún se está cargando (ciclo).
from . import exportar

EVENTOS = "Eventos de aprendizaje"


def _texto(lineas):
    return "\n".join(lineas)


def _antecedentes(eppa):
    nombres = [d["nombre"] for d in m.docentes(eppa["id"])]  # el responsable primero
    niveles = consultar("SELECT DISTINCT c.nivel FROM eppa_curso ec JOIN curso c ON c.id = ec.curso_id "
                        "WHERE ec.eppa_id = %s ORDER BY c.nivel", (eppa["id"],))
    nivel = ", ".join(exportar.NIVELES.get(n["nivel"], f"{n['nivel']}° Medio") for n in niveles)
    return _texto([", ".join(nombres), eppa["asignatura"], f"Nivel {nivel}" if nivel else "",
                   f"Período {eppa['periodo']}, {eppa['anio']}"])


def _evaluaciones(eppa):
    """(formativas, sumativas). Las diagnósticas van con las formativas: el EPA no tiene un campo para ellas."""
    num_act = {a["id"]: n for n, a in enumerate(listas.filas(listas.LISTAS["j"], eppa["id"]), 1)}
    formativas, sumativas = [], []
    for e in listas.filas(listas.LISTAS["k"], eppa["id"]):
        partes = ["Diagnóstica"] if e["proposito"] == "diagnostica" else []
        partes.append(e["instrumento"] or "")
        if e["actividad_id"] in num_act:
            partes.append(f"actividad {num_act[e['actividad_id']]}")
        texto = " - ".join(p for p in partes if p)
        if e.get("que_evalua"):
            texto += ": " + " ".join(exportar._lineas(e["que_evalua"]))
        (sumativas if e["proposito"] == "sumativa" else formativas).append(texto)
    return _texto(formativas), _texto(sumativas)


def armar(eppa):
    duracion = horas.texto(eppa.get("duracion_horas"))
    formativas, sumativas = _evaluaciones(eppa)
    bloques = [
        ("Antecedentes generales", "", _antecedentes(eppa)),
        ("Unidad", "", _texto(exportar._lineas(eppa.get("titulo")))),
        ("Duración", "", f"{duracion} hrs." if duracion else ""),
        ("Contenidos Mineduc", "", _texto(exportar._oa(eppa))),
        ("Tarea auténtica", "", _texto(exportar._lineas(eppa.get("tarea_autentica")))),
        ("Meta de aprendizaje", "", _texto(exportar._lineas(eppa.get("meta")))),
        ("Evaluaciones Formativas", "", formativas),
        ("Evaluaciones Sumativas", "", sumativas),
        *((c.etiqueta, EVENTOS, _texto(exportar._lineas(eppa.get(c.nombre)))) for c in sec.POR_SLUG["v"].campos),
        ("Anexos Pedagógicos", "", _texto(exportar._lineas(eppa.get("materiales")) + exportar._lineas(eppa.get("anexos")))),
    ]
    return [{"titulo": t, "grupo": g, "texto": x.replace("·", "-")} for t, g, x in bloques]
