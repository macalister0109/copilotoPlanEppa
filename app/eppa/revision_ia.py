"""Revisión de alineación con IA (T30, C17, C19).

El prompt (`revision_alineacion` + marco + contexto + autochequeo) lleva la EPPA completa, los
chequeos deterministas (T29), los ítems activos del autochequeo con su id y el esquema JSON de la
respuesta. Por defecto se copia a Claude y se pega el JSON, que se valida: lista por eslabón
(✓ / ⚠ + pregunta) y puntaje orientativo por ítem (ajustado al máximo de cada ítem). Se guarda
en `eppa.revision_json`, `revision_puntaje` y `revision_en`. Revisar no edita la EPPA: no cambia
`version_edicion`. Los códigos OA/AE que menciona la respuesta se cruzan con el programa.
"""
import json
import re

from ..db import consultar, ejecutar
from ..services import ia, prompts
from . import acuerdo as acu
from . import ayuda_ia
from . import chequeos as chq
from . import secciones as sec

_TEXTO = {"type": "string", "minLength": 1}
_TEXTO_OPCIONAL = {"type": ["string", "null"]}
ESQUEMA = {
    "type": "object",
    "required": ["eslabones", "items"],
    "properties": {
        "resumen": _TEXTO_OPCIONAL,
        "eslabones": {"type": "array", "minItems": 1, "items": {
            "type": "object",
            "required": ["eslabon", "estado", "comentario"],
            "properties": {"eslabon": _TEXTO, "estado": {"enum": ["ok", "ajustar"]},
                           "comentario": _TEXTO, "pregunta": _TEXTO_OPCIONAL},
        }},
        "items": {"type": "array", "items": {
            "type": "object",
            "required": ["item_id", "puntaje"],
            "properties": {"item_id": {"type": "integer"}, "puntaje": {"type": "number"},
                           "comentario": _TEXTO_OPCIONAL},
        }},
    },
}
ESLABONES = ("OA → meta", "Meta → metas parciales", "Metas parciales → actividades",
             "Actividades → evaluaciones", "Estrategia, sello marista y aprendizaje de todos")

_OA = re.compile(r"\bOA\s?(\d+|[A-Z])\b")
_AE = re.compile(r"\bAE\s?(\d+(?:\.\d+)+)\b")


def items_activos():
    return consultar("SELECT id, seccion, descripcion, puntaje_max FROM rubrica_item WHERE activa "
                     "ORDER BY seccion, id")


def _puntos(valor):
    valor = float(valor)
    return int(valor) if valor == int(valor) else valor


def _anexo(eppa, items, con_esquema=True):
    lineas = ["Chequeos automáticos de la app (ya calculados, sin IA):"]
    observaciones = chq.chequear(eppa)
    pasos = {s.slug: s.paso for s in sec.SECCIONES}
    lineas += [f"- {pasos[c['seccion']]}: {c['mensaje']}" for c in observaciones] or ["- Sin observaciones."]
    lineas += ["", "Ítems del autochequeo a puntuar (usa el número entre corchetes como item_id):"]
    lineas += [f"[{i['id']}] {i['seccion']}: {i['descripcion']} (máx. {_puntos(i['puntaje_max'])} pts)"
               for i in items]
    lineas += ["", "Revisa estos eslabones, en este orden: " + "; ".join(ESLABONES) + ".",
               "En cada eslabón, estado es ok o ajustar; si es ajustar, incluye una pregunta para el docente."]
    if con_esquema:  # modo manual: Claude necesita el esquema en el texto (con Groq va en la llamada)
        lineas += ["El JSON debe cumplir este esquema:", json.dumps(ESQUEMA, ensure_ascii=False, indent=1)]
    return "\n".join(lineas)


def armar_pedido(eppa, usuario_id):
    """Pedido de la revisión. Lanza prompts.FaltaPlantilla si falta una capa activa."""
    seccion = sec.POR_SLUG["revision"]
    datos, items = ayuda_ia.datos(eppa, seccion), items_activos()
    manual, versiones = prompts.armar("alineacion", tipo=eppa["tipo"], datos=datos, anexo=_anexo(eppa, items))
    if ia.es_automatico(ia.proveedor_de("alineacion")):
        # Groq: el esquema va como JSON Schema en la llamada (structured outputs), no en el prompt.
        texto, _ = prompts.armar("alineacion", tipo=eppa["tipo"], datos=datos,
                                 anexo=_anexo(eppa, items, con_esquema=False))
        pedido = ia.armar_pedido("alineacion", texto, esquema=ESQUEMA, versiones=versiones)
        pedido.estructurado, pedido.prompt_manual = True, manual
    else:
        pedido = ia.armar_pedido("alineacion", manual, esquema=ESQUEMA, versiones=versiones)
    pedido.contexto = {"usuario_id": usuario_id, "eppa_id": eppa["id"], "seccion": "revision"}
    pedido.terminos_excluidos = acu.terminos(eppa)
    return pedido


