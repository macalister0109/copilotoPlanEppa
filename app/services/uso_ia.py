"""Registro de respuestas y contador diario de la IA (T11).

- `reservar(usuario_id)`: cuenta una consulta automática (Groq) si el docente no llegó a su
  límite del día; si llegó, devuelve False y no se llama al proveedor (se ofrece copiar el prompt).
  El límite es `usuario.limite_ia_diario` o, si es NULL, `config.ia_limite_diario_default` (40).
- `devolver(usuario_id)`: resta la consulta de hoy cuando falló Groq (límite, demora, conexión, 5xx; IA01).
- `registrar(pedido, respuesta)`: una fila en `sugerencia_ia` por cada respuesta, automática o
  pegada desde Claude, con las versiones de prompt usadas (y modelo y tokens si es automática) y el
  prompt enviado o copiado (R01). Devuelve el id de la fila.

El día es el de la base de datos (CURDATE()).
"""
import json

from ..db import consultar_uno, ejecutar

LIMITE_POR_DEFECTO = 40

_SUMAR = ("UPDATE uso_ia SET llamadas = llamadas + 1 "
          "WHERE usuario_id = %s AND fecha = CURDATE() AND llamadas < %s")


def limite_diario(usuario_id):
    fila = consultar_uno("SELECT limite_ia_diario FROM usuario WHERE id = %s", (usuario_id,))
    if fila and fila["limite_ia_diario"] is not None:
        return fila["limite_ia_diario"]
    config = consultar_uno("SELECT valor FROM config WHERE clave = 'ia_limite_diario_default'")
    valor = (config or {}).get("valor", "")
    return int(valor) if str(valor).strip().isdigit() else LIMITE_POR_DEFECTO


def usadas_hoy(usuario_id):
    fila = consultar_uno("SELECT llamadas FROM uso_ia WHERE usuario_id = %s AND fecha = CURDATE()",
                         (usuario_id,))
    return fila["llamadas"] if fila else 0


def reservar(usuario_id):
    """Suma una consulta de hoy si queda cupo. Atómico: el límite se revisa en el mismo UPDATE."""
    limite = limite_diario(usuario_id)
    if limite <= 0:
        return False
    if ejecutar(_SUMAR, (usuario_id, limite)) == 1:
        return True
    # Primera consulta del día (o se llegó al límite): crear la fila; si otra petición la creó
    # justo antes, se intenta sumar una vez más.
    if ejecutar("INSERT IGNORE INTO uso_ia (usuario_id, fecha, llamadas) VALUES (%s, CURDATE(), 1)",
                (usuario_id,)) == 1:
        return True
    return ejecutar(_SUMAR, (usuario_id, limite)) == 1


def devolver(usuario_id):
    """Devuelve la consulta reservada: la falla fue de Groq, no del docente (IA01)."""
    ejecutar("UPDATE uso_ia SET llamadas = llamadas - 1 WHERE usuario_id = %s AND fecha = CURDATE() "
             "AND llamadas > 0", (usuario_id,))


def sumar_tokens(usuario_id, entrada, salida):
    if not entrada and not salida:
        return
    ejecutar("UPDATE uso_ia SET tokens_entrada = tokens_entrada + %s, tokens_salida = tokens_salida + %s "
             "WHERE usuario_id = %s AND fecha = CURDATE()", (entrada or 0, salida or 0, usuario_id))


def registrar(pedido, respuesta):
    """Fila en sugerencia_ia. Sin usuario en el contexto (tests de T09, scripts) no registra."""
    ctx = pedido.contexto or {}
    if not ctx.get("usuario_id"):
        return None
    return ejecutar(
        "INSERT INTO sugerencia_ia (usuario_id, eppa_id, tramo_id, seccion, accion, prompt_versiones, "
        "proveedor, modelo, respuesta, tokens_entrada, tokens_salida, estado, prompt, motivo) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (ctx["usuario_id"], ctx.get("eppa_id"), ctx.get("tramo_id"), ctx.get("seccion"), pedido.accion,
         json.dumps(pedido.versiones or {}, ensure_ascii=False), respuesta.proveedor,
         respuesta.modelo or respuesta.proveedor, respuesta.texto or None,
         respuesta.tokens_entrada, respuesta.tokens_salida,
         respuesta.estado or ("ok" if respuesta.ok else "error"), respuesta.prompt or pedido.prompt,
         respuesta.motivo))


def prompt_de(sugerencia_id, usuario_id, eppa_id, accion):
    """Prompt guardado de una sugerencia (R01), solo si es del mismo docente, EPPA y acción; si no, None."""
    if not str(sugerencia_id or "").isdigit():
        return None
    fila = consultar_uno("SELECT prompt FROM sugerencia_ia WHERE id = %s AND usuario_id = %s AND eppa_id = %s "
                         "AND accion = %s", (int(sugerencia_id), usuario_id, eppa_id, accion))
    return (fila or {}).get("prompt")
