"""Repartir una respuesta de la IA en varios campos (W01).

«Propuesta para toda la sección» en BC, H, D, V, G y ELM (campos, W09b) y en I, J y K (filas): la IA responde un JSON con una propiedad por campo de destino
(nunca HTML ni marcas de dónde va cada texto: los destinos los fija este módulo). Con Groq, el esquema viaja
como JSON Schema estricto; en copiar y pegar, la forma va en el prompt y lo pegado se valida aquí.

- `esquema(slug, op)` y `validar(slug, datos)`: lo que debe cumplir la respuesta.
- `quitar_encabezado(texto, nombres)`: el texto que llega a un campo nunca empieza con el nombre del campo
  («Inicio:», «**Desarrollo**», «Meta de aprendizaje …»), el error de la EPA oficial.
- `partes(slug, datos, op, eppa_id)`: lo que muestra el panel, con los valores listos para el formulario.

Casillas (D y G, W09b): la IA elige solo del catálogo de la sección (`op`, de secciones.opciones); el docente las
marca con «Marcar estas», que nunca desmarca. Sin catálogo, la casilla no se pide.
"""
import json
import re

from .. import horas
from . import listas

SECCIONES = ("bc", "h", "d", "v", "g", "elm", "i", "j", "k")
VERSION = 2           # va en sugerencia_ia.prompt_versiones["repartir"]; 2: W09b, BC, H, D, G y ELM
MAX_PARTE = 2000      # caracteres de un texto propuesto
MAX_FILAS = 8

FORMATO = "Formato de la respuesta: solo JSON, sin texto antes ni después."

CIERRE_JSON = """=== FORMATO DE LA RESPUESTA (obligatorio) ===
Responde ÚNICAMENTE con el JSON del formato indicado en las instrucciones, dentro de un solo bloque de código ```json … ```.
- Nada de texto antes ni después del bloque: ni saludos, ni explicaciones, ni títulos.
- Cada valor es solo el texto que va en ese campo: sin el nombre del campo, sin títulos y sin Markdown.
- Usa exactamente los nombres de campos del formato, con comillas dobles, sin comentarios ni comas finales.
- Si te pido corregir algo, responde de nuevo el JSON completo."""

# Secciones de campos: (clave en el formulario y en el JSON, etiqueta, nombres que la IA podría usar como título,
# tipo). Tipo «chips»: casillas del catálogo. La duración (C) no se propone: la fija el docente.
TEXTO, CHIPS = "texto", "chips"
CAMPOS = {
    "bc": (("titulo", "Título", ("Título de la EPPA", "Título"), TEXTO),),
    "h": (("meta", "Meta de aprendizaje", ("Meta de aprendizaje", "Meta"), TEXTO),
          ("tarea_autentica", "Tarea auténtica", ("Tarea auténtica", "Tarea"), TEXTO)),
    "d": (("estrategias_sel", "Estrategias", (), CHIPS),
          ("estrategia", "Cómo la aplicarás", ("Cómo la aplicarás", "Estrategia de enseñanza", "Estrategia"), TEXTO)),
    "v": (("experiencia", "Experiencia", ("Experiencia de aprendizaje", "Experiencia"), TEXTO),
          ("inicio", "Inicio", ("Inicio",), TEXTO),
          ("desarrollo", "Desarrollo", ("Desarrollo",), TEXTO),
          ("cierre", "Cierre", ("Cierre",), TEXTO)),
    "g": (("enfasis_sel", "Competencia para el aprendizaje (énfasis colegial)", (), CHIPS),
          ("enfasis_detalle", "Cómo se trabaja", ("Cómo se trabaja", "Énfasis colegial", "Énfasis"), TEXTO),
          ("rasgos_sel", "Rasgos del estilo marista", (), CHIPS),
          ("sello_marista", "Cómo se viven en la unidad", ("Cómo se viven en la unidad", "Sello marista"), TEXTO),
          ("aprendizaje_de_todos", "Aprendizaje de todos", ("Aprendizaje de todos",), TEXTO)),
    "elm": (("descripcion", "Descripción", ("Descripción",), TEXTO),
            ("materiales", "Materiales pedagógicos", ("Materiales pedagógicos", "Materiales"), TEXTO),
            ("anexos", "Anexos", ("Anexos",), TEXTO)),
}
OPCIONALES = {"anexos"}          # pueden venir vacíos ("")
MAXIMOS = {"titulo": 200}        # el largo del campo, si es menor que MAX_PARTE

