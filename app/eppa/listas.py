"""Secciones I, J y K (T25): metas parciales, actividades y evaluaciones enlazadas.

Se guardan como filas (spec 3) para que la revisión pueda verificar los enlaces:
actividad → meta parcial y evaluación → actividad. Las filas conservan su id al editarse,
así los enlaces de otras secciones no se pierden.

El formulario manda una fila por índice: `id-N` (vacío si es nueva) y los campos `campo-N`.
Todos los botones guardan: "+ Agregar" guarda y muestra una fila vacía; `borrar:N` guarda
sin esa fila. Una fila nueva vacía se ignora; una existente que se vacía se borra.
"""
import re
from dataclasses import dataclass

from .. import horas
from ..db import consultar, consultar_uno, transaccion

MAX_TEXTO = 10000
PROPOSITOS = {"diagnostica": "Diagnóstica", "formativa": "Formativa", "sumativa": "Sumativa"}
_CLAVE = re.compile(r"^id-(\d+)$")
_BORRAR = re.compile(r"^borrar:(\d+)$")


class FormularioInvalido(ValueError):
    """Ids, enlaces u opciones que no corresponden a esta EPPA (400)."""


@dataclass(frozen=True)
class Lista:
    slug: str
    letra: str
    tabla: str
    campos: tuple          # columnas, en el orden de los parámetros
    nombre: str            # "Meta", "Actividad", "Evaluación"
    ordenada: bool = True  # tiene columna `orden`


LISTAS = {
    "i": Lista("i", "I", "eppa_meta_parcial", ("texto",), "Meta parcial"),
    "j": Lista("j", "J", "eppa_actividad", ("descripcion", "meta_parcial_id", "horas"), "Actividad"),
    "k": Lista("k", "K", "eppa_evaluacion", ("proposito", "instrumento", "actividad_id", "que_evalua"),
               "Evaluación", ordenada=False),
}

# SQL armado una vez con nombres de tabla y columna constantes; los valores van como parámetros.
_SQL = {}
for _l in LISTAS.values():
    _cols = _l.campos + (("orden",) if _l.ordenada else ())
    _SQL[_l.slug] = {
        "select": "SELECT id, " + ", ".join(_l.campos) + " FROM " + _l.tabla + " WHERE eppa_id = %s ORDER BY "
                  + ("orden, id" if _l.ordenada else "id"),
        "insert": "INSERT INTO " + _l.tabla + " (eppa_id, " + ", ".join(_cols) + ") VALUES (%s"
                  + ", %s" * len(_cols) + ")",
        "update": "UPDATE " + _l.tabla + " SET " + ", ".join(c + " = %s" for c in _cols)
                  + " WHERE id = %s AND eppa_id = %s",
        "delete": "DELETE FROM " + _l.tabla + " WHERE id = %s AND eppa_id = %s",
    }


def filas(lista, eppa_id):
    return consultar(_SQL[lista.slug]["select"], (eppa_id,))


def opciones(lista, eppa):
    """Lo que necesitan los selectores de la sección."""
    if lista.slug == "j":
        metas = filas(LISTAS["i"], eppa["id"])
        return {"metas": [(m["id"], f"Meta {i}: {_corto(m['texto'])}") for i, m in enumerate(metas, 1)]}
    if lista.slug == "k":
        acts = filas(LISTAS["j"], eppa["id"])
        instrumentos = [f["texto"] for f in consultar(
            "SELECT texto FROM catalogo_opcion WHERE tipo = 'instrumento' AND activo ORDER BY orden, texto")]
        usados = [e["instrumento"] for e in filas(lista, eppa["id"]) if e["instrumento"] not in instrumentos]
        return {"actividades": [(a["id"], f"Actividad {i}: {_corto(a['descripcion'])}")
                                for i, a in enumerate(acts, 1)],
                "instrumentos": instrumentos + sorted(set(usados)), "propositos": PROPOSITOS}
    return {}


def _corto(texto, n=70):
    texto = " ".join((texto or "").split())
    return texto if len(texto) <= n else texto[: n - 1] + "…"


def _id_o_none(valor, validos):
    """'' → None; un id de `validos` → int; cualquier otra cosa → FormularioInvalido."""
    valor = (valor or "").strip()
    if not valor:
        return None
    if not valor.isdigit() or int(valor) not in validos:
        raise FormularioInvalido(valor)
    return int(valor)


