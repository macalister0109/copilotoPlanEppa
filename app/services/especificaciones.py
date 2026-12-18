"""Tabla de especificaciones de un instrumento (W03), sin IA: qué OA evalúa cada ítem y cuánto pesa.

`calcular(tipo, contenido, oas, umbral)`, con `oas` = [(código, texto)] de la sección F, devuelve:
- `filas`: una por OA, en el orden de F; después, los códigos que no están en F y, al final, «Sin OA asignado».
  Cada fila trae los números de sus ítems, sus indicadores (sin repetir), el puntaje (Fraction) y el porcentaje.
- `total` (= instrumentos.puntaje_maximo) y `avisos`.

Los porcentajes salen de fracciones exactas y se redondean a un decimal por el método del mayor resto: la
columna suma exactamente 100,0 %.
"""
import math
from fractions import Fraction

from . import ia
from . import instrumentos as ins

UMBRAL_POR_DEFECTO = 50
UMBRAL_MINIMO, UMBRAL_MAXIMO = 10, 100
SIN_OA = "Sin OA asignado"


def umbral():
    """% del puntaje sobre el que un OA «concentra» el instrumento (config `instrumento_umbral_oa`)."""
    valor = str(ia.leer_config("instrumento_umbral_oa", UMBRAL_POR_DEFECTO)).strip()
    if valor.isdigit() and UMBRAL_MINIMO <= int(valor) <= UMBRAL_MAXIMO:
        return int(valor)
    return UMBRAL_POR_DEFECTO


def _decimal(decimas):
    """1000 décimas → «100,0»."""
    return f"{decimas // 10},{decimas % 10}"


def _porcentajes(puntajes, total):
    """Décimas de % por fila (enteros que suman 1000), por el método del mayor resto."""
    if not total:
        return [0] * len(puntajes)
    exactos = [p * 1000 / total for p in puntajes]
    base = [math.floor(x) for x in exactos]
    faltan = 1000 - sum(base)
    orden = sorted(range(len(exactos)), key=lambda i: (-(exactos[i] - base[i]), i))
    for i in orden[:faltan]:
        base[i] += 1
    return base


def _numero_es(valor):
    return f"{valor:g}".replace(".", ",")


def calcular(tipo, contenido, oas, umbral=UMBRAL_POR_DEFECTO):
    textos = dict(oas)
    grupos = {}
    for n, fila in enumerate(ins.filas(tipo, contenido), 1):
        codigo = (fila.get("oa") or "").strip() or None
        g = grupos.setdefault(codigo, {"numeros": [], "indicadores": [], "puntaje": Fraction(0)})
        g["numeros"].append(n)
        etiqueta = (fila.get("criterio") or fila.get("indicador") or "").strip()
        if etiqueta and etiqueta not in g["indicadores"]:
            g["indicadores"].append(etiqueta)
        g["puntaje"] += ins.puntaje_fila(tipo, contenido, fila)
    codigos = ([c for c, _ in oas if c in grupos] + [c for c in grupos if c is not None and c not in textos]
               + ([None] if None in grupos else []))
    total = sum((grupos[c]["puntaje"] for c in codigos), Fraction(0))
    decimas = _porcentajes([grupos[c]["puntaje"] for c in codigos], total)
    filas = [{"codigo": c, "nombre": c or SIN_OA, "texto": textos.get(c, ""), **grupos[c],
              "porcentaje": _decimal(d), "decimas": d} for c, d in zip(codigos, decimas)]

    avisos = [f"El {c} no tiene ningún ítem en este instrumento." for c, _ in oas if c not in grupos]
    avisos += [f"El {c} no está en la sección F de esta EPPA." for c in codigos if c and c not in textos]
    if len(oas) > 1:  # con un solo OA en F, que lo concentre todo es lo esperable
        avisos += [f"El {f['codigo']} concentra el {f['porcentaje']} % del puntaje (más del {umbral} %)."
                   for f in filas if f["codigo"] and f["decimas"] > umbral * 10]
    if None in grupos:
        n = len(grupos[None]["numeros"])
        avisos.append(f"{n} ítem{'s' if n != 1 else ''} no indica{'n' if n != 1 else ''} qué OA evalúa{'n' if n != 1 else ''}: "
                      "asígnalo al editar el instrumento.")
    return {"filas": filas, "total": ins.puntaje_maximo(tipo, contenido), "total_porcentaje": "100,0" if filas else "0,0",
            "total_texto": _numero_es(ins.puntaje_maximo(tipo, contenido)), "avisos": avisos}
