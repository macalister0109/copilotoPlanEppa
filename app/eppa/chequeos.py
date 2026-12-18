"""Chequeos deterministas de la EPPA (T29, C19): corren sin costo antes de la revisión con IA.

`chequear(eppa) -> [{"seccion": slug, "mensaje": str, "bloquea": bool}]`, en el orden del
asistente. `bloquea` = sección obligatoria incompleta: impide cerrar la EPPA (T31). El resto son
avisos de alineación: enlaces rotos entre I/J/K, horas y OA fuera del período o del plan.
"""
from .. import horas
from ..db import consultar
from . import eventos, listas
from . import secciones as sec

_FALTA_FILAS = {"f": "Elige al menos un OA o aprendizaje esperado de tu plan.",
                "i": "Agrega las metas parciales.", "j": "Agrega las actividades.",
                "k": "Agrega las evaluaciones."}
_SIN_CHEQUEO = {"a", "revision"}  # A se llena al crear la EPPA; la revisión es este paso


def chequear(eppa):
    completas = sec.completas(eppa)
    metas = listas.filas(listas.LISTAS["i"], eppa["id"])
    acts = listas.filas(listas.LISTAS["j"], eppa["id"])
    evals = listas.filas(listas.LISTAS["k"], eppa["id"])
    hay_filas = {"f": bool(_oa(eppa["id"])), "i": bool(metas), "j": bool(acts), "k": bool(evals)}

    resultado = []
    for s in sec.SECCIONES:
        if s.slug in _SIN_CHEQUEO:
            continue
        if s.slug not in completas:
            resultado.extend(_incompleta(s, eppa, hay_filas))
        resultado.extend(_avisos(s.slug, eppa, metas, acts, evals))
    return resultado


def _item(slug, mensaje, bloquea=False):
    return {"seccion": slug, "mensaje": mensaje, "bloquea": bloquea}


def _incompleta(s, eppa, hay_filas):
    faltan = []
    if s.slug in _FALTA_FILAS and not hay_filas[s.slug]:
        faltan.append(_FALTA_FILAS[s.slug])
    vacios = [c.etiqueta for c in s.campos if c.obligatorio and not (
        sec.lista_json(eppa.get(c.nombre)) if c.tipo == "chips" else eppa.get(c.nombre))]
    if vacios:
        faltan.append("Falta completar: " + ", ".join(vacios) + ".")
    return [_item(s.slug, " ".join(faltan), bloquea=True)]


def _oa(eppa_id):
    return consultar(
        "SELECT eo.objetivo_id, eo.aprendizaje_esperado_id AS ae_id, eo.fuera_de_periodo, "
        "COALESCE(ae.codigo, o.codigo) AS codigo FROM eppa_oa eo JOIN objetivo o ON o.id = eo.objetivo_id "
        "LEFT JOIN aprendizaje_esperado ae ON ae.id = eo.aprendizaje_esperado_id "
        "WHERE eo.eppa_id = %s ORDER BY o.orden, o.id, ae.orden, ae.id", (eppa_id,))


def _avisos(slug, eppa, metas, acts, evals):
    if slug == "f":
        return _avisos_oa(eppa)
    if slug == "i":
        con_actividad = {a["meta_parcial_id"] for a in acts}
        return [_item("i", f"La meta parcial {n} no tiene actividades que la trabajen.")
                for n, m in enumerate(metas, 1) if m["id"] not in con_actividad]
    if slug == "j":
        avisos = [_item("j", f"La actividad {n} no está enlazada a una meta parcial.")
                  for n, a in enumerate(acts, 1) if not a["meta_parcial_id"]]
        return avisos + _avisos_horas(eppa, acts)
    if slug == "v":  # W02: que los eventos representen toda la unidad
        return [_item("v", m) for m in eventos.avisos(eppa, acts)]
    if slug == "k":
        return [_item("k", f"La evaluación {n} no está enlazada a una actividad.")
                for n, e in enumerate(evals, 1) if not e["actividad_id"]]
    return []


def _avisos_horas(eppa, acts):
    if not acts:
        return []
    sin_horas = [n for n, a in enumerate(acts, 1) if not a["horas"]]
    if sin_horas:
        nums = ", ".join(str(n) for n in sin_horas)
        return [_item("j", f"La actividad {nums} no tiene horas: así no se puede comparar con la duración."
                      if len(sin_horas) == 1 else
                      f"Las actividades {nums} no tienen horas: así no se puede comparar con la duración.")]
    total = sum(a["horas"] for a in acts)
    duracion = eppa.get("duracion_horas")
    if duracion and total != duracion:
        return [_item("j", f"Las actividades suman {horas.texto(total)} h y la duración (C) es de "
                           f"{horas.texto(duracion)} h.")]
    return []


def _avisos_oa(eppa):
    en_plan = {(f["objetivo_id"], f["ae"]) for f in consultar(
        "SELECT objetivo_id, aprendizaje_esperado_id AS ae FROM plan_anual_oa WHERE plan_anual_id = %s",
        (eppa["plan_anual_id"],))}
    avisos = []
    for f in _oa(eppa["id"]):
        if (f["objetivo_id"], f["ae_id"]) not in en_plan:
            avisos.append(_item("f", f"{f['codigo']} ya no está en tu plan anual: revisa el plan o quítalo."))
        elif f["fuera_de_periodo"]:
            avisos.append(_item("f", f"{f['codigo']} es de otro período de tu plan anual "
                                     f"(la EPPA es del período {eppa['periodo']})."))
    return avisos
