"""Instrumentos de evaluación (I03): tipos, formato JSON de cada uno, validación y puntaje máximo.

Cada instrumento se guarda como JSON (eppa_instrumento.contenido). El esquema de cada tipo se usa para la
respuesta de la IA (en el prompt para Claude, o como JSON Schema estricto con Groq) y para lo que se edita.
Lo que JSON Schema no expresa bien se revisa en `_revisar_*`: descriptores por nivel, la respuesta de
selección múltiple entre sus opciones y, en completación, un espacio ____ por respuesta (el instrumento de
otro sistema perdió los espacios del cloze). Los números se revisan aquí, no en el esquema, porque el modo
estricto de Groq no admite mínimos.
"""
import copy
import json
import re
import unicodedata
from fractions import Fraction

from . import ia

TIPOS = ("rubrica", "rubrica_presentacion", "pauta_cotejo", "escala_apreciacion", "prueba")
NOMBRES = {"rubrica": "Rúbrica", "rubrica_presentacion": "Rúbrica de presentaciones",
           "pauta_cotejo": "Pauta de cotejo", "escala_apreciacion": "Escala de apreciación",
           "prueba": "Prueba escrita"}
TIPOS_ITEM = {"seleccion_multiple": "selección múltiple", "verdadero_falso": "verdadero o falso",
              "completacion": "completación", "desarrollo": "desarrollo"}
ESPACIO = re.compile(r"_{3,}")
VERDADERO_FALSO = {"verdadero", "falso"}

_TEXTO = {"type": "string", "minLength": 1}
_TEXTO_LIBRE = {"type": "string"}
_NUMERO = {"type": "number"}


def _objeto(**propiedades):
    return {"type": "object", "properties": propiedades, "required": list(propiedades),
            "additionalProperties": False}


def _lista(item, minimo=1):
    return {"type": "array", "items": item, "minItems": minimo}


def _fila(**propiedades):
    """Un criterio, indicador o ítem. W03: `oa` (el código del OA que evalúa) es opcional en lo guardado, para
    que los instrumentos anteriores sigan siendo válidos; `esquema(tipo, codigos)` lo exige a la IA."""
    fila = _objeto(**propiedades)
    fila["properties"]["oa"] = _TEXTO_LIBRE
    return fila


_NIVELES = _lista(_objeto(nombre=_TEXTO, puntos=_NUMERO), 2)
_RUBRICA = _objeto(titulo=_TEXTO, instrucciones=_TEXTO_LIBRE, niveles=_NIVELES,
                   criterios=_lista(_fila(criterio=_TEXTO, descriptores=_lista(_TEXTO, 2))))
ESQUEMAS = {
    "rubrica": _RUBRICA,
    "rubrica_presentacion": _RUBRICA,
    "pauta_cotejo": _objeto(titulo=_TEXTO, instrucciones=_TEXTO_LIBRE,
                            indicadores=_lista(_fila(indicador=_TEXTO, puntos=_NUMERO))),
    "escala_apreciacion": _objeto(titulo=_TEXTO, instrucciones=_TEXTO_LIBRE, niveles=_NIVELES,
                                  indicadores=_lista(_fila(indicador=_TEXTO))),
    "prueba": _objeto(titulo=_TEXTO, instrucciones=_TEXTO_LIBRE, items=_lista(_fila(
        tipo={"type": "string", "enum": list(TIPOS_ITEM)}, indicador=_TEXTO, enunciado=_TEXTO,
        opciones=_lista(_TEXTO_LIBRE, 0), respuestas=_lista(_TEXTO), puntos=_NUMERO))),
}
# Dónde están las filas de cada tipo y cómo se llama cada una en los mensajes.
FILAS = {"rubrica": ("criterios", "Criterio"), "rubrica_presentacion": ("criterios", "Criterio"),
         "pauta_cotejo": ("indicadores", "Indicador"), "escala_apreciacion": ("indicadores", "Indicador"),
         "prueba": ("items", "Ítem")}


def esquema(tipo, codigos=None):
    """El esquema del tipo. Con `codigos` (los OA de la sección F, W03), para la IA: cada fila debe decir qué OA
    evalúa, con un `enum` de esos códigos (sin códigos, texto: un enum vacío sería un esquema inválido)."""
    if codigos is None:
        return ESQUEMAS[tipo]
    e = copy.deepcopy(ESQUEMAS[tipo])
    fila = e["properties"][FILAS[tipo][0]]["items"]
    fila["required"] = [*fila["required"], "oa"]
    fila["properties"]["oa"] = {"enum": list(codigos)} if codigos else {"type": "string", "minLength": 1}
    return e


