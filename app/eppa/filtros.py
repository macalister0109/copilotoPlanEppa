"""Filtros de «Mis EPPA» (R07): año, período, asignatura o módulo y estado, en la URL (GET) para compartir el
enlace. Las opciones salen de las EPPA del propio docente; un valor que no está entre ellas se ignora.
No cambia permisos: filtra la misma lista de siempre (solo las EPPA donde el usuario es docente)."""

ESTADOS = {"borrador": "Borrador", "cerrada": "Cerrada"}
CAMPOS = ("anio", "periodo", "asignatura", "estado")


def opciones(eppas):
    return {
        "anio": sorted({e["anio"] for e in eppas}, reverse=True),
        "periodo": sorted({e["periodo"] for e in eppas}),
        "asignatura": sorted({e["asignatura"] for e in eppas}),
        "estado": [x for x in ESTADOS if any(e["estado"] == x for e in eppas)],
    }


def aplicar(eppas, args):
    """(EPPA filtradas, opciones de cada filtro, {campo: valor elegido válido})."""
    ops = opciones(eppas)
    elegidos = {}
    for campo in CAMPOS:
        valor = (args.get(campo) or "").strip()
        if valor and valor in {str(o) for o in ops[campo]}:
            elegidos[campo] = valor
    filtradas = [e for e in eppas if all(str(e[c]) == v for c, v in elegidos.items())]
    return filtradas, ops, elegidos
