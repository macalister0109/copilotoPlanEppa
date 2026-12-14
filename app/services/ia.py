"""Capa de IA intercambiable en modo mixto (S9, T09).

Interfaz que usa el resto de la app (nada fuera de `app/services` conoce a los adaptadores):

- `armar_pedido(accion, prompt, esquema=None, versiones=None) -> Pedido`
- `pedir(pedido) -> Respuesta`: usa el proveedor configurado para la acción. Si es manual,
  o si Groq falla, devuelve `manual=True` con el prompt para copiar y un aviso claro.
- `recibir_respuesta(pedido, texto) -> Respuesta`: lo que el docente pega desde Claude;
  extrae el JSON (aunque venga en un bloque ```json o con texto alrededor) y lo valida.

Si `pedido.contexto` trae `usuario_id` (y eppa_id/tramo_id/seccion), cada respuesta queda en
`sugerencia_ia` y las consultas automáticas cuentan para el límite diario (T11, `uso_ia`).

El proveedor de cada acción vive en la tabla `config` (lo edita el admin en T13); la
clave de Groq (`OPENAI_COMPAT_API_KEY`) y el modelo (`GROQ_MODEL`) solo en el `.env`.
"""
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from flask import current_app

from ..db import consultar_uno
from . import prompts, uso_ia

# Acción (como en sugerencia_ia.accion) → clave de config con su proveedor.
ACCIONES = {
    "ideas": "ia_proveedor_ayuda",
    "revisar": "ia_proveedor_ayuda",
    "extraccion": "ia_proveedor_extraccion",
    "alineacion": "ia_proveedor_revision",
}
PROVEEDOR_POR_DEFECTO = {"ia_proveedor_ayuda": "groq"}  # el resto: manual
MODELO_POR_DEFECTO = "openai/gpt-oss-120b"
URL_GROQ = "https://api.groq.com/openai/v1"


@dataclass
class Pedido:
    accion: str
    prompt: str
    esquema: dict | None = None
    versiones: dict = field(default_factory=dict)  # {"sistema_base": 3, "seccion_H": 1, ...}
    contexto: dict = field(default_factory=dict)   # {"usuario_id", "eppa_id", "tramo_id", "seccion"}


@dataclass
class Respuesta:
    ok: bool
    proveedor: str
    texto: str = ""
    datos: object = None          # JSON ya validado (si el pedido traía esquema)
    errores: list = field(default_factory=list)
    manual: bool = False          # el panel debe mostrar "copiar prompt"
    aviso: str = ""               # por qué se ofrece copiar el prompt (vacío si es lo normal)
    prompt: str = ""
    modelo: str = ""
    tokens_entrada: int | None = None
    tokens_salida: int | None = None
    estado: str | None = None     # 'ok' | 'error' | 'cortada' (para sugerencia_ia, T11)

    def a_json(self):
        """Lo que recibe static/js/panel_ia.js al guardar una respuesta pegada (T10)."""
        return {"ok": self.ok, "texto": self.texto, "errores": list(self.errores)}


class ErrorIA(Exception):
    """Falla de un proveedor automático, con un mensaje apto para el docente."""


def leer_config(clave, defecto):
    fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (clave,))
    return fila["valor"] if fila else defecto


# --- Adaptadores ---------------------------------------------------------------------

class ManualAdapter:
    """Copiar prompt: la app no llama a nadie; el docente lo pega en Claude."""
    automatico = False


class FalsoAdapter:
    """Para tests y desarrollo sin red: responde con un eco del prompt."""
    automatico = True

    def pedir(self, pedido):
        return {"texto": f"[respuesta falsa] {pedido.prompt}", "modelo": "falso",
                "tokens_entrada": 0, "tokens_salida": 0, "cortada": False}


