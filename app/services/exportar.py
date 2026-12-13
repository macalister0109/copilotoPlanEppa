"""Exportación de la EPPA en el orden del formato oficial A–M (T32; el Word llega en T33).

`armar_eppa_a_m` es la única fuente del contenido: la usan el texto de "Copiar EPPA" y el
relleno del Word, así ambos salen siempre en el mismo orden y con lo mismo (spec 6.4).
Cada cuadro es {letra, titulo, parrafos}: un párrafo por línea, como irán en el Word.
"""
from ..db import consultar
from ..eppa import listas
from ..eppa import modelo as m
from ..eppa import secciones as sec

# Los 13 cuadros del Word oficial, en orden (T33 los ubica por estos títulos).
CUADROS = (
    ("A", "Datos"), ("B", "Título"), ("C", "Duración"), ("D", "Estrategia de enseñanza"),
    ("E", "Descripción"), ("F", "Contenidos Mineduc"), ("G", "Énfasis colegial"),
    ("H", "Meta de aprendizaje"), ("I", "Metas parciales de aprendizaje"), ("J", "Actividades"),
    ("K", "Evaluaciones"), ("L", "Materiales pedagógicos"), ("M", "Anexos pedagógicos"),
)
NIVELES = {1: "Primero Medio", 2: "Segundo Medio", 3: "Tercero Medio", 4: "Cuarto Medio"}
SIN_COMPLETAR = "(sin completar)"


def _lineas(texto):
    """Un párrafo por línea no vacía (lo que el docente escribió con Enter)."""
    return [linea.strip() for linea in (texto or "").splitlines() if linea.strip()]


def _numerados(items):
    """Lista numerada; si un ítem tiene varias líneas, la primera lleva el número."""
    parrafos = []
    for n, texto in enumerate(items, 1):
        lineas = _lineas(texto) or [""]
        parrafos.append(f"{n}. {lineas[0]}".rstrip())
        parrafos.extend(lineas[1:])
    return parrafos


def _con_etiqueta(etiqueta, texto):
    lineas = _lineas(texto)
    return [f"{etiqueta}: {lineas[0]}", *lineas[1:]] if lineas else []


def _chips(valor):
    return ", ".join(sec.lista_json(valor))


def _datos(eppa):
    nombres = ", ".join(d["nombre"] for d in m.docentes(eppa["id"]))  # el responsable primero
    cursos = consultar("SELECT c.nivel, c.letra FROM eppa_curso ec JOIN curso c ON c.id = ec.curso_id "
                       "WHERE ec.eppa_id = %s ORDER BY c.nivel, c.letra", (eppa["id"],))
    niveles = ", ".join(NIVELES.get(n, f"{n}° Medio") for n in sorted({c["nivel"] for c in cursos}))
    return [f"NOMBRE PROFESOR: {nombres}", f"ASIGNATURA: {eppa['asignatura']}",
            f"NIVEL: {niveles}", "CURSO: " + ", ".join(c["letra"] for c in cursos)]


def _oa(eppa):
    filas = consultar(
        "SELECT o.codigo AS oa_codigo, o.texto AS oa_texto, ae.codigo AS ae_codigo, ae.texto AS ae_texto "
        "FROM eppa_oa eo JOIN objetivo o ON o.id = eo.objetivo_id "
        "LEFT JOIN aprendizaje_esperado ae ON ae.id = eo.aprendizaje_esperado_id "
        "WHERE eo.eppa_id = %s ORDER BY o.orden, o.id, ae.orden, ae.id", (eppa["id"],))
    parrafos, ultimo = [], None
    for f in filas:
        if f["oa_codigo"] != ultimo:
            parrafos.append(f"{f['oa_codigo']}: {f['oa_texto']}")
            ultimo = f["oa_codigo"]
        if f["ae_codigo"]:
            parrafos.append(f"Aprendizaje Esperado {f['ae_codigo']}: {f['ae_texto']}")
    return parrafos + _con_etiqueta("Contenidos declarativos", eppa.get("contenido_declarativo"))


