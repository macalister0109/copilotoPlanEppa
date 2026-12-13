"""Extracción de OA por tramo (T16): esquemas, armado del prompt y guardado del resultado.

Los esquemas viven aquí y solo aquí: se copian dentro del prompt (para que Claude o Groq
sepan qué devolver) y con ellos mismos se valida la respuesta.
"""
import json
import os
from functools import lru_cache

from pypdf import PdfReader

from ..db import consultar_uno, ejecutar
from ..services import ia, prompts
from . import modelo as m
from .verificacion import verificar

_TEXTO = {"type": "string", "minLength": 1}
_CODIGO_OPCIONAL = {"type": ["string", "null"]}

ESQUEMAS = {
    "EMTP": {
        "type": "object",
        "required": ["modulo", "objetivos"],
        "properties": {
            "modulo": {"type": "string"},
            "objetivos": {"type": "array", "minItems": 1, "items": {
                "type": "object",
                "required": ["codigo", "tipo", "texto", "aprendizajes_esperados"],
                "properties": {
                    "codigo": _TEXTO,
                    "tipo": {"enum": ["OA", "OA_generico"]},
                    "texto": _TEXTO,
                    "aprendizajes_esperados": {"type": "array", "items": {
                        "type": "object",
                        "required": ["codigo", "texto", "criterios"],
                        "properties": {
                            "codigo": _TEXTO,
                            "texto": _TEXTO,
                            "criterios": {"type": "array", "items": {
                                "type": "object", "required": ["texto"],
                                "properties": {"codigo": _CODIGO_OPCIONAL, "texto": _TEXTO},
                            }},
                        },
                    }},
                },
            }},
            "sugerencias": {"type": "array", "items": {"type": "string"}},
        },
    },
    "FG": {
        "type": "object",
        "required": ["objetivos"],
        "properties": {
            "asignatura": {"type": "string"},
            "nivel": {"type": "string"},
            "unidad": {"type": "string"},
            "objetivos": {"type": "array", "minItems": 1, "items": {
                "type": "object",
                "required": ["codigo", "tipo", "texto", "indicadores"],
                "properties": {
                    "codigo": _TEXTO,
                    "tipo": {"enum": ["OA", "OA_habilidad", "OA_actitud"]},
                    "texto": _TEXTO,
                    "indicadores": {"type": "array", "items": _TEXTO},
                },
            }},
            "actividades_sugeridas": {"type": "array", "items": {
                "type": "object", "required": ["titulo"],
                "properties": {"titulo": _TEXTO, "resumen": {"type": ["string", "null"]}},
            }},
        },
    },
}


class TramoAprobado(Exception):
    """Un tramo aprobado no se vuelve a extraer: se pide una nueva versión (T18)."""


def obtener_tramo(tramo_id):
    return consultar_uno(
        "SELECT t.*, p.tipo, p.titulo AS programa, p.pdf_ruta, a.nombre AS asignatura "
        "FROM programa_tramo t JOIN programa p ON p.id = t.programa_id "
        "JOIN asignatura_modulo a ON a.id = t.asignatura_modulo_id WHERE t.id = %s",
        (tramo_id,),
    )


@lru_cache(maxsize=16)
def _texto_cacheado(ruta, desde, hasta):
    # El PDF se guarda con su SHA-256 como nombre: el contenido de una ruta nunca cambia.
    lector = PdfReader(ruta)
    return "\n\n".join(f"--- Página {n} ---\n{(lector.pages[n - 1].extract_text() or '').strip()}"
                       for n in range(desde, hasta + 1))


def texto_del_tramo(tramo):
    """Texto de las páginas del tramo, con una marca por página. None si falta el PDF.

    Se guarda en memoria: la revisión (T18a) lo usa en cada clic para marcar lo no encontrado.
    """
    ruta = m.ruta_pdf(tramo)
    if not os.path.exists(ruta):
        return None
    return _texto_cacheado(ruta, tramo["pagina_desde"], tramo["pagina_hasta"])


def armar_pedido(tramo):
    """Pedido de IA con el prompt de extracción. None si falta el archivo PDF."""
    fuente = texto_del_tramo(tramo)
    if fuente is None:
        return None
    esquema = ESQUEMAS[tramo["tipo"]]
    anexo = ("Esquema JSON que debe cumplir la respuesta:\n"
             + json.dumps(esquema, ensure_ascii=False, indent=1))
    texto, versiones = prompts.armar("extraccion", tipo=tramo["tipo"], datos=fuente, anexo=anexo)
    return ia.armar_pedido("extraccion", texto, esquema=esquema, versiones=versiones)