class OpenAICompatAdapter:
    """Groq (o cualquier API compatible con OpenAI): una petición, sin streaming."""
    automatico = True

    def pedir(self, pedido):
        cfg = current_app.config
        clave = cfg.get("OPENAI_COMPAT_API_KEY")
        if not clave:
            raise ErrorIA("La IA automática no está configurada en el servidor.")
        base = (cfg.get("OPENAI_COMPAT_BASE_URL") or URL_GROQ).rstrip("/")
        modelo = cfg.get("GROQ_MODEL") or MODELO_POR_DEFECTO
        cuerpo = json.dumps({
            "model": modelo,
            "messages": [{"role": "user", "content": pedido.prompt}],
        }).encode()
        req = urllib.request.Request(
            f"{base}/chat/completions", data=cuerpo, method="POST",
            headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json",
                     # El User-Agent por defecto de urllib lo bloquean algunos CDN.
                     "User-Agent": "copiloto-eppa/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=cfg.get("IA_TIMEOUT", 30)) as r:
                datos = json.loads(r.read())
        except urllib.error.HTTPError as exc:
            raise ErrorIA(_mensaje_http(exc.code)) from None
        except (TimeoutError, urllib.error.URLError) as exc:
            if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None),
                                                           TimeoutError):
                raise ErrorIA("Groq tardó demasiado en responder.") from None
            raise ErrorIA("No se pudo conectar con Groq.") from None
        except ValueError:
            raise ErrorIA("Groq devolvió una respuesta que no se entiende.") from None
        try:
            eleccion = datos["choices"][0]
            uso = datos.get("usage") or {}
            return {"texto": eleccion["message"]["content"] or "",
                    "modelo": datos.get("model") or modelo,
                    "tokens_entrada": uso.get("prompt_tokens"),
                    "tokens_salida": uso.get("completion_tokens"),
                    "cortada": eleccion.get("finish_reason") == "length"}
        except (KeyError, IndexError, TypeError):
            raise ErrorIA("Groq devolvió una respuesta que no se entiende.") from None


def _mensaje_http(codigo):
    if codigo == 429:
        return "Se agotó por ahora la cuota gratuita de Groq."
    if codigo in (401, 403):
        return "Groq rechazó la clave de acceso configurada en el servidor."
    return f"Groq respondió con un error (código {codigo})."


ADAPTADORES = {"groq": OpenAICompatAdapter, "manual": ManualAdapter, "falso": FalsoAdapter}


# --- Interfaz -----------------------------------------------------------------------

def hay_clave_groq():
    """Si el servidor tiene la clave de Groq (para avisar al admin; la clave nunca sale de aquí)."""
    return bool(current_app.config.get("OPENAI_COMPAT_API_KEY"))


def proveedor_de(accion):
    clave = ACCIONES[accion]
    nombre = leer_config(clave, PROVEEDOR_POR_DEFECTO.get(clave, "manual"))
    return nombre if nombre in ADAPTADORES else "manual"


def armar_pedido(accion, prompt, esquema=None, versiones=None):
    if accion not in ACCIONES:
        raise ValueError(f"Acción de IA desconocida: {accion!r}")
    # "armado": versión del código que arma el prompt (formato por tarea, verificaciones), para
    # saber con qué reglas se generó cada sugerencia guardada en sugerencia_ia.
    versiones = {**(versiones or {}), "armado": prompts.VERSION_ARMADO}
    return Pedido(accion=accion, prompt=prompt, esquema=esquema, versiones=versiones)


def pedir(pedido):
    # Groq gratis: 8.000 tokens por minuto. El tamaño aproximado (caracteres / 4) permite vigilarlo.
    current_app.logger.info("prompt %s: %d caracteres, ~%d tokens", pedido.accion, len(pedido.prompt),
                            len(pedido.prompt) // 4)
    nombre = proveedor_de(pedido.accion)
    adaptador = ADAPTADORES[nombre]()
    if not adaptador.automatico:
        return Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.prompt)
    usuario_id = (pedido.contexto or {}).get("usuario_id")
    if usuario_id and not uso_ia.reservar(usuario_id):
        limite = uso_ia.limite_diario(usuario_id)
        return Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.prompt,
                         aviso=(f"Llegaste al límite de {limite} consulta{'s' if limite != 1 else ''} "
                                f"automática{'s' if limite != 1 else ''} de hoy. "
                                f"Copia el prompt y pégalo en Claude."))
    try:
        r = adaptador.pedir(pedido)
    except ErrorIA as exc:
        respuesta = Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.prompt,
                              aviso=f"{exc} Copia el prompt y pégalo en Claude.", estado="error")
        uso_ia.registrar(pedido, respuesta)
        return respuesta
    datos, errores = _interpretar(r["texto"], pedido.esquema)
    respuesta = Respuesta(
        ok=not errores, proveedor=nombre, texto=r["texto"].strip(), datos=datos,
        errores=errores, prompt=pedido.prompt, modelo=r["modelo"],
        tokens_entrada=r["tokens_entrada"], tokens_salida=r["tokens_salida"],
        estado="cortada" if r["cortada"] else ("ok" if not errores else "error"),
    )
    if usuario_id:
        uso_ia.sumar_tokens(usuario_id, r["tokens_entrada"], r["tokens_salida"])
    uso_ia.registrar(pedido, respuesta)
    return respuesta


