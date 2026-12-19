"""Ayuda de la IA por sección (T27): "Dame ideas" y "Revisa lo que escribí".

Arma el pedido con las capas de prompt de la sección (app/services/prompts.py) y, como DATOS,
la EPPA hasta ahora: asignatura, período y cursos, los OA/AE elegidos con su texto oficial (o los
del período según el plan, si aún no elige), el resto de las secciones y el texto actual de la
sección. La respuesta se muestra en un panel: nunca modifica el formulario.
"""
import json
import re
from dataclasses import dataclass

from .. import horas
from ..db import consultar
from ..services import ia, privacidad, prompts
from . import acuerdo as acu
from . import eventos
from . import listas
from . import oa as f_oa
from . import repartir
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


def _texto_actividad(a, num_meta):
    return a["descripcion"] + "".join([
        f" (meta parcial {num_meta[a['meta_parcial_id']]})" if a["meta_parcial_id"] in num_meta
        else " (sin meta parcial)",
        f" [{horas.texto(a['horas'])} h]" if a["horas"] else ""])


def _texto_evaluacion(e, num_act):
    return " · ".join(x for x in (listas.PROPOSITOS.get(e["proposito"], e["proposito"]), e["instrumento"],
                                  f"actividad {num_act[e['actividad_id']]}" if e["actividad_id"] in num_act
                                  else "sin actividad", e["que_evalua"]) if x)


def datos(eppa, seccion, a_trabajar=None):
    """Diccionario ordenado para la parte DATOS del prompt. `a_trabajar`: el de `campo_a_trabajar` (N01)."""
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
        "Actividades (J)": _lista(_texto_actividad(a, num_meta) for a in acts),
        "Evaluaciones (K)": _lista(_texto_evaluacion(e, num_act) for e in evals),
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
    if seccion.slug == "v":  # W02: los eventos se reparten en las horas de toda la unidad
        d["Horas de las actividades (J)"] = eventos.resumen_horas(acts) or None
    d["Sección a trabajar"] = seccion.tag
    if a_trabajar:
        letras = "/".join(sec.LETRAS_IA[seccion.slug])
        nombre = a_trabajar.nombre if a_trabajar.fila else f"«{a_trabajar.nombre}»"
        d["Campo a trabajar"] = (f"{nombre} (sección {letras})\n"
                                 f"Lo que tiene escrito: {a_trabajar.texto or SIN_TEXTO}")
    return d


# --- N01: el campo donde está el cursor -----------------------------------------------

SIN_TEXTO = "(vacío)"
_FILA = re.compile(r"^([a-z_]+)-(\d+)$")


@dataclass(frozen=True)
class CampoATrabajar:
    nombre: str          # «Cómo se viven en la unidad», «Actividad 3», «Meta parcial 2 (nueva)»
    texto: str = ""      # lo que ya tiene escrito
    fila: bool = False   # fila de I, J o K
    relacion: str = ""   # con qué debe ser coherente la fila («la meta parcial 2»)
    clave: str = ""      # nombre del campo en el formulario (campos simples), p. ej. «sello_marista»
    tipo: str = ""       # tipo del Campo: «area», «texto», «chips», «horas»
    maximo: int = 0      # largo máximo de un campo corto («texto», p. ej. el título: 200)


def _fila_a_trabajar(eppa, lista, n):
    """Fila n (desde 0) de la lista. La que sigue a la última es la fila nueva; más allá, None."""
    filas = listas.filas(lista, eppa["id"])
    if n > len(filas):
        return None
    if n == len(filas):
        return CampoATrabajar(f"{lista.nombre} {n + 1} (nueva)", fila=True,
                              relacion="la meta de aprendizaje" if lista.slug == "i" else "")
    f = filas[n]
    # W09a: una fila que ya existe es destino de «Dame ideas»: su texto (la meta parcial, la descripción de la
    # actividad o «qué evalúa»), con el id que tiene en el formulario (texto-0, descripcion-2…).
    destino = {"clave": f"{repartir.FILAS[lista.slug][1]}-{n}", "tipo": "area"}
    if lista.slug == "i":
        return CampoATrabajar(f"{lista.nombre} {n + 1}", f["texto"], True, "la meta de aprendizaje", **destino)
    if lista.slug == "j":
        metas = {m["id"]: k for k, m in enumerate(listas.filas(listas.LISTAS["i"], eppa["id"]), 1)}
        rel = f"la meta parcial {metas[f['meta_parcial_id']]}" if f["meta_parcial_id"] in metas else ""
        return CampoATrabajar(f"{lista.nombre} {n + 1}", _texto_actividad(f, metas), True, rel, **destino)
    acts = {a["id"]: k for k, a in enumerate(listas.filas(listas.LISTAS["j"], eppa["id"]), 1)}
    rel = f"la actividad {acts[f['actividad_id']]}" if f["actividad_id"] in acts else ""
    return CampoATrabajar(f"{lista.nombre} {n + 1}", _texto_evaluacion(f, acts), True, rel, **destino)