# Filas de I, J y K: la lista del JSON, el campo de texto y los títulos que no deben colarse en él.
FILAS = {
    "i": ("metas", "texto", ("Meta de aprendizaje", "Meta parcial", "Meta")),
    "j": ("actividades", "descripcion", ("Actividad", "Descripción", "Qué hacen los estudiantes")),
    "k": ("evaluaciones", "que_evalua", ("Qué se evalúa", "Qué evalúa", "Evaluación")),
}
NOMBRE_FILA = {"i": "meta parcial", "j": "actividad", "k": "evaluación"}


# --- Encabezados que se cuelan en los campos -------------------------------------------------

_VARIANTES = {"a": "aá", "e": "eé", "i": "ií", "o": "oó", "u": "uúü", "n": "nñ"}


def _patron_nombre(nombre):
    """«Qué se evalúa» → regex que acepta mayúsculas, sin tildes y espacios de más."""
    partes = []
    for ch in nombre.lower():
        base = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n"}.get(ch, ch)
        if ch.isspace():
            partes.append(r"\s+")
        elif base in _VARIANTES:
            partes.append(f"[{_VARIANTES[base]}]")
        else:
            partes.append(re.escape(ch))
    return "".join(partes)


def _regex_encabezado(nombres):
    alternativas = "|".join(_patron_nombre(n) for n in sorted(nombres, key=len, reverse=True))
    # Un título: opcionalmente con #, ** o _, el nombre (y quizá un número), y luego un separador
    # (dos puntos, punto, guion, puntos suspensivos) o un salto de línea. «Desarrollo de un prototipo» no lo es.
    return re.compile(
        rf"^\s*(?:#{{1,6}}\s*)?(?:[*_]{{1,3}})?\s*(?:{alternativas})(?:\s+\d+)?\s*(?:[*_]{{1,3}})?"
        rf"(?:[ \t]*[:.\-–—…]+[ \t]*|[ \t]*(?:\n|$))", re.I)


def quitar_encabezado(texto, nombres):
    """El texto sin el nombre del campo al inicio (las veces que esté repetido)."""
    regex = _regex_encabezado(nombres)
    texto = (texto or "").strip()
    while True:
        nuevo = regex.sub("", texto, count=1).strip()
        if nuevo == texto:
            return texto
        texto = nuevo


def _limpio(texto, nombres):
    from .ayuda_ia import _plano  # import tardío: ayuda_ia usa este módulo
    return _plano(quitar_encabezado(texto, nombres))


# --- Esquema y validación ----------------------------------------------------------------

_TEXTO = {"type": "string", "minLength": 1}


def _objeto(**propiedades):
    return {"type": "object", "properties": propiedades, "required": list(propiedades),
            "additionalProperties": False}


def _lista(item):
    return {"type": "array", "minItems": 1, "items": item}


def campos(slug, op):
    """Los campos que se piden en `slug`: las casillas, solo si su catálogo tiene opciones."""
    return [c for c in CAMPOS[slug] if c[3] != CHIPS or (op or {}).get(c[0])]


def esquema(slug, op):
    """El JSON que debe responder la IA. `op`: las opciones de la sección (listas.opciones)."""
    if slug in CAMPOS:
        propiedades = {}
        for clave, _, _, tipo in campos(slug, op):
            if tipo == CHIPS:
                propiedades[clave] = {"type": "array", "minItems": 1, "items": {"enum": list(op[clave])}}
            else:
                propiedades[clave] = {"type": "string"} if clave in OPCIONALES else _TEXTO
        return _objeto(**propiedades)
    if slug == "i":
        return _objeto(metas=_lista(_objeto(texto=_TEXTO)))
    if slug == "j":
        return _objeto(actividades=_lista(_objeto(descripcion=_TEXTO, meta={"type": ["integer", "null"]},
                                                   horas={"type": ["number", "null"]})))
    if slug == "k":
        instrumentos = list((op or {}).get("instrumentos") or [])
        # Un enum vacío sería un esquema inválido: sin catálogo, el instrumento es texto libre.
        instrumento = {"enum": instrumentos} if instrumentos else {"type": "string"}
        return _objeto(evaluaciones=_lista(_objeto(
            proposito={"enum": list(listas.PROPOSITOS)}, instrumento=instrumento,
            actividad={"type": ["integer", "null"]}, que_evalua=_TEXTO)))
    raise ValueError(f"Sección sin propuesta completa: {slug!r}")


def _revisar_texto(valor, nombres, ruta, errores, maximo=MAX_PARTE):
    if not _limpio(valor, nombres):
        errores.append(f"{ruta}: queda vacío sin el título")
    elif len(valor) > maximo:
        errores.append(f"{ruta}: es muy largo")


