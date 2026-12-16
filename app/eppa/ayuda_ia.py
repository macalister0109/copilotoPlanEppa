"""Ayuda de la IA por sección (T27): "Dame ideas" y "Revisa lo que escribí".

Arma el pedido con las capas de prompt de la sección (app/services/prompts.py) y, como DATOS,
la EPPA hasta ahora: asignatura, período y cursos, los OA/AE elegidos con su texto oficial (o los
del período según el plan, si aún no elige), el resto de las secciones y el texto actual de la
sección. La respuesta se muestra en un panel: nunca modifica el formulario.
"""
from .. import horas
from ..db import consultar
from ..services import ia, privacidad, prompts
from . import acuerdo as acu
from . import listas
from . import oa as f_oa
from . import secciones as sec

ACCIONES = ("ideas", "revisar")


def _oa_elegidos(eppa_id):
    filas = consultar(
        "SELECT o.codigo AS oa_codigo, o.texto AS oa_texto, ae.codigo AS ae_codigo, ae.texto AS ae_texto "
        "FROM eppa_oa eo JOIN objetivo o ON o.id = eo.objetivo_id "
        "LEFT JOIN aprendizaje_esperado ae ON ae.id = eo.aprendizaje_esperado_id "
        "WHERE eo.eppa_id = %s ORDER BY o.orden, o.id, ae.orden, ae.id", (eppa_id,))
    return _texto_oa([(f["oa_codigo"], f["oa_texto"], f["ae_codigo"], f["ae_texto"]) for f in filas])


def _oa_del_periodo(eppa):
    filas = [o for o in f_oa.opciones(eppa) if eppa["periodo"] in o["periodos"]]
    return _texto_oa([(o["oa_codigo"], o["oa_texto"], o["codigo"] if o["ae_id"] else None,
                       o["texto"] if o["ae_id"] else None) for o in filas])


def _texto_oa(filas):
    lineas, ultimo = [], None
    for oa_codigo, oa_texto, ae_codigo, ae_texto in filas:
        if oa_codigo != ultimo:
            lineas.append(f"{oa_codigo}: {oa_texto}")
            ultimo = oa_codigo
        if ae_codigo:
            lineas.append(f"  - {ae_codigo}: {ae_texto}")
    return "\n".join(lineas)


def _lista(textos):
    return "\n".join(f"{n}. {t}" for n, t in enumerate(textos, 1))


def _chips(valor):
    return ", ".join(sec.lista_json(valor))


