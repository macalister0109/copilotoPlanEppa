"""Sección F (T24): OA/AE de la EPPA, elegidos solo entre los del plan anual (spec S5, C14).

Se ofrecen primero los del período de la EPPA; los de otros períodos del plan van aparte y,
si se eligen, quedan con `fuera_de_periodo`. El texto oficial viene de la BD y no se edita.
Cada casilla vale "objetivo-ae" (ae = 0 cuando la fila es el OA, en FG).
"""
import re

from ..db import consultar, transaccion

_VALOR = re.compile(r"^(\d+)-(\d+)$")


def opciones(eppa):
    """[{'oa': {...}, 'aes': [{id, codigo, texto, valor, periodos}], 'valor', 'periodos'}] del plan.

    Cada OA aparece una vez; `periodos` lista los períodos del plan donde está esa fila.
    """
    filas = consultar(
        "SELECT po.periodo, o.id AS oa_id, o.codigo AS oa_codigo, o.texto AS oa_texto, "
        "ae.id AS ae_id, ae.codigo AS ae_codigo, ae.texto AS ae_texto "
        "FROM plan_anual_oa po JOIN objetivo o ON o.id = po.objetivo_id "
        "LEFT JOIN aprendizaje_esperado ae ON ae.id = po.aprendizaje_esperado_id "
        "WHERE po.plan_anual_id = %s ORDER BY o.orden, o.id, ae.orden, ae.id, po.periodo",
        (eppa["plan_anual_id"],))
    por_valor, orden = {}, []
    for f in filas:
        valor = f"{f['oa_id']}-{f['ae_id'] or 0}"
        if valor not in por_valor:
            por_valor[valor] = {"valor": valor, "oa_id": f["oa_id"], "oa_codigo": f["oa_codigo"],
                                "oa_texto": f["oa_texto"], "ae_id": f["ae_id"],
                                "codigo": f["ae_codigo"] or f["oa_codigo"],
                                "texto": f["ae_texto"] or f["oa_texto"], "periodos": []}
            orden.append(valor)
        por_valor[valor]["periodos"].append(f["periodo"])
    return [por_valor[v] for v in orden]


def separar(opciones_plan, periodo):
    """(del período, de otros períodos), cada una agrupada por OA: [{'oa_codigo','oa_texto','filas'}]."""
    def agrupar(filas):
        grupos = []
        for f in filas:
            if not grupos or grupos[-1]["oa_id"] != f["oa_id"]:
                grupos.append({"oa_id": f["oa_id"], "oa_codigo": f["oa_codigo"],
                               "oa_texto": f["oa_texto"], "filas": []})
            grupos[-1]["filas"].append(f)
        return grupos
    del_periodo = [o for o in opciones_plan if periodo in o["periodos"]]
    otros = [o for o in opciones_plan if periodo not in o["periodos"]]
    return agrupar(del_periodo), agrupar(otros)


def elegidos(eppa_id):
    return {f"{f['objetivo_id']}-{f['ae'] or 0}" for f in consultar(
        "SELECT objetivo_id, aprendizaje_esperado_id AS ae FROM eppa_oa WHERE eppa_id = %s", (eppa_id,))}


def leer(form, opciones_plan):
    """Valores marcados. ValueError si alguno no está en el plan (formulario manipulado → 400)."""
    validos = {o["valor"] for o in opciones_plan}
    marcados = set(form.getlist("oa"))
    if any(not _VALOR.match(v) or v not in validos for v in marcados):
        raise ValueError("OA fuera del plan")
    return marcados


def guardar(eppa, marcados, opciones_plan, contenido_declarativo, usuario_id, version=None):
    """Reemplaza F.1 y guarda F.2 en una transacción. None si la EPPA ya no está en borrador
    o `version` no es la actual; si no, los códigos elegidos de otro período (para el aviso)."""
    por_valor = {o["valor"]: o for o in opciones_plan}
    fuera = []
    with transaccion() as cur:
        filas = cur.execute(
            "UPDATE eppa SET contenido_declarativo = %s, seccion_actual = 'F', actualizado_por = %s, "
            "version_edicion = version_edicion + 1 WHERE id = %s AND estado = 'borrador' "
            "AND (%s IS NULL OR version_edicion = %s)",
            (contenido_declarativo or None, usuario_id, eppa["id"], version, version))
        if filas != 1:
            return None
        cur.execute("DELETE FROM eppa_oa WHERE eppa_id = %s", (eppa["id"],))
        for valor in [o["valor"] for o in opciones_plan if o["valor"] in marcados]:
            o = por_valor[valor]
            otro = eppa["periodo"] not in o["periodos"]
            if otro:
                fuera.append(o["codigo"])
            cur.execute("INSERT INTO eppa_oa (eppa_id, objetivo_id, aprendizaje_esperado_id, fuera_de_periodo) "
                        "VALUES (%s, %s, %s, %s)", (eppa["id"], o["oa_id"], o["ae_id"], otro))
    return fuera
