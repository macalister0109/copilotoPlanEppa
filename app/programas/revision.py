"""Revisión editable de lo extraído (T18a).

El formulario usa nombres planos con índices, que se vuelven a armar como el JSON de
extracción:
  EMTP: modulo · o-<i>-(codigo|tipo|texto) · o-<i>-ae-<j>-(codigo|texto)
        · o-<i>-ae-<j>-c-<k>-(codigo|texto) · sug-<k>
  FG:   asignatura · nivel · unidad · o-<i>-(codigo|tipo|texto) · o-<i>-ind-<k>
        · act-<k>-(titulo|resumen)
Agregar y borrar filas se hace con botones del formulario (`accion=agregar:o-0-ae`,
`accion=borrar:o-0-ae-1`): funciona sin JS y no guarda hasta pulsar "Guardar".
"""
import re

_OA = re.compile(r"^o-(\d+)-(codigo|tipo|texto)$")
_AE = re.compile(r"^o-(\d+)-ae-(\d+)-(codigo|texto)$")
_CRIT = re.compile(r"^o-(\d+)-ae-(\d+)-c-(\d+)-(codigo|texto)$")
_IND = re.compile(r"^o-(\d+)-ind-(\d+)$")
_SUG = re.compile(r"^sug-(\d+)$")
_ACT = re.compile(r"^act-(\d+)-(titulo|resumen)$")


def _limpio(valor):
    return " ".join((valor or "").split()) if "\n" not in (valor or "") else (valor or "").strip()


def _ordenar(por_indice):
    return [por_indice[i] for i in sorted(por_indice)]


def oa_vacio(tipo):
    hijos = {"aprendizajes_esperados": []} if tipo == "EMTP" else {"indicadores": []}
    return {"codigo": "", "tipo": "OA", "texto": "", **hijos}


def datos_desde_formulario(form, tipo):
    oas, sugerencias, actividades = {}, {}, {}

    def oa(i):
        return oas.setdefault(int(i), {"codigo": "", "tipo": "OA", "texto": "",
                                       "_ae": {}, "_ind": {}})

    def ae(i, j):
        return oa(i)["_ae"].setdefault(int(j), {"codigo": "", "texto": "", "_c": {}})

    for clave, valor in form.items():
        valor = _limpio(valor)
        if m := _OA.match(clave):
            oa(m[1])[m[2]] = valor
        elif m := _AE.match(clave):
            ae(m[1], m[2])[m[3]] = valor
        elif m := _CRIT.match(clave):
            ae(m[1], m[2])["_c"].setdefault(int(m[3]), {"codigo": None, "texto": ""})[m[4]] = \
                valor or (None if m[4] == "codigo" else "")
        elif m := _IND.match(clave):
            oa(m[1])["_ind"][int(m[2])] = valor
        elif m := _SUG.match(clave):
            sugerencias[int(m[1])] = valor
        elif m := _ACT.match(clave):
            actividades.setdefault(int(m[1]), {"titulo": "", "resumen": None})[m[2]] = \
                valor or (None if m[2] == "resumen" else "")

    objetivos = []
    for o in _ordenar(oas):
        base = {"codigo": o["codigo"], "tipo": o["tipo"], "texto": o["texto"]}
        if tipo == "EMTP":
            base["aprendizajes_esperados"] = [
                {"codigo": a["codigo"], "texto": a["texto"], "criterios": _ordenar(a["_c"])}
                for a in _ordenar(o["_ae"])]
        else:
            base["indicadores"] = _ordenar(o["_ind"])
        objetivos.append(base)

    if tipo == "EMTP":
        return {"modulo": _limpio(form.get("modulo")), "objetivos": objetivos,
                "sugerencias": _ordenar(sugerencias)}
    return {"asignatura": _limpio(form.get("asignatura")), "nivel": _limpio(form.get("nivel")),
            "unidad": _limpio(form.get("unidad")), "objetivos": objetivos,
            "actividades_sugeridas": _ordenar(actividades)}


def _vacio(*valores):
    return not any((v or "").strip() for v in valores)


def quitar_vacios(datos):
    """Quita las filas sin texto (y sin hijos con texto): las agregadas y no usadas."""
    objetivos = []
    for o in datos.get("objetivos", []):
        o = dict(o)
        if "aprendizajes_esperados" in o:
            aes = []
            for a in o["aprendizajes_esperados"]:
                criterios = [c for c in a.get("criterios", []) if not _vacio(c.get("codigo"), c.get("texto"))]
                if criterios or not _vacio(a.get("codigo"), a.get("texto")):
                    aes.append({**a, "criterios": criterios})
            o["aprendizajes_esperados"] = aes
            hijos = aes
        else:
            o["indicadores"] = [i for i in o.get("indicadores", []) if not _vacio(i)]
            hijos = o["indicadores"]
        if hijos or not _vacio(o.get("codigo"), o.get("texto")):
            objetivos.append(o)
    limpio = {**datos, "objetivos": objetivos}
    if "sugerencias" in datos:
        limpio["sugerencias"] = [s for s in datos["sugerencias"] if not _vacio(s)]
    if "actividades_sugeridas" in datos:
        limpio["actividades_sugeridas"] = [a for a in datos["actividades_sugeridas"]
                                           if not _vacio(a.get("titulo"), a.get("resumen"))]
    return limpio


_ACCION = re.compile(r"^(agregar|borrar):(o|sug|act)(?:-(\d+))?(?:-(ae|ind))?(?:-(\d+))?(?:-(c))?(?:-(\d+))?$")


def aplicar(datos, accion, tipo):
    """Agrega o borra una fila. ValueError si la acción no corresponde a una fila existente."""
    m = _ACCION.match(accion or "")
    if not m:
        raise ValueError(accion)
    op, raiz, i, sub, j, crit, k = m.groups()
    try:
        if raiz in ("sug", "act"):
            lista = datos["sugerencias" if raiz == "sug" else "actividades_sugeridas"]
            if op == "agregar" and i is None:
                lista.append("" if raiz == "sug" else {"titulo": "", "resumen": None})
            elif op == "borrar" and i is not None and sub is None:
                del lista[int(i)]
            else:
                raise ValueError(accion)
            return datos
        objetivos = datos["objetivos"]
        if i is None:
            if op != "agregar":
                raise ValueError(accion)
            objetivos.append(oa_vacio(tipo))
            return datos
        oa = objetivos[int(i)]
        if sub is None:
            if op != "borrar":
                raise ValueError(accion)
            del objetivos[int(i)]
        elif sub == "ind":
            if op == "agregar" and j is None:
                oa["indicadores"].append("")
            elif op == "borrar" and j is not None and crit is None:
                del oa["indicadores"][int(j)]
            else:
                raise ValueError(accion)
        elif j is None:
            if op != "agregar":
                raise ValueError(accion)
            oa["aprendizajes_esperados"].append({"codigo": "", "texto": "", "criterios": []})
        elif crit is None:
            if op != "borrar":
                raise ValueError(accion)
            del oa["aprendizajes_esperados"][int(j)]
        else:
            criterios = oa["aprendizajes_esperados"][int(j)]["criterios"]
            if op == "agregar" and k is None:
                criterios.append({"codigo": None, "texto": ""})
            elif op == "borrar" and k is not None:
                del criterios[int(k)]
            else:
                raise ValueError(accion)
    except (IndexError, KeyError) as exc:
        raise ValueError(accion) from exc
    return datos
