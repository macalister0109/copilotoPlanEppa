"""Repartir una respuesta de la IA en varios campos (W01).

«Propuesta para toda la sección» en V, I, J y K: la IA responde un JSON con una propiedad por campo de destino
(nunca HTML ni marcas de dónde va cada texto: los destinos los fija este módulo). Con Groq, el esquema viaja
como JSON Schema estricto; en copiar y pegar, la forma va en el prompt y lo pegado se valida aquí.

- `esquema(slug, op)` y `validar(slug, datos)`: lo que debe cumplir la respuesta.
- `quitar_encabezado(texto, nombres)`: el texto que llega a un campo nunca empieza con el nombre del campo
  («Inicio:», «**Desarrollo**», «Meta de aprendizaje …»), el error de la EPA oficial.
- `partes(slug, datos, op, eppa_id)`: lo que muestra el panel, con los valores listos para el formulario.
"""
import re

from .. import horas
from . import listas

SECCIONES = ("v", "i", "j", "k")
VERSION = 1           # va en sugerencia_ia.prompt_versiones["repartir"]
MAX_PARTE = 2000      # caracteres de un texto propuesto
MAX_FILAS = 8

FORMATO = "Formato de la respuesta: solo JSON, sin texto antes ni después."

CIERRE_JSON = """=== FORMATO DE LA RESPUESTA (obligatorio) ===
Responde ÚNICAMENTE con el JSON del formato indicado en las instrucciones, dentro de un solo bloque de código ```json … ```.
- Nada de texto antes ni después del bloque: ni saludos, ni explicaciones, ni títulos.
- Cada valor es solo el texto que va en ese campo: sin el nombre del campo, sin títulos y sin Markdown.
- Usa exactamente los nombres de campos del formato, con comillas dobles, sin comentarios ni comas finales.
- Si te pido corregir algo, responde de nuevo el JSON completo."""

# Campos de V: (clave en el formulario y en el JSON, etiqueta, nombres que la IA podría usar como título).
CAMPOS_V = (("experiencia", "Experiencia", ("Experiencia de aprendizaje", "Experiencia")),
            ("inicio", "Inicio", ("Inicio",)),
            ("desarrollo", "Desarrollo", ("Desarrollo",)),
            ("cierre", "Cierre", ("Cierre",)))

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


def esquema(slug, op):
    """El JSON que debe responder la IA. `op`: las opciones de la sección (listas.opciones)."""
    if slug == "v":
        return _objeto(**{clave: _TEXTO for clave, _, _ in CAMPOS_V})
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


def _revisar_texto(valor, nombres, ruta, errores):
    if not _limpio(valor, nombres):
        errores.append(f"{ruta}: queda vacío sin el título")
    elif len(valor) > MAX_PARTE:
        errores.append(f"{ruta}: es muy largo")


def validar(slug, datos):
    """Reglas que el esquema no expresa (se llama con el JSON ya validado contra `esquema`)."""
    errores = []
    if slug == "v":
        for clave, _, nombres in CAMPOS_V:
            _revisar_texto(datos[clave], nombres, clave, errores)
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


def cierre(slug):
    """Lo que se pide, al final del prompt (QUÉ PIDO)."""
    if slug == "v":
        return ("Propón la sección completa: un texto para cada momento (experiencia, inicio, desarrollo y cierre), "
                "coherentes entre sí y con la meta, las metas parciales y las actividades de DATOS. Cada texto va "
                "sin su título.")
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
    if slug == "v":
        return {"tipo": "campos", "items": [
            {"clave": clave, "nombre": nombre, "texto": _limpio(datos[clave], nombres)}
            for clave, nombre, nombres in CAMPOS_V]}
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