def filas(tipo, datos):
    return datos[FILAS[tipo][0]]


def puntaje_fila(tipo, datos, fila):
    """El puntaje de un criterio (o indicador de escala: el nivel más alto), indicador o ítem."""
    if tipo in ("rubrica", "rubrica_presentacion", "escala_apreciacion"):
        return max(Fraction(str(n["puntos"])) for n in datos["niveles"])
    return Fraction(str(fila["puntos"]))


def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn").lower().strip()


def tipo_sugerido(instrumento_k):
    """El tipo que corresponde al instrumento elegido en K (texto libre del catálogo)."""
    t = _normalizar(instrumento_k)
    if "rubrica" in t:
        return "rubrica_presentacion" if "presentacion" in t or "exposicion" in t else "rubrica"
    if "cotejo" in t or "observacion" in t:
        return "pauta_cotejo"
    if "apreciacion" in t:
        return "escala_apreciacion"
    if "prueba" in t:
        return "prueba"
    return "rubrica"


def _puntaje_ok(valor, donde, errores, puede_ser_cero=False):
    if not isinstance(valor, (int, float)) or isinstance(valor, bool):
        return
    if valor < 0 or (valor == 0 and not puede_ser_cero):
        errores.append(f"{donde}: el puntaje debe ser mayor que 0")
    elif Fraction(str(valor)) * 2 % 1:
        errores.append(f"{donde}: el puntaje debe ser entero o con medio punto (p. ej. 1,5)")


def _revisar_niveles(datos, errores):
    for n, nivel in enumerate(datos["niveles"], 1):
        _puntaje_ok(nivel["puntos"], f"Nivel {n} ({nivel['nombre']})", errores, puede_ser_cero=True)
    if max(nivel["puntos"] for nivel in datos["niveles"]) <= 0:
        errores.append("Niveles: al menos un nivel debe tener puntaje mayor que 0")


def _revisar_rubrica(datos, errores):
    _revisar_niveles(datos, errores)
    niveles = len(datos["niveles"])
    for c in datos["criterios"]:
        if len(c["descriptores"]) != niveles:
            errores.append(f"Criterio «{c['criterio']}»: tiene {len(c['descriptores'])} descriptores y debe "
                           f"tener uno por cada uno de los {niveles} niveles")


def _revisar_pauta(datos, errores):
    for n, i in enumerate(datos["indicadores"], 1):
        _puntaje_ok(i["puntos"], f"Indicador {n}", errores)


def _revisar_prueba(datos, errores):
    for n, item in enumerate(datos["items"], 1):
        donde = f"Ítem {n} ({TIPOS_ITEM[item['tipo']]})"
        _puntaje_ok(item["puntos"], donde, errores)
        respuestas = item["respuestas"]
        if item["tipo"] == "seleccion_multiple":
            if len(item["opciones"]) < 3:
                errores.append(f"{donde}: debe tener al menos 3 opciones")
            if len(respuestas) != 1 or respuestas[0] not in item["opciones"]:
                errores.append(f"{donde}: la respuesta correcta debe ser una de sus opciones")
        elif item["tipo"] == "verdadero_falso":
            if len(respuestas) != 1 or _normalizar(respuestas[0]) not in VERDADERO_FALSO:
                errores.append(f"{donde}: la respuesta debe ser Verdadero o Falso")
        elif item["tipo"] == "completacion":
            espacios = len(ESPACIO.findall(item["enunciado"]))
            if not espacios:
                errores.append(f"{donde}: el enunciado no tiene espacios para completar; márcalos con ____")
            elif espacios != len(respuestas):
                errores.append(f"{donde}: tiene {espacios} espacio{'s' if espacios != 1 else ''} ____ y "
                               f"{len(respuestas)} respuesta{'s' if len(respuestas) != 1 else ''}; debe haber "
                               f"una respuesta por espacio")


_REVISAR = {"rubrica": _revisar_rubrica, "rubrica_presentacion": _revisar_rubrica,
            "pauta_cotejo": _revisar_pauta, "escala_apreciacion": _revisar_niveles, "prueba": _revisar_prueba}


