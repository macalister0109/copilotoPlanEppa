"""Instrumento de cada evaluación de K (I04): datos para la IA, pedido y guardado.

Un instrumento por evaluación (eppa_instrumento.evaluacion_id es UNIQUE). Volver a generarlo reemplaza el
contenido y el tipo, pero conserva la exigencia que eligió el docente. La validación del JSON está en
app/services/instrumentos.py.
"""
import json

from ..db import consultar, consultar_uno, ejecutar
from ..services import ia, prompts
from ..services import instrumentos as ins
from . import acuerdo as acu
from . import ayuda_ia
from . import listas
from . import secciones as sec


def evaluacion(eppa_id, evaluacion_id):
    """La evaluación de K con su número y su actividad, solo si es de esa EPPA (si no, None → 404)."""
    evals = listas.filas(listas.LISTAS["k"], eppa_id)
    acts = {a["id"]: (n, a) for n, a in enumerate(listas.filas(listas.LISTAS["j"], eppa_id), 1)}
    for n, e in enumerate(evals, 1):
        if e["id"] == evaluacion_id:
            numero_act, act = acts.get(e["actividad_id"], (None, None))
            return {**e, "numero": n, "actividad_numero": numero_act,
                    "actividad": act["descripcion"] if act else None}
    return None


def obtener(evaluacion_id):
    fila = consultar_uno("SELECT * FROM eppa_instrumento WHERE evaluacion_id = %s", (evaluacion_id,))
    if fila:
        fila["contenido"] = json.loads(fila["contenido"]) if isinstance(fila["contenido"], str) \
            else fila["contenido"]
    return fila


def evaluaciones_con_instrumento(eppa_id):
    return {f["evaluacion_id"] for f in consultar(
        "SELECT evaluacion_id FROM eppa_instrumento WHERE eppa_id = %s", (eppa_id,))}


def _lleno(valor):
    return valor is not None and str(valor).strip() not in ("", "[]")


def datos(eppa, ev, tipo):
    """DATOS del prompt: lo escrito en la EPPA (sin líneas vacías) y la evaluación a instrumentar."""
    d = {k: v for k, v in ayuda_ia.datos(eppa, sec.POR_SLUG["k"]).items()
         if _lleno(v) and k != "Sección a trabajar"}
    actividad = f"Actividad {ev['actividad_numero']}: {ev['actividad']}" if ev["actividad"] else "sin actividad"
    d["Evaluación a instrumentar"] = "\n".join([
        f"Evaluación {ev['numero']} de la sección K",
        f"Propósito: {listas.PROPOSITOS.get(ev['proposito'], ev['proposito'])}",
        f"Instrumento elegido en K: {ev['instrumento']}",
        f"Actividad que evalúa: {actividad}",
        f"Qué evalúa: {ev['que_evalua'] or '(sin completar)'}",
        f"Instrumento a crear: {ins.NOMBRES[tipo]}",
    ])
    return d


def armar_pedido(eppa, ev, tipo, usuario_id):
    """Pedido de IA. Con Groq el esquema va en la llamada (structured outputs); para Claude, la forma del JSON
    va en el prompt. Lanza prompts.FaltaPlantilla si falta una capa activa."""
    d = datos(eppa, ev, tipo)
    manual, versiones = prompts.armar("instrumento", tipo=eppa["tipo"], datos=d, instrumento=tipo,
                                      anexo=ins.formato_para_prompt(tipo))
    if ia.es_automatico(ia.proveedor_de("instrumento")):
        texto, _ = prompts.armar("instrumento", tipo=eppa["tipo"], datos=d, instrumento=tipo)
        pedido = ia.armar_pedido("instrumento", texto, esquema=ins.esquema(tipo), versiones=versiones)
        pedido.estructurado, pedido.prompt_manual = True, manual
    else:
        pedido = ia.armar_pedido("instrumento", manual, esquema=ins.esquema(tipo), versiones=versiones)
    pedido.validador = lambda datos_ia: ins.validar(tipo, datos_ia)
    pedido.contexto = {"usuario_id": usuario_id, "eppa_id": eppa["id"], "seccion": "k"}
    pedido.terminos_excluidos = acu.terminos(eppa)
    pedido.textos_oficiales = ayuda_ia.textos_oficiales(d)
    return pedido


def guardar(eppa_id, evaluacion_id, tipo, contenido, usuario_id):
    """Crea o reemplaza el instrumento de la evaluación (la exigencia se conserva)."""
    ejecutar(
        "INSERT INTO eppa_instrumento (eppa_id, evaluacion_id, tipo, titulo, contenido, actualizado_por) "
        "VALUES (%s, %s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE tipo = VALUES(tipo), "
        "titulo = VALUES(titulo), contenido = VALUES(contenido), actualizado_por = VALUES(actualizado_por)",
        (eppa_id, evaluacion_id, tipo, contenido["titulo"][:200],
         json.dumps(contenido, ensure_ascii=False), usuario_id))