def validar(slug, datos, op=None):
    """Reglas que el esquema no expresa (se llama con el JSON ya validado contra `esquema`). Con `op`, revisa
    también que las casillas sean del catálogo (lo pegado no pasa por el esquema estricto de Groq)."""
    errores = []
    if slug in CAMPOS:
        for clave, _, nombres, tipo in CAMPOS[slug]:
            if clave not in datos:
                continue
            if tipo == CHIPS:
                validas = (op or {}).get(clave) if op is not None else None
                for elegida in datos[clave] if validas is not None else ():
                    if elegida not in validas:
                        errores.append(f"{clave}: «{elegida}» no está entre las opciones")
            elif not (clave in OPCIONALES and not str(datos[clave]).strip()):
                _revisar_texto(datos[clave], nombres, clave, errores, MAXIMOS.get(clave, MAX_PARTE))
        return errores
    lista, campo, nombres = FILAS[slug]
    filas = datos[lista]
    if len(filas) > MAX_FILAS:
        errores.append(f"{lista}: propone máximo {MAX_FILAS}")
    for n, fila in enumerate(filas):
        _revisar_texto(fila[campo], nombres, f"{lista}[{n}].{campo}", errores)
        if slug == "j" and fila["horas"] is not None and horas.leer(str(fila["horas"])) is None:
            errores.append(f"{lista}[{n}].horas: debe ser mayor que 0 y hasta {horas.MAXIMO}, "
                           "con hasta 2 decimales")
    return errores


# --- Prompt -----------------------------------------------------------------------------------

def formato_para_prompt(slug, op):
    """La forma del JSON, para las IA de copiar y pegar (con Groq viaja como esquema)."""
    if slug == "v":
        forma = '{"experiencia": "…", "inicio": "…", "desarrollo": "…", "cierre": "…"}'
        reglas = ["Una propiedad por momento: experiencia, inicio, desarrollo y cierre."]
    elif slug in CAMPOS:
        pedidos = campos(slug, op)
        forma = json.dumps({c: (["…"] if t == CHIPS else "…") for c, _, _, t in pedidos}, ensure_ascii=False)
        reglas = []
        for clave, etiqueta, _, tipo in pedidos:
            if tipo == CHIPS:
                reglas.append(f"{clave} ({etiqueta}): lista con una o más opciones, solo de estas: "
                              + ", ".join(f"«{x}»" for x in op[clave]) + ".")
            elif clave in OPCIONALES:
                reglas.append(f"{clave} ({etiqueta}): puede ir vacío (\"\") si no hace falta.")
            else:
                reglas.append(f"{clave}: {etiqueta}"
                              + (f", máximo {MAXIMOS[clave]} caracteres." if clave in MAXIMOS else "."))
    elif slug == "i":
        forma = '{"metas": [{"texto": "…"}]}'
        reglas = ["Cada elemento de «metas» es una meta parcial nueva."]
    elif slug == "j":
        forma = '{"actividades": [{"descripcion": "…", "meta": 1, "horas": 2}]}'
        reglas = ["Cada elemento de «actividades» es una actividad nueva.",
                  "meta: el número de la meta parcial de DATOS (I) que apoya, o null si no hay.",
                  "horas: horas pedagógicas (número, con hasta 2 decimales), o null."]
    else:
        instrumentos = (op or {}).get("instrumentos") or []
        forma = ('{"evaluaciones": [{"proposito": "formativa", "instrumento": "…", "actividad": 1, '
                 '"que_evalua": "…"}]}')
        reglas = ["Cada elemento de «evaluaciones» es una evaluación nueva.",
                  "proposito: " + ", ".join(listas.PROPOSITOS) + ".",
                  ("instrumento: uno de " + ", ".join(f"«{x}»" for x in instrumentos) + ".") if instrumentos
                  else "instrumento: el nombre del instrumento.",
                  "actividad: el número de la actividad de DATOS (J) que evalúa, o null."]
    reglas.append("Cada texto va sin su título ni encabezados (nada de «Inicio:» o «Meta parcial 1:»), en texto "
                  "plano y sin Markdown.")
    return f"Formato del JSON:\n{forma}\n" + "\n".join(f"- {r}" for r in reglas)