def leer(lista, form, eppa, opciones_lista):
    """(filas, errores). Cada fila: {'id': int|None, campo: valor}. Aplica `accion=borrar:N`."""
    existentes = {f["id"] for f in filas(lista, eppa["id"])}
    indices = indices_del_formulario(form)
    borrar = _BORRAR.match(form.get("accion", ""))
    if borrar:
        indices = [i for i in indices if i != int(borrar.group(1))]
    leidas, errores = [], []
    for i in indices:
        fila_id = _id_o_none(form.get(f"id-{i}"), existentes)
        valores = {c: (form.get(f"{_nombre_campo(c)}-{i}") or "").strip() for c in lista.campos}
        fila, error = _validar(lista, valores, opciones_lista, len(leidas) + 1)
        if fila is None:      # fila vacía: si existía, se borra al guardar
            continue
        if error:
            errores.append(error)
        leidas.append({"id": fila_id, "indice": i, **fila})
    return leidas, errores


def indices_del_formulario(form):
    return sorted(int(m.group(1)) for m in map(_CLAVE.match, form) if m)


def _nombre_campo(columna):
    return {"meta_parcial_id": "meta", "actividad_id": "actividad"}.get(columna, columna)


def _validar(lista, v, op, n):
    """(fila o None si está vacía, mensaje de error o None)."""
    if lista.slug == "i":
        if not v["texto"]:
            return None, None
        error = f"Meta parcial {n}: el texto es muy largo." if len(v["texto"]) > MAX_TEXTO else None
        return {"texto": v["texto"]}, error
    if lista.slug == "j":
        if not any(v.values()):
            return None, None
        fila = {"descripcion": v["descripcion"],
                "meta_parcial_id": _id_o_none(v["meta_parcial_id"], {m for m, _ in op["metas"]}),
                "horas": horas.leer(v["horas"]) or v["horas"] or None}  # texto tal cual si es inválido
        if not v["descripcion"]:
            return fila, f"Actividad {n}: describe la actividad."
        if len(v["descripcion"]) > MAX_TEXTO:
            return fila, f"Actividad {n}: la descripción es muy larga."
        if v["horas"] and horas.leer(v["horas"]) is None:
            return fila, (f"Actividad {n}: revisa las horas (un número mayor que 0 y hasta {horas.MAXIMO}, "
                          "con hasta 2 decimales).")
        return fila, None
    # k
    if not any(v.values()):
        return None, None
    if v["proposito"] and v["proposito"] not in op["propositos"]:
        raise FormularioInvalido(v["proposito"])
    if v["instrumento"] and v["instrumento"] not in op["instrumentos"]:
        raise FormularioInvalido(v["instrumento"])
    fila = {"proposito": v["proposito"], "instrumento": v["instrumento"],
            "actividad_id": _id_o_none(v["actividad_id"], {a for a, _ in op["actividades"]}),
            "que_evalua": v["que_evalua"]}
    if not v["proposito"]:
        return fila, f"Evaluación {n}: elige el propósito."
    if not v["instrumento"]:
        return fila, f"Evaluación {n}: elige el instrumento."
    if len(v["que_evalua"]) > MAX_TEXTO:
        return fila, f"Evaluación {n}: «qué se evalúa» es muy largo."
    return fila, None


def guardar(lista, eppa, leidas, usuario_id, version=None):
    """Reemplaza las filas de la sección en una transacción. False si la EPPA no está en borrador
    o `version` no es la actual. Las filas nuevas quedan con su `id` asignado."""
    sql = _SQL[lista.slug]
    with transaccion() as cur:
        if cur.execute(
            "UPDATE eppa SET seccion_actual = %s, actualizado_por = %s, version_edicion = version_edicion + 1 "
            "WHERE id = %s AND estado = 'borrador' AND (%s IS NULL OR version_edicion = %s)",
            (lista.letra, usuario_id, eppa["id"], version, version)
        ) != 1:
            return False
        cur.execute(sql["select"], (eppa["id"],))
        quedan = {f["id"] for f in leidas if f["id"]}
        for f in cur.fetchall():
            if f["id"] not in quedan:
                cur.execute(sql["delete"], (f["id"], eppa["id"]))
        for orden, fila in enumerate(leidas, 1):
            valores = [fila[c] or None for c in lista.campos] + ([orden] if lista.ordenada else [])
            if fila["id"]:
                cur.execute(sql["update"], (*valores, fila["id"], eppa["id"]))
            else:
                cur.execute(sql["insert"], (eppa["id"], *valores))
                fila["id"] = cur.lastrowid
    return True


def horas_resumen(eppa_id):
    fila = consultar_uno("SELECT COALESCE(SUM(horas), 0) AS total FROM eppa_actividad WHERE eppa_id = %s",
                         (eppa_id,))
    return fila["total"]