def datos(eppa, seccion):
    """Diccionario ordenado para la parte DATOS del prompt."""
    metas = listas.filas(listas.LISTAS["i"], eppa["id"])
    num_meta = {m["id"]: n for n, m in enumerate(metas, 1)}
    acts = listas.filas(listas.LISTAS["j"], eppa["id"])
    num_act = {a["id"]: n for n, a in enumerate(acts, 1)}
    evals = listas.filas(listas.LISTAS["k"], eppa["id"])
    elegidos = _oa_elegidos(eppa["id"])
    d = {
        "Asignatura o módulo": f"{eppa['asignatura']} ({eppa['tipo']})",
        "Año": eppa["anio"],
        "Período": eppa["periodo"],
        "Cursos": eppa.get("cursos"),
    }
    # Acuerdos de alcance: la línea va solo si hay texto (un "(sin completar)" confundiría a la IA).
    if eppa.get("nota_alcance_asignatura"):
        d["Acuerdo de alcance de la asignatura"] = eppa["nota_alcance_asignatura"]
    if eppa.get("acuerdo_alcance"):
        d["Acuerdo de alcance"] = eppa["acuerdo_alcance"]
    if elegidos:
        d["OA y aprendizajes esperados elegidos (texto oficial)"] = elegidos
    else:
        d["OA del período según el plan (aún no elige en F)"] = _oa_del_periodo(eppa)
    d.update({
        "Contenidos declarativos (F.2)": eppa.get("contenido_declarativo"),
        "Título (B)": eppa.get("titulo"),
        "Duración (C)": f"{horas.texto(eppa['duracion_horas'])} horas pedagógicas" if eppa.get("duracion_horas") else None,
        "Meta de aprendizaje (H)": eppa.get("meta"),
        "Tarea auténtica (H)": eppa.get("tarea_autentica"),
        "Metas parciales (I)": _lista(m["texto"] for m in metas),
        "Estrategias (D)": "\n".join(x for x in (_chips(eppa.get("estrategias_sel")), eppa.get("estrategia")) if x),
        "Actividades (J)": _lista(
            a["descripcion"] + "".join([
                f" (meta parcial {num_meta[a['meta_parcial_id']]})" if a["meta_parcial_id"] in num_meta
                else " (sin meta parcial)",
                f" [{horas.texto(a['horas'])} h]" if a["horas"] else ""]) for a in acts),
        "Evaluaciones (K)": _lista(
            " · ".join(x for x in (listas.PROPOSITOS.get(e["proposito"], e["proposito"]), e["instrumento"],
                                   f"actividad {num_act[e['actividad_id']]}" if e["actividad_id"] in num_act
                                   else "sin actividad", e["que_evalua"]) if x) for e in evals),
        "Énfasis colegial (G)": "\n".join(x for x in (_chips(eppa.get("enfasis_sel")), eppa.get("enfasis_detalle")) if x),
        "Rasgos del estilo marista (G)": _chips(eppa.get("rasgos_sel")),
        "Sello marista (G)": eppa.get("sello_marista"),
        "Aprendizaje de todos (G)": eppa.get("aprendizaje_de_todos"),
        "Descripción (E)": eppa.get("descripcion"),
        "Materiales (L)": eppa.get("materiales"),
        "Anexos (M)": eppa.get("anexos"),
    })
    # Eventos de aprendizaje (formato EPA): solo si hay texto o si es la sección que se trabaja, para no
    # alargar el prompt de las demás con cuatro «(sin completar)».
    for campo in sec.POR_SLUG["v"].campos:
        if seccion.slug == "v" or eppa.get(campo.nombre):
            d[f"{campo.etiqueta} (V)"] = eppa.get(campo.nombre)
    d["Sección a trabajar"] = seccion.tag
    return d


# Lo que no escribió el docente (datos del sistema y textos oficiales) no se revisa en T28. Tampoco
# título, materiales ni anexos: ahí van nombres de software, guías y "Tu Primer Sistema" (T06).
_NO_REVISAR = {"Asignatura o módulo", "Año", "Período", "Cursos", "Sección a trabajar",
               "Título (B)", "Materiales (L)", "Anexos (M)",
               "Acuerdo de alcance de la asignatura",
               "OA y aprendizajes esperados elegidos (texto oficial)",
               "OA del período según el plan (aún no elige en F)"}


_OFICIALES = ("OA y aprendizajes esperados elegidos (texto oficial)",
              "OA del período según el plan (aún no elige en F)")


def textos_oficiales(datos_eppa):
    """Los textos oficiales (OA y AE con su código) que van en DATOS: las citas deben salir de aquí."""
    return [datos_eppa[k] for k in _OFICIALES if datos_eppa.get(k)]


def datos_de_estudiantes(eppa, seccion):
    """Posibles RUT o nombres de estudiantes en lo que escribió el docente (T28)."""
    texto = "\n".join(str(v) for k, v in datos(eppa, seccion).items() if k not in _NO_REVISAR and v)
    return privacidad.detectar(texto)


def armar_pedido(eppa, seccion, accion, usuario_id):
    """Pedido de IA para la sección. Lanza prompts.FaltaPlantilla si falta una capa activa."""
    d = datos(eppa, seccion)
    texto, versiones = prompts.armar(accion, seccion=sec.LETRAS_IA[seccion.slug], tipo=eppa["tipo"], datos=d)
    pedido = ia.armar_pedido(accion, texto, versiones=versiones)
    pedido.contexto = {"usuario_id": usuario_id, "eppa_id": eppa["id"], "seccion": seccion.slug}
    pedido.terminos_excluidos = acu.terminos(eppa)
    pedido.textos_oficiales = textos_oficiales(d)
    return pedido