def _revisar_oa(tipo, datos, codigos, exigir_oa, errores):
    nombre = FILAS[tipo][1]
    for n, fila in enumerate(filas(tipo, datos), 1):
        oa = (fila.get("oa") or "").strip()
        if not oa:
            if exigir_oa:
                errores.append(f"{nombre} {n}: indica qué OA evalúa")
        elif oa not in codigos:
            errores.append(f"{nombre} {n}: el OA «{oa}» no está en la sección F de esta EPPA")


def validar(tipo, datos, codigos=None, exigir_oa=False):
    """Errores legibles (vacío si el instrumento está bien). Con `codigos` (W03), el OA de cada fila debe ser uno
    de ellos; vacío vale («Sin OA asignado») salvo con `exigir_oa` (lo que responde la IA)."""
    errores = ia.validar_esquema(datos, ESQUEMAS[tipo])
    if errores:
        return errores
    errores = []
    _REVISAR[tipo](datos, errores)
    if codigos:
        _revisar_oa(tipo, datos, codigos, exigir_oa, errores)
    return errores


def _numero(x):
    return int(x) if Fraction(str(x)).denominator == 1 else float(x)


def puntaje_maximo(tipo, datos):
    if tipo in ("rubrica", "rubrica_presentacion"):
        total = len(datos["criterios"]) * max(Fraction(str(n["puntos"])) for n in datos["niveles"])
    elif tipo == "escala_apreciacion":
        total = len(datos["indicadores"]) * max(Fraction(str(n["puntos"])) for n in datos["niveles"])
    else:
        filas = datos["indicadores"] if tipo == "pauta_cotejo" else datos["items"]
        total = sum(Fraction(str(f["puntos"])) for f in filas)
    return _numero(total)


# Ejemplos de forma para el prompt manual (Claude no recibe el JSON Schema): valores de muestra, no contenido.
_NIVELES_EJ = [{"nombre": "Logrado", "puntos": 4}, {"nombre": "Mayormente logrado", "puntos": 3},
               {"nombre": "Parcialmente logrado", "puntos": 2}, {"nombre": "Por lograr", "puntos": 1}]
_RUBRICA_EJ = {"titulo": "…", "instrucciones": "…", "niveles": _NIVELES_EJ,
               "criterios": [{"criterio": "…", "oa": "OA 1", "descriptores": ["(Logrado) …", "(Mayormente logrado) …",
                                                               "(Parcialmente logrado) …", "(Por lograr) …"]}]}
EJEMPLOS = {
    "rubrica": _RUBRICA_EJ,
    "rubrica_presentacion": _RUBRICA_EJ,
    "pauta_cotejo": {"titulo": "…", "instrucciones": "…", "indicadores": [{"indicador": "…", "oa": "OA 1", "puntos": 1}]},
    "escala_apreciacion": {"titulo": "…", "instrucciones": "…",
                           "niveles": [{"nombre": "Siempre", "puntos": 3}, {"nombre": "Generalmente", "puntos": 2},
                                       {"nombre": "A veces", "puntos": 1}, {"nombre": "Nunca", "puntos": 0}],
                           "indicadores": [{"indicador": "…", "oa": "OA 1"}]},
    "prueba": {"titulo": "…", "instrucciones": "…", "items": [
        {"tipo": "seleccion_multiple", "indicador": "…", "oa": "OA 1", "enunciado": "…", "opciones": ["…", "…", "…", "…"],
         "respuestas": ["(la opción correcta, igual a una de las opciones)"], "puntos": 1},
        {"tipo": "verdadero_falso", "indicador": "…", "oa": "OA 1", "enunciado": "…", "opciones": [],
         "respuestas": ["Verdadero"], "puntos": 1},
        {"tipo": "completacion", "indicador": "…", "oa": "OA 1", "enunciado": "Un algoritmo es un conjunto de ____ ordenados.",
         "opciones": [], "respuestas": ["pasos"], "puntos": 1},
        {"tipo": "desarrollo", "indicador": "…", "oa": "OA 1", "enunciado": "…", "opciones": [],
         "respuestas": ["(elemento de una respuesta completa)", "…"], "puntos": 4}]},
}


def formato_para_prompt(tipo):
    """Cómo debe responder Claude (modo manual): la forma del JSON con valores de muestra."""
    return ("Formato: responde solo con un JSON con esta forma (los valores son de muestra; repite los "
            "elementos de las listas las veces que haga falta; en «oa» va el código de un OA de los DATOS):\n"
            + json.dumps(EJEMPLOS[tipo], ensure_ascii=False, indent=1))