def recibir_respuesta(pedido, texto):
    texto = (texto or "").strip()
    if not texto:
        return Respuesta(ok=False, proveedor="manual", errores=["Pega la respuesta antes de guardar."],
                         prompt=pedido.prompt, estado="error")
    datos, errores = _interpretar(texto, pedido.esquema)
    respuesta = Respuesta(ok=not errores, proveedor="manual", texto=texto, datos=datos,
                          errores=errores, prompt=pedido.prompt, modelo="manual",
                          estado="error" if errores else "ok")
    uso_ia.registrar(pedido, respuesta)  # lo pegado se registra, pero no cuenta para el límite
    return respuesta


def _interpretar(texto, esquema):
    """(datos, errores): sin esquema el texto vale tal cual; con esquema, JSON validado."""
    if esquema is None:
        return None, []
    try:
        datos = extraer_json(texto)
    except ValueError as exc:
        return None, [str(exc)]
    errores = validar_esquema(datos, esquema)
    return (None if errores else datos), errores


# --- JSON tolerante ------------------------------------------------------------------

_BLOQUE = re.compile(r"```[ \t]*(?:json)?[ \t]*\n?(.*?)```", re.S | re.I)


def extraer_json(texto):
    """El JSON de la respuesta: completa, dentro de ```json ... ``` o con texto alrededor."""
    texto = texto.strip()
    candidatos = [texto] + [m.group(1).strip() for m in _BLOQUE.finditer(texto)]
    ultimo_error = None
    for c in candidatos:
        try:
            return json.loads(c)
        except json.JSONDecodeError as exc:
            ultimo_error = exc
    # Texto alrededor sin bloque: desde la primera llave o corchete.
    inicio = min((i for i in (texto.find("{"), texto.find("[")) if i >= 0), default=-1)
    if inicio < 0:
        raise ValueError("No encontré un JSON en la respuesta pegada.")
    try:
        datos, _fin = json.JSONDecoder().raw_decode(texto[inicio:])
        return datos
    except json.JSONDecodeError as exc:
        # Si había un bloque ```json, su error es el más útil para el docente.
        error = ultimo_error if len(candidatos) > 1 else exc
        raise ValueError(f"El JSON no es válido cerca de la línea {error.lineno}, "
                         f"columna {error.colno}. Pide a Claude que lo corrija.") from None


# --- Validación de esquema (subconjunto de JSON Schema, con errores en español) ------------

_TIPOS = {
    "object": ("un objeto", lambda v: isinstance(v, dict)),
    "array": ("una lista", lambda v: isinstance(v, list)),
    "string": ("texto", lambda v: isinstance(v, str)),
    "integer": ("número entero", lambda v: isinstance(v, int) and not isinstance(v, bool)),
    "number": ("número", lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)),
    "boolean": ("verdadero o falso", lambda v: isinstance(v, bool)),
    "null": ("null", lambda v: v is None),
}


def validar_esquema(datos, esquema, ruta=""):
    """Lista de errores legibles ("objetivos[0].codigo: falta este campo"); vacía si es válido.

    Soporta: type (uno o lista), enum, required, properties, items, minItems, minLength.
    """
    donde = ruta or "(raíz)"
    errores = []
    tipos = esquema.get("type")
    if tipos is not None:
        tipos = [tipos] if isinstance(tipos, str) else tipos
        if not any(_TIPOS[t][1](datos) for t in tipos):
            nombres = " o ".join(_TIPOS[t][0] for t in tipos)
            return [f"{donde}: debe ser {nombres}"]
    if "enum" in esquema and datos not in esquema["enum"]:
        errores.append(f"{donde}: debe ser uno de {', '.join(map(str, esquema['enum']))}")
    if isinstance(datos, str) and len(datos.strip()) < esquema.get("minLength", 0):
        errores.append(f"{donde}: no puede estar vacío" if esquema["minLength"] == 1
                       else f"{donde}: debe tener al menos {esquema['minLength']} caracteres")
    if isinstance(datos, dict):
        for clave in esquema.get("required", []):
            if clave not in datos:
                errores.append(f"{_unir(ruta, clave)}: falta este campo")
        for clave, sub in esquema.get("properties", {}).items():
            if clave in datos:
                errores += validar_esquema(datos[clave], sub, _unir(ruta, clave))
    if isinstance(datos, list):
        minimo = esquema.get("minItems", 0)
        if len(datos) < minimo:
            errores.append(f"{donde}: debe tener al menos {minimo} elemento"
                           f"{'s' if minimo != 1 else ''}")
        if "items" in esquema:
            for i, item in enumerate(datos):
                errores += validar_esquema(item, esquema["items"], f"{ruta}[{i}]")
    return errores


def _unir(ruta, clave):
    return f"{ruta}.{clave}" if ruta else clave