def _id_plantilla(pedido):
    clave, version = next(iter(pedido.versiones.items()))
    fila = consultar_uno("SELECT id FROM prompt_plantilla WHERE clave = %s AND version = %s",
                         (clave, version))
    return fila["id"] if fila else None


def resumen(datos, tipo):
    """"2 OA, 3 aprendizajes esperados y 5 criterios" (o indicadores en FG)."""
    def n(cantidad, singular, plural):
        return f"{cantidad} {singular if cantidad == 1 else plural}"
    objetivos = datos["objetivos"]
    if tipo == "EMTP":
        aes = [ae for o in objetivos for ae in o["aprendizajes_esperados"]]
        criterios = sum(len(ae["criterios"]) for ae in aes)
        return (f"{n(len(objetivos), 'OA', 'OA')}, "
                f"{n(len(aes), 'aprendizaje esperado', 'aprendizajes esperados')} y "
                f"{n(criterios, 'criterio', 'criterios')}")
    indicadores = sum(len(o["indicadores"]) for o in objetivos)
    return (f"{n(len(objetivos), 'OA', 'OA')} y "
            f"{n(indicadores, 'indicador', 'indicadores')}")


def _resumen_verificacion(faltan):
    if faltan is None:
        return "No se pudo verificar contra el PDF (no se encuentra el archivo)."
    if not faltan:
        return "Todos los textos están en el PDF."
    n = len(faltan)
    return (f"{n} texto no se encontró literalmente en el PDF" if n == 1 else
            f"{n} textos no se encontraron literalmente en el PDF") + ": revísalos antes de aprobar."


def guardar(tramo, pedido, respuesta):
    """Registra el resultado en el tramo. Devuelve la respuesta (con `texto` = resumen si ok).

    Una respuesta vacía no cambia el estado: no hubo intento real de extracción.
    """
    if tramo["estado"] == "aprobado":
        raise TramoAprobado()
    if respuesta.ok:
        fuente = texto_del_tramo(tramo)
        faltan = None if fuente is None else verificar(respuesta.datos, fuente)
        ejecutar(
            "UPDATE programa_tramo SET estado = 'extraido', extraccion_json = %s, "
            "no_encontrados = %s, error = NULL, prompt_plantilla_id = %s WHERE id = %s",
            (json.dumps(respuesta.datos, ensure_ascii=False),
             None if faltan is None else json.dumps(faltan, ensure_ascii=False),
             _id_plantilla(pedido), tramo["id"]),
        )
        respuesta.texto = (f"Extracción guardada: {resumen(respuesta.datos, tramo['tipo'])}. "
                           f"{_resumen_verificacion(faltan)}")
    elif respuesta.texto:
        ejecutar(
            "UPDATE programa_tramo SET estado = 'error', extraccion_json = NULL, "
            "no_encontrados = NULL, error = %s, "
            "prompt_plantilla_id = %s WHERE id = %s",
            ("\n".join(respuesta.errores), _id_plantilla(pedido), tramo["id"]),
        )
    return respuesta


def pedido_para_respuesta(tramo):
    """Pedido mínimo para validar lo pegado: esquema y versión activa, sin releer el PDF."""
    clave = f"extraccion_{tramo['tipo']}"
    fila = consultar_uno(
        "SELECT version FROM prompt_plantilla WHERE clave = %s AND activa "
        "ORDER BY version DESC LIMIT 1", (clave,))
    versiones = {clave: fila["version"]} if fila else {}
    return ia.armar_pedido("extraccion", "", esquema=ESQUEMAS[tramo["tipo"]], versiones=versiones)


def guardar_revision(tramo, datos):
    """Guarda lo corregido a mano (ya validado) y vuelve a verificar contra el PDF."""
    fuente = texto_del_tramo(tramo)
    faltan = None if fuente is None else verificar(datos, fuente)
    ejecutar(
        "UPDATE programa_tramo SET extraccion_json = %s, no_encontrados = %s WHERE id = %s",
        (json.dumps(datos, ensure_ascii=False),
         None if faltan is None else json.dumps(faltan, ensure_ascii=False), tramo["id"]),
    )
    return _resumen_verificacion(faltan)