def _valor(eppa, campo):
    valor = eppa.get(campo.nombre)
    if campo.tipo == "chips":
        return _chips(valor)
    if campo.tipo == "horas":
        return horas.texto(valor)
    return (valor or "").strip()


def _maximo(campo):
    return campo.maximo if campo.tipo == "texto" else 0


def campo_a_trabajar(eppa, seccion, valor):
    """El campo o la fila donde estaba el cursor (`valor`: «sello_marista», «descripcion-2»). Sin cursor, o
    con uno que no es de la sección, el primer campo vacío; si no hay ninguno, None (la sección completa)."""
    valor = (valor or "").strip()
    lista = listas.LISTAS.get(seccion.slug)
    if lista:
        m = _FILA.match(valor)
        columnas = lista.campos + ("meta", "actividad")
        if m and m.group(1) in columnas:
            fila = _fila_a_trabajar(eppa, lista, int(m.group(2)))
            if fila:
                return fila
        return _fila_a_trabajar(eppa, lista, 0) if not listas.filas(lista, eppa["id"]) else None
    for c in seccion.campos:
        if c.nombre == valor:
            return CampoATrabajar(c.etiqueta, _valor(eppa, c), clave=c.nombre, tipo=c.tipo, maximo=_maximo(c))
    for c in seccion.campos:
        if not _valor(eppa, c):
            return CampoATrabajar(c.etiqueta, clave=c.nombre, tipo=c.tipo, maximo=_maximo(c))
    return None


# Lo que cada idea puede nombrar para mostrar su relación, si la sección va antes (W09d).
_NOMBRAR = {"h": "la meta de aprendizaje o la tarea auténtica", "i": "la meta parcial", "j": "la actividad"}


def coherencia(slug):
    """Con qué deben ser coherentes las ideas (W09d): solo se pide completar lo que va ANTES de la sección en el
    orden de la EPPA. Lo que viene después puede estar vacío (en el título todavía no hay meta)."""
    orden = [x for x in sec.SECCIONES if x.slug not in ("a", "revision")]
    i = next(k for k, x in enumerate(orden) if x.slug == slug)
    previas = ", ".join(x.titulo for x in orden[:i])
    posteriores = ", ".join(x.titulo for x in orden[i + 1:])
    partes = ["Cada idea debe conectarse de forma explícita con lo ya planificado en DATOS (los OA y lo que ya "
              "esté escrito en otras secciones). Las ideas deben ser coherentes entre sí y con el resto de la EPPA."]
    nombrar = [_NOMBRAR[x.slug] for x in orden[:i] if x.slug in _NOMBRAR]
    if nombrar:
        lista = nombrar[0] if len(nombrar) == 1 else f"{', '.join(nombrar[:-1])} o {nombrar[-1]}"
        partes.append(f"Nombra {lista} con que se relaciona cada idea.")
    if previas:
        partes.append(f"Si falta algo importante de las secciones anteriores ({previas}), dilo en una línea y "
                      "sugiere completarlo primero.")
    if posteriores:
        partes.append(f"Las secciones que vienen después ({posteriores}) pueden estar vacías: es normal, no pidas "
                      "completarlas ni las pongas como requisito.")
    return " ".join(partes)


COHERENCIA_REVISAR = ("Revisa también que lo escrito sea coherente con la meta, las metas parciales y las "
                      "actividades de DATOS.")


def cierre(accion, campo, slug):
    """Bloque fijo que va después de DATOS: lo último que lee la IA (N01)."""
    if accion == "revisar":
        return COHERENCIA_REVISAR
    if campo is None:
        return "Las ideas son para la sección completa. " + coherencia(slug)
    partes = [f"Las ideas son SOLO para «{campo.nombre.removesuffix(' (nueva)')}». No des ideas para otros "
              "campos ni consejos generales que sirvan para cualquier unidad.", coherencia(slug)]
    if campo.maximo:
        partes.append(f"Es un campo corto: cada idea es directamente el texto que va en el campo, de máximo "
                      f"{campo.maximo} caracteres, sin comillas ni explicación.")
    if campo.fila:
        rel = f"sé coherente con {campo.relacion} y " if campo.relacion else ""
        partes.append(f"Es una fila de una lista: {rel}continúa las filas anteriores sin repetirlas.")
    return " ".join(partes)