def cierre(slug, op=None):
    """Lo que se pide, al final del prompt (QUÉ PIDO)."""
    if slug == "v":
        return ("Propón la sección completa: un texto para cada momento (experiencia, inicio, desarrollo y cierre), "
                "coherentes entre sí y con la meta, las metas parciales y las actividades de DATOS. Cada texto va "
                "sin su título.")
    if slug in CAMPOS:
        pedidos = campos(slug, op)
        lista = ", ".join(f"«{e}»" for _, e, _, _ in pedidos)
        casillas = (" En las casillas elige solo de las opciones indicadas."
                    if any(t == CHIPS for *_, t in pedidos) else "")
        return (f"Propón la sección completa: {lista}, coherente con lo que ya está en DATOS.{casillas} "
                "Cada texto va sin su título.")
    cuantas = {"i": "entre 2 y 5 metas parciales nuevas", "j": "entre 2 y 6 actividades nuevas",
               "k": "entre 1 y 4 evaluaciones nuevas"}[slug]
    enlace = {"i": "Cada una apoya la meta de aprendizaje.",
              "j": "Enlaza cada actividad con su meta parcial por el número que tiene en DATOS.",
              "k": "Enlaza cada evaluación con la actividad que evalúa por el número que tiene en DATOS."}[slug]
    return (f"Propón {cuantas}, que continúen las que ya están en DATOS sin repetirlas. {enlace} "
            "Cada texto va sin su título.")


# --- Lo que muestra el panel --------------------------------------------------------------------

def _por_numero(numero, opciones, nombre):
    """(id como texto, aviso): el id de la fila `numero` (desde 1) de `opciones` [(id, texto)]."""
    if numero is None:
        return "", ""
    if 1 <= numero <= len(opciones):
        return str(opciones[numero - 1][0]), ""
    return "", f"La {nombre} {numero} no existe: queda sin {nombre}."


def _existentes(slug, eppa_id):
    """[(índice en el formulario, «Actividad 2: …»)] para «Reemplazar fila»."""
    lista = listas.LISTAS[slug]
    campo = FILAS[slug][1]
    titulo = NOMBRE_FILA[slug].capitalize()
    return [(i, f"{titulo} {i + 1}: {listas._corto(f.get(campo) or '', 50)}")
            for i, f in enumerate(listas.filas(lista, eppa_id))]


def partes(slug, datos, op, eppa_id):
    """Las partes de la respuesta, con los valores listos para el formulario."""
    if slug in CAMPOS:
        items = []
        for clave, nombre, nombres, tipo in CAMPOS[slug]:
            if clave not in datos:
                continue
            if tipo == CHIPS:
                validas = (op or {}).get(clave) or []
                elegidas = [x for x in dict.fromkeys(datos[clave]) if x in validas]
                if elegidas:
                    items.append({"clave": clave, "nombre": nombre, "tipo": CHIPS, "opciones": elegidas})
                continue
            texto = _limpio(datos[clave], nombres)
            if texto:  # un anexo vacío no se ofrece
                items.append({"clave": clave, "nombre": nombre, "tipo": TEXTO, "texto": texto})
        return {"tipo": "campos", "items": items}
    lista, campo, nombres = FILAS[slug]
    items = []
    for n, fila in enumerate(datos[lista], 1):
        texto = _limpio(fila[campo], nombres)
        avisos, resumen = [], []
        if slug == "i":
            valores = {"texto": texto}
        elif slug == "j":
            meta, aviso = _por_numero(fila["meta"], op.get("metas", []), "meta parcial")
            avisos += [aviso] if aviso else []
            h = horas.leer(str(fila["horas"])) if fila["horas"] is not None else None
            valores = {"descripcion": texto, "meta": meta, "horas": horas.texto(h)}
            if meta:
                resumen.append(dict(op["metas"])[int(meta)])
            if h is not None:
                resumen.append(f"{horas.texto(h)} h")
        else:
            actividad, aviso = _por_numero(fila["actividad"], op.get("actividades", []), "actividad")
            avisos += [aviso] if aviso else []
            instrumento = fila["instrumento"]
            if instrumento not in (op.get("instrumentos") or []):
                avisos.append(f"El instrumento «{instrumento}» no está en la lista: elígelo en la fila.")
                instrumento = ""
            valores = {"proposito": fila["proposito"], "instrumento": instrumento, "actividad": actividad,
                       "que_evalua": texto}
            resumen.append(listas.PROPOSITOS[fila["proposito"]])
            if instrumento:
                resumen.append(instrumento)
            if actividad:
                resumen.append(dict(op["actividades"])[int(actividad)])
        items.append({"titulo": f"{NOMBRE_FILA[slug].capitalize()} propuesta {n}", "texto": texto,
                      "valores": valores, "resumen": resumen, "avisos": avisos})
    return {"tipo": "filas", "nombre": NOMBRE_FILA[slug], "items": items, "existentes": _existentes(slug, eppa_id)}