def _sello(eppa):
    parrafos = []
    if _chips(eppa.get("enfasis_sel")):
        parrafos.append("Énfasis colegial: " + _chips(eppa.get("enfasis_sel")))
    parrafos += _lineas(eppa.get("enfasis_detalle"))
    if _chips(eppa.get("rasgos_sel")):
        parrafos.append("Estilo marista: " + _chips(eppa.get("rasgos_sel")))
    parrafos += _lineas(eppa.get("sello_marista"))
    return parrafos + _con_etiqueta("Aprendizaje de todos", eppa.get("aprendizaje_de_todos"))


def _metas_actividades_evaluaciones(eppa):
    metas = listas.filas(listas.LISTAS["i"], eppa["id"])
    num_meta = {x["id"]: n for n, x in enumerate(metas, 1)}
    acts = listas.filas(listas.LISTAS["j"], eppa["id"])
    num_act = {x["id"]: n for n, x in enumerate(acts, 1)}
    evals = listas.filas(listas.LISTAS["k"], eppa["id"])

    def actividad(a):
        extra = [f"meta parcial {num_meta[a['meta_parcial_id']]}"] if a["meta_parcial_id"] in num_meta else []
        extra += [f"{a['horas']} h"] if a["horas"] else []
        lineas = _lineas(a["descripcion"]) or [""]
        lineas[0] += f" ({' · '.join(extra)})" if extra else ""
        return "\n".join(lineas)

    def evaluacion(e):
        partes = [listas.PROPOSITOS.get(e["proposito"], e["proposito"] or ""), e["instrumento"] or ""]
        if e["actividad_id"] in num_act:
            partes.append(f"actividad {num_act[e['actividad_id']]}")
        texto = " · ".join(p for p in partes if p)
        return texto + (f": {e['que_evalua']}" if e.get("que_evalua") else "")

    return (_numerados(x["texto"] for x in metas), _numerados(actividad(a) for a in acts),
            _numerados(evaluacion(e) for e in evals))


def armar_eppa_a_m(eppa):
    """Los 13 cuadros del formato oficial con su contenido, en orden A–M."""
    metas, actividades, evaluaciones = _metas_actividades_evaluaciones(eppa)
    horas = eppa.get("duracion_horas")
    contenido = {
        "A": _datos(eppa),
        "B": _lineas(eppa.get("titulo")),
        "C": [f"{horas} horas pedagógicas"] if horas else [],
        "D": ([_chips(eppa.get("estrategias_sel"))] if _chips(eppa.get("estrategias_sel")) else [])
             + _lineas(eppa.get("estrategia")),
        "E": _lineas(eppa.get("descripcion")),
        "F": _oa(eppa),
        "G": _sello(eppa),
        "H": _lineas(eppa.get("meta")) + _con_etiqueta("Tarea auténtica", eppa.get("tarea_autentica")),
        "I": metas, "J": actividades, "K": evaluaciones,
        "L": _lineas(eppa.get("materiales")),
        "M": _lineas(eppa.get("anexos")),
    }
    return [{"letra": letra, "titulo": titulo, "parrafos": contenido[letra]} for letra, titulo in CUADROS]


def encabezado(eppa):
    numero = f"EPPA {eppa['numero']:02d}" if eppa.get("numero") else "EPPA"
    return f"{numero} · {eppa['asignatura']} · {eppa['anio']} · Período {eppa['periodo']}"


def texto_a_m(eppa, cuadros):
    """Texto plano (sin markdown) para pegar en un correo o en otro documento."""
    bloques = [encabezado(eppa)]
    for c in cuadros:
        bloques.append(f"{c['letra']} · {c['titulo']}\n" + ("\n".join(c["parrafos"]) or SIN_COMPLETAR))
    return "\n\n".join(bloques) + "\n"