def _codigos_del_programa(eppa):
    filas = consultar(
        "SELECT o.codigo AS oa, ae.codigo AS ae FROM plan_anual pa "
        "JOIN programa_tramo t ON t.programa_id = pa.programa_id AND t.estado = 'aprobado' "
        "JOIN objetivo o ON o.tramo_id = t.id "
        "LEFT JOIN aprendizaje_esperado ae ON ae.objetivo_id = o.id WHERE pa.id = %s",
        (eppa["plan_anual_id"],))
    oas = {_normalizar_oa(f["oa"]) for f in filas}
    aes = {re.sub(r"^AE\s*", "", f["ae"] or "", flags=re.I).strip() for f in filas if f["ae"]}
    return oas, aes


def _normalizar_oa(codigo):
    return re.sub(r"\s+", " ", codigo.strip().upper())


def codigos_desconocidos(eppa, datos):
    """Códigos OA/AE mencionados en la respuesta que no existen en el programa del plan."""
    texto = json.dumps(datos, ensure_ascii=False)
    oas, aes = _codigos_del_programa(eppa)
    desconocidos = []
    for m in _OA.finditer(texto):
        codigo = f"OA {m.group(1)}"
        if codigo not in oas and codigo not in desconocidos:
            desconocidos.append(codigo)
    for m in _AE.finditer(texto):
        if m.group(1) not in aes and f"AE {m.group(1)}" not in desconocidos:
            desconocidos.append(f"AE {m.group(1)}")
    return desconocidos


def interpretar(eppa, datos):
    """(revisión lista para guardar, errores). Valida los ítems contra el autochequeo activo."""
    por_id = {i["id"]: i for i in items_activos()}
    errores = [f"items[{n}]: {i['item_id']} no es un ítem del autochequeo activo."
               for n, i in enumerate(datos["items"]) if i["item_id"] not in por_id]
    if errores:
        return None, errores
    items = []
    for i in datos["items"]:
        item = por_id[i["item_id"]]
        maximo = float(item["puntaje_max"])
        items.append({"item_id": item["id"], "seccion": item["seccion"], "descripcion": item["descripcion"],
                      "puntaje": _puntos(min(max(float(i["puntaje"]), 0.0), maximo)),
                      "maximo": _puntos(maximo), "comentario": i.get("comentario") or ""})
    revision = {
        "resumen": datos.get("resumen") or "",
        "eslabones": [{"eslabon": e["eslabon"], "estado": e["estado"], "comentario": e["comentario"],
                       "pregunta": e.get("pregunta") or ""} for e in datos["eslabones"]],
        "items": items,
        "total": _puntos(sum(float(i["puntaje"]) for i in items)),
        "maximo": _puntos(sum(float(i["maximo"]) for i in items)),
        "codigos_desconocidos": codigos_desconocidos(eppa, datos),
    }
    return revision, []


def guardar(eppa_id, revision):
    ejecutar("UPDATE eppa SET revision_json = %s, revision_puntaje = %s, revision_en = NOW() WHERE id = %s",
             (json.dumps(revision, ensure_ascii=False), revision["total"], eppa_id))


ERROR_FORMATO = ("El copiloto no logró armar la revisión con el formato esperado, ni siquiera al reintentar. "
                 "Intenta de nuevo en un rato o pide al administrador usar «copiar prompt» para la revisión.")


def procesar_respuesta(eppa, respuesta):
    """Valida y guarda una respuesta (pegada o automática). Devuelve la respuesta con `texto` =
    resumen del resultado si se guardó, o con `errores` si no."""
    if not respuesta.ok:
        if respuesta.errores and not respuesta.manual and respuesta.proveedor != "manual":
            # Groq ya reintentó: al docente no le sirven los detalles del JSON (quedan en el log).
            respuesta.errores = [ERROR_FORMATO]
        return respuesta
    revision, errores = interpretar(eppa, respuesta.datos)
    if errores:
        respuesta.ok, respuesta.errores = False, errores
        return respuesta
    guardar(eppa["id"], revision)
    respuesta.texto = (f"Revisión guardada: puntaje orientativo {revision['total']} de {revision['maximo']} pts. "
                       f"La verás en la sección Revisión.")
    return respuesta


def ultima(eppa):
    return json.loads(eppa["revision_json"]) if eppa.get("revision_json") else None
