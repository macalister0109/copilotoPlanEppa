"""Avance por fase (H02): horas pedagógicas de las EPPA de cada plan anual frente a HF1–HF4 de su asignatura.

Una fase está cubierta cuando la suma de la duración (sección C) de sus EPPA queda a ±MARGEN horas de su HF:
las EPPA tienen horas enteras y las HF decimales (la planilla del colegio). Las EPPA sin duración no suman.
Solo cuentan los planes anuales del propio docente (las EPPA donde es codocente son del plan de otro).
"""
from .. import horas as h
from ..db import consultar
from ..planes import modelo as planes

FASES = (1, 2, 3, 4)
MARGEN = 2


def _n(x):
    """Horas con coma decimal y sin ceros de más: 13.71 → «13,71»; 44.0 → «44»."""
    return h.texto(x)


def _num(x):
    """Decimal o float de la BD → número para sumar y para data-*: 20.0 → 20; 20.50 → 20.5."""
    x = round(float(x), 2)
    return int(x) if x.is_integer() else x


def estado(horas, hf):
    if hf is None:
        return "sin_hf"
    if horas < hf - MARGEN:
        return "pendiente"
    if horas > hf + MARGEN:
        return "excedida"
    return "cubierta"


def _fases_del_plan(plan_id, horas_fase):
    sumas = {f["periodo"]: f for f in consultar(
        "SELECT periodo, COALESCE(SUM(duracion_horas), 0) AS horas, SUM(duracion_horas IS NULL) AS sin_duracion "
        "FROM eppa WHERE plan_anual_id = %s GROUP BY periodo", (plan_id,))}
    resultado, sin_duracion = [], 0
    for n in FASES:
        fila = sumas.get(n, {"horas": 0, "sin_duracion": 0})
        horas, hf = _num(fila["horas"]), horas_fase[n]
        sin_duracion += int(fila["sin_duracion"] or 0)
        e = estado(horas, hf)
        resultado.append({"fase": n, "horas": horas, "hf": hf, "estado": e,
                          "faltan": round(hf - horas, 2) if e == "pendiente" else 0,
                          "exceso": round(horas - hf, 2) if e == "excedida" else 0,
                          "porcentaje": min(100, round(100 * horas / hf)) if hf else 0})
        resultado[-1]["texto"] = _texto(resultado[-1])
    return resultado, sin_duracion


def _texto(f):
    if f["estado"] == "sin_hf":
        return f"Fase {f['fase']}: {_n(f['horas'])} h (sin horas definidas)"
    detalle = {"cubierta": "✓ cubierta", "pendiente": f"faltan {_n(f['faltan'])} h",
               "excedida": f"te pasaste {_n(f['exceso'])} h"}[f["estado"]]
    return f"Fase {f['fase']}: {_n(f['horas'])} de {_n(f['hf'])} h · {detalle}"


def _aviso(fases_plan):
    definidas = [f for f in fases_plan if f["estado"] != "sin_hf"]
    if not definidas:
        return ("El admin aún no define las horas de cada fase de esta asignatura "
                "(Administración → Catálogos → Asignaturas).")
    pendiente = next((f for f in definidas if f["estado"] == "pendiente"), None)
    if pendiente is None:
        return f"Las {len(definidas)} fases están cubiertas." if len(definidas) == len(FASES) else \
            "Las fases con horas definidas están cubiertas."
    anterior = next((f for f in reversed(definidas) if f["fase"] < pendiente["fase"]), None)
    if anterior and anterior["estado"] in ("cubierta", "excedida"):
        return (f"Fase {anterior['fase']} cubierta: puedes seguir con la fase {pendiente['fase']} "
                f"(faltan {_n(pendiente['faltan'])} h).")
    return f"Fase {pendiente['fase']}: faltan {_n(pendiente['faltan'])} h por planificar."


def avance(profesor_id):
    """[{plan_id, asignatura, anio, cursos, fases, sin_duracion, aviso, avisos_exceso}] por plan anual."""
    resultado = []
    for p in planes.listar(profesor_id):
        hf = consultar("SELECT a.horas_fase1, a.horas_fase2, a.horas_fase3, a.horas_fase4 FROM plan_anual pa "
                       "JOIN asignatura_modulo a ON a.id = pa.asignatura_modulo_id WHERE pa.id = %s", (p["id"],))[0]
        horas_fase = {n: float(hf[f"horas_fase{n}"]) if hf[f"horas_fase{n}"] is not None else None for n in FASES}
        fases_plan, sin_duracion = _fases_del_plan(p["id"], horas_fase)
        resultado.append({
            "plan_id": p["id"], "asignatura": p["asignatura"], "anio": p["anio"], "cursos": p["cursos"],
            "fases": fases_plan, "sin_duracion": sin_duracion, "aviso": _aviso(fases_plan),
            "avisos_exceso": [f"Fase {f['fase']}: te pasaste {_n(f['exceso'])} h." for f in fases_plan
                              if f["estado"] == "excedida"],
        })
    return resultado


# --- Aviso en la duración de una EPPA (A01) -------------------------------------------------------

def linea(duracion, hf, otras):
    """Qué pasa con la fase si esta EPPA dura `duracion` h (mismas frases que eppa_fase.js)."""
    if hf is None or not duracion:
        return ""
    duracion = _num(duracion)
    total = otras + duracion
    e = estado(total, hf)
    if e == "pendiente":
        return f"Con {_n(duracion)} h, quedarían {_n(hf - total)} h por planificar en la fase."
    if e == "cubierta":
        return f"Con {_n(duracion)} h, cubres la fase."
    return f"Con {_n(duracion)} h, te pasarías {_n(total - hf)} h de la fase."


def para_eppa(eppa):
    """{fase, hf, otras, queda, texto, linea}: horas de la fase de la EPPA que le quedan a ella.

    `otras` suma la duración de las demás EPPA del mismo plan anual y período (las sin duración no suman).
    """
    n = eppa["periodo"]
    fila = consultar("SELECT horas_fase1, horas_fase2, horas_fase3, horas_fase4 FROM asignatura_modulo "
                     "WHERE id = %s", (eppa["asignatura_modulo_id"],))
    valor = fila[0].get(f"horas_fase{n}") if fila else None
    hf = float(valor) if valor is not None else None
    otras = _num(consultar(
        "SELECT COALESCE(SUM(duracion_horas), 0) AS h FROM eppa "
        "WHERE plan_anual_id = %s AND periodo = %s AND id <> %s",
        (eppa["plan_anual_id"], n, eppa["id"]))[0]["h"])
    queda = max(0, round(hf - otras, 2)) if hf is not None else None
    if hf is None:
        texto = f"El admin aún no define las horas de la fase {n} de esta asignatura."
    elif otras == 0:
        texto = f"Es la primera EPPA de esta fase: le quedan hasta {_n(hf)} h."
    elif estado(otras, hf) != "pendiente":
        texto = f"Tus otras EPPA de esta fase ya suman {_n(otras)} h de {_n(hf)} h."
    else:
        texto = (f"Fase {n}: {_n(hf)} h. Tus otras EPPA de esta fase suman {_n(otras)} h: "
                 f"a esta le quedan hasta {_n(queda)} h.")
    return {"fase": n, "hf": hf, "otras": otras, "queda": queda, "texto": texto,
            "linea": linea(eppa["duracion_horas"], hf, otras)}
