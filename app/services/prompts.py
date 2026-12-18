"""Armado del prompt por capas (T12, spec 6.3).

`armar(accion, seccion, tipo, datos, nota_alcance) -> (texto, versiones)` devuelve un solo
texto con dos partes marcadas, INSTRUCCIONES y DATOS, listo para enviarlo a Groq o para
copiarlo a Claude, y las versiones de cada plantilla usada (para `sugerencia_ia`).

Capas de INSTRUCCIONES, leídas de `prompt_plantilla` activa:
  ideas / revisar: sistema_base → marco_marista → contexto_<tipo> → seccion_<X> (una por letra:
                   "BC" usa seccion_B y seccion_C)
                   (+ criterios del autochequeo de X) → accion_<ideas|revisar> → ejemplos de X
  alineacion:      sistema_base → marco_marista → contexto_<tipo> → revision_alineacion
                   (el autochequeo, con su item_id, lo agrega revision_ia en el anexo: va una sola vez)
  extraccion:      extraccion_<tipo> (+ `anexo`: el esquema JSON, T16)

Al final de INSTRUCCIONES va el bloque de formato de la tarea (`FORMATO`), que vive en el código y no en
`sistema_base`: así ideas/revisar piden texto plano breve y la alineación pide solo JSON, sin mezclarse.
"""
from ..db import consultar, consultar_uno

# A–M: el formato oficial. V: eventos de aprendizaje del formato EPA del sistema nuevo (no está en A–M).
SECCIONES = tuple("ABCDEFGHIJKLM") + ("V",)
TIPOS = ("EMTP", "FG")
ACCIONES_SECCION = {"ideas": "accion_ideas", "revisar": "accion_revisar"}
MAX_EJEMPLOS = 2
SIN_COMPLETAR = "(sin completar)"
# Versión del armado en código (bloques de formato, verificaciones posteriores). Súbela cuando
# cambie cómo se arma el prompt; queda en sugerencia_ia.prompt_versiones["armado"].
VERSION_ARMADO = 9  # 9: W09d, coherencia según el orden de las secciones; 8: W09c, campo corto (título) sin comillas ni explicación; 7: W09b, propuesta para toda la sección en BC, H, D, G y ELM; 6: W03, OA por fila del instrumento (enum en el esquema); 4: W01, propuesta para toda la sección (JSON por campo); 5: W02, horas de J en los DATOS de V

_TEXTO_PLANO = ("Formato de la respuesta: texto plano sin markdown, con guiones para las listas. "
                "Máximo unas 150 palabras.")
FORMATO = {
    "ideas": _TEXTO_PLANO,
    "revisar": _TEXTO_PLANO,
    "alineacion": ("Formato de la respuesta: solo JSON, sin texto antes ni después. "
                   "Comentarios y preguntas breves y concretos."),
    "instrumento": "Formato de la respuesta: solo JSON, sin texto antes ni después.",
}


class FaltaPlantilla(Exception):
    """No hay versión activa de una capa: el admin debe activar una en /admin/prompts."""


def _plantilla(clave):
    fila = consultar_uno(
        "SELECT version, texto FROM prompt_plantilla WHERE clave = %s AND activa "
        "ORDER BY version DESC LIMIT 1", (clave,)
    )
    if fila is None:
        raise FaltaPlantilla(f"Falta la plantilla activa '{clave}'. Actívala en Administración > Prompts.")
    return fila


def _criterios_seccion(seccion):
    items = consultar(
        "SELECT descripcion FROM rubrica_item WHERE activa AND LEFT(seccion, 1) = %s "
        "ORDER BY seccion, id", (seccion,)
    )
    if not items:
        return ""
    return "Criterios del autochequeo para esta sección:\n" + "\n".join(
        f"- {i['descripcion']}" for i in items)


def _ejemplos(tipo, seccion):
    filas = consultar(
        "SELECT texto, fuente FROM ejemplo_eppa WHERE activo AND tipo = %s AND seccion = %s "
        "ORDER BY id LIMIT %s", (tipo, seccion, MAX_EJEMPLOS)
    )
    if not filas:
        return ""
    partes = ["Ejemplos de EPPA del colegio para esta sección "
              "(imita el estilo, no copies el contenido):"]
    for n, f in enumerate(filas, start=1):
        fuente = f" ({f['fuente']})" if f["fuente"] else ""
        partes.append(f"Ejemplo {n}{fuente}:\n{f['texto']}")
    return "\n\n".join(partes)


def _datos(datos, nota_alcance):
    lineas = []
    if nota_alcance:
        lineas.append(f"Acuerdo de alcance de la asignatura: {nota_alcance}")
    if isinstance(datos, dict):
        for clave, valor in datos.items():
            valor = SIN_COMPLETAR if valor is None or str(valor).strip() == "" else valor
            lineas.append(f"{clave}: {valor}")
    elif datos:
        lineas.append(str(datos))
    return "\n".join(lineas)


def insumos(texto):
    """La parte DATOS de un prompt armado: lo que la IA recibió de la EPPA (R01). Vacío si no tiene DATOS."""
    _, marca, resto = (texto or "").partition("=== DATOS ===")
    if not marca:
        return ""
    return resto.split("\n=== ", 1)[0].strip()


INSTRUMENTOS = ("rubrica", "rubrica_presentacion", "pauta_cotejo", "escala_apreciacion", "prueba")


def armar(accion, seccion=None, tipo="EMTP", datos=None, nota_alcance=None, anexo=None, instrumento=None,
          formato=None):
    """`formato`: reemplaza el bloque de formato de la acción (W01: la propuesta completa pide JSON)."""
    if tipo not in TIPOS:
        raise ValueError(f"Tipo desconocido: {tipo!r}")
    if accion in ACCIONES_SECCION:
        # Una sección del asistente puede reunir varias del formato oficial ("BC", "ELM").
        letras = list(seccion or "")
        if not letras or any(letra not in SECCIONES for letra in letras):
            raise ValueError(f"Sección desconocida: {seccion!r}")
        claves = ["sistema_base", "marco_marista", f"contexto_{tipo}",
                  *[f"seccion_{letra}" for letra in letras], ACCIONES_SECCION[accion]]
    elif accion == "alineacion":
        claves = ["sistema_base", "marco_marista", f"contexto_{tipo}", "revision_alineacion"]
    elif accion == "instrumento":
        if instrumento not in INSTRUMENTOS:
            raise ValueError(f"Instrumento desconocido: {instrumento!r}")
        claves = ["sistema_base", "marco_marista", f"contexto_{tipo}", "instrumento_base",
                  f"instrumento_{instrumento}"]
    elif accion == "extraccion":
        claves = [f"extraccion_{tipo}"]
    else:
        raise ValueError(f"Acción desconocida: {accion!r}")

    versiones, capas = {}, []
    for clave in claves:
        fila = _plantilla(clave)
        versiones[clave] = fila["version"]
        capas.append(fila["texto"].strip())
        if clave.startswith("seccion_"):
            capas.append(_criterios_seccion(clave.removeprefix("seccion_")))
    if accion in ACCIONES_SECCION:
        capas.extend(_ejemplos(tipo, letra) for letra in seccion)
    if anexo:
        capas.append(anexo.strip())
    capas.append(formato or FORMATO.get(accion, ""))

    instrucciones = "\n\n".join(c for c in capas if c)
    texto = (f"=== INSTRUCCIONES ===\n{instrucciones}\n\n"
             f"=== DATOS ===\n{_datos(datos, nota_alcance)}\n")
    return texto, versiones