# Lo que no escribió el docente (datos del sistema y textos oficiales) no se revisa en T28. Tampoco
# título, materiales ni anexos: ahí van nombres de software, guías y "Tu Primer Sistema" (T06).
_NO_REVISAR = {"Asignatura o módulo", "Año", "Período", "Cursos", "Sección a trabajar", "Campo a trabajar",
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


def reparte(seccion, accion, valor):
    """Si el pedido es una «Propuesta para toda la sección» (W01, W09b): solo «Dame ideas»."""
    return valor == "1" and accion == "ideas" and seccion.slug in repartir.SECCIONES


def opciones_de(eppa, seccion):
    """Las opciones de la sección: las de sus filas (I, J, K) o las de sus casillas (D, G)."""
    lista = listas.LISTAS.get(seccion.slug)
    return listas.opciones(lista, eppa) if lista else sec.opciones(seccion, eppa)


def _pedido_repartir(eppa, seccion, usuario_id, proveedor):
    """W01: la IA responde un JSON con una propiedad por campo. Con Groq el esquema va en la llamada (structured
    outputs); para las de copiar y pegar, la forma va en el prompt y lo pegado se valida al guardarlo."""
    slug, op = seccion.slug, opciones_de(eppa, seccion)
    d = datos(eppa, seccion)
    forma = repartir.esquema(slug, op)
    pide = f"\n\n=== QUÉ PIDO ===\n{repartir.cierre(slug, op)} {coherencia(slug)}\n"

    def armar(anexo):
        texto, versiones = prompts.armar("ideas", seccion=sec.LETRAS_IA[slug], tipo=eppa["tipo"], datos=d,
                                         anexo=anexo, formato=repartir.FORMATO)
        return texto.rstrip() + pide, versiones

    manual, versiones = armar(repartir.formato_para_prompt(slug, op))
    manual = f"{manual}\n{repartir.CIERRE_JSON}\n"
    versiones = {**versiones, "repartir": repartir.VERSION}
    if ia.es_automatico(proveedor or ia.proveedor_de("ideas")):
        texto, _ = armar(None)
        pedido = ia.armar_pedido("ideas", texto, esquema=forma, versiones=versiones)
        pedido.estructurado, pedido.prompt_manual = True, manual
    else:
        pedido = ia.armar_pedido("ideas", manual, esquema=forma, versiones=versiones)
    pedido.validador = lambda datos_ia: repartir.validar(slug, datos_ia, op)
    pedido.contexto = {"usuario_id": usuario_id, "eppa_id": eppa["id"], "seccion": slug}
    pedido.terminos_excluidos = acu.terminos(eppa)
    pedido.textos_oficiales = textos_oficiales(d)
    return pedido


def armar_pedido(eppa, seccion, accion, usuario_id, campo=None, repartir_seccion=False, proveedor=None):
    """Pedido de IA para la sección. `campo`: donde estaba el cursor (N01; solo cuenta en «Dame ideas»).
    `repartir_seccion` (W01): la propuesta completa, en JSON, para la IA `proveedor`.
    Lanza prompts.FaltaPlantilla si falta una capa activa."""
    if repartir_seccion:
        return _pedido_repartir(eppa, seccion, usuario_id, proveedor)
    elegido = campo_a_trabajar(eppa, seccion, campo) if accion == "ideas" else None
    d = datos(eppa, seccion, elegido)
    texto, versiones = prompts.armar(accion, seccion=sec.LETRAS_IA[seccion.slug], tipo=eppa["tipo"], datos=d)
    texto = f"{texto.rstrip()}\n\n=== QUÉ PIDO ===\n{cierre(accion, elegido, seccion.slug)}\n"
    pedido = ia.armar_pedido(accion, texto, versiones=versiones)
    pedido.contexto = {"usuario_id": usuario_id, "eppa_id": eppa["id"], "seccion": seccion.slug}
    pedido.terminos_excluidos = acu.terminos(eppa)
    pedido.textos_oficiales = textos_oficiales(d)
    return pedido


# --- R02: llevar una idea al campo --------------------------------------------------------

_VINETA = re.compile(r"^(?:[-*•]|\d+[.)])\s+(.*)$")         # ítem de primer nivel (sin sangría)
_SUBVINETA = re.compile(r"^\s+(?:[-*•]|\d+[.)])\s+(.*)$")
_MARCAS = (re.compile(r"\*\*(.+?)\*\*"), re.compile(r"__(.+?)__"), re.compile(r"`([^`]+)`"),
           re.compile(r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?![\w*])"), re.compile(r"(?<!\w)_(?!\s)([^_\n]+?)_(?!\w)"))


def _plano(texto):
    """Sin marcas de Markdown (negrita, cursiva, código): lo que se inserta en el campo es texto plano."""
    for marca in _MARCAS:
        texto = marca.sub(r"\1", texto)
    return texto.strip()


def separar_ideas(texto):
    """Las ideas de una respuesta de «Dame ideas»: cada ítem de primer nivel de la lista (con sus subítems), en
    texto plano. Sin lista, la respuesta completa es una sola idea. La introducción y el cierre no cuentan."""
    texto = (texto or "").strip()
    if not texto:
        return []
    ideas, actual = [], None
    for linea in texto.splitlines():
        m = _VINETA.match(linea)
        if m:
            if actual:
                ideas.append(actual)
            actual = [m.group(1).strip()]
        elif actual is not None and linea[:1] in (" ", "\t") and linea.strip():
            sub = _SUBVINETA.match(linea)
            actual.append(f"- {sub.group(1).strip()}" if sub else linea.strip())
        elif actual is not None:
            ideas.append(actual)
            actual = None
    if actual:
        ideas.append(actual)
    if not ideas:
        return [_plano(texto)]
    return [x for x in (_plano("\n".join(i)) for i in ideas) if x]


_CITA = re.compile(r'^\s*(?:“([^”]+)”|"([^"]+)"|«([^»]+)»)\s*(?:[-–—:.]|$)')
_GUION = re.compile(r"\s+[-–—]\s+")


def para_campo_corto(idea, maximo):
    """W09c: lo que se lleva a un campo corto (el título) de una idea como «“Título” – por qué sirve»: el texto
    entre comillas. Sin comillas, lo que va antes del guion, solo si la idea completa no cabe y eso sí."""
    m = _CITA.match(idea)
    if m:
        return next(g for g in m.groups() if g).strip()
    if len(idea) > maximo:
        antes = _GUION.split(idea, maxsplit=1)[0].strip()
        if antes != idea and len(antes) <= maximo:
            return antes
    return idea


def campo_destino(eppa, seccion, campo):
    """El campo al que se pueden llevar las ideas (R02, W09a): uno de texto o área, o una fila que ya existe en I,
    J o K. None si no hay (casillas, horas, fila nueva o la sección completa)."""
    a = campo_a_trabajar(eppa, seccion, campo)
    return a if a is not None and a.clave and a.tipo in ("area", "texto") else None


def destinos(eppa, seccion, campo):
    """[CampoATrabajar] a los que se pueden llevar las ideas: el campo trabajado (R02, W09a) o, si las ideas son
    para la sección completa, sus campos de texto (W09e; no en I, J y K). [] si no hay (casillas, horas,
    fila nueva)."""
    a = campo_a_trabajar(eppa, seccion, campo)
    if a is not None:
        return [a] if a.clave and a.tipo in ("area", "texto") else []
    if seccion.slug in listas.LISTAS:
        return []
    return [CampoATrabajar(c.etiqueta, clave=c.nombre, tipo=c.tipo, maximo=_maximo(c))
            for c in seccion.campos if c.tipo in ("area", "texto")]


def destino_de_ideas(eppa, seccion, campo, respuesta):
    """A qué campo se pueden llevar las ideas de una respuesta ya recibida (de Groq o pegada, W09a). `opciones`
    (W09e): los campos para elegir en «Llevar a» si las ideas son para la sección completa y tiene varios. None si
    no corresponde (sin campo de destino, o la respuesta todavía es el prompt para copiar)."""
    if respuesta.manual or not respuesta.ok or not respuesta.texto:
        return None
    todos = destinos(eppa, seccion, campo)
    if not todos:
        return None
    a = todos[0]
    corto = a.maximo if len(todos) == 1 else 0  # con «Llevar a», el máximo lo revisa el navegador al llevarla
    ideas = [{"texto": i, "llevar": para_campo_corto(i, corto) if corto else i}
             for i in separar_ideas(respuesta.texto)]
    opciones = [(d.clave, d.nombre) for d in todos] if len(todos) > 1 else []
    return {"clave": a.clave, "nombre": a.nombre, "ideas": ideas, "opciones": opciones} if ideas else None


# --- R03: «Pide un ajuste» ---------------------------------------------------------------

MAX_AJUSTE = 500          # caracteres de un ajuste del docente
_MAX_MENSAJE = 20000      # una respuesta de la IA guardada en el formulario


def leer_conversacion(texto):
    """La conversación que viaja en el formulario (JSON): parte y termina con una respuesta de la IA y alterna con
    los ajustes del docente. None si no tiene esa forma (la ruta responde 400)."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        return None
    if not isinstance(datos, list) or not datos or len(datos) > 2 * 10 + 1:
        return None
    conversacion = []
    for n, m in enumerate(datos):
        rol = "assistant" if n % 2 == 0 else "user"
        if (not isinstance(m, dict) or m.get("role") != rol or not isinstance(m.get("content"), str)
                or not m["content"].strip() or len(m["content"]) > _MAX_MENSAJE):
            return None
        conversacion.append({"role": rol, "content": m["content"]})
    return conversacion if conversacion[-1]["role"] == "assistant" else None


def ajustes_de(conversacion):
    """Los ajustes que ya pidió el docente en la conversación."""
    return [m["content"] for m in conversacion if m["role"] == "user"]
