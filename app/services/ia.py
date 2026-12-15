"""Capa de IA intercambiable en modo mixto (S9, T09).

Interfaz que usa el resto de la app (nada fuera de `app/services` conoce a los adaptadores):

- `armar_pedido(accion, prompt, esquema=None, versiones=None) -> Pedido`
- `pedir(pedido) -> Respuesta`: usa el proveedor configurado para la acción. Si es manual,
  o si Groq falla, devuelve `manual=True` con el prompt para copiar y un aviso claro.
- `recibir_respuesta(pedido, texto) -> Respuesta`: lo que el docente pega desde Claude;
  extrae el JSON (aunque venga en un bloque ```json o con texto alrededor) y lo valida.

Con Groq, una respuesta que no cumple el esquema se reintenta UNA vez con un mensaje corrector
(mismo pedido, sin contar otra consulta del límite diario). Si `pedido.estructurado`, el esquema va en la
llamada como JSON Schema estricto (structured outputs) y no en el prompt; `pedido.prompt_manual` es el
prompt para copiar (con el esquema pegado) si se cae al modo manual.

Si `pedido.contexto` trae `usuario_id` (y eppa_id/tramo_id/seccion), cada respuesta queda en
`sugerencia_ia` y las consultas automáticas cuentan para el límite diario (T11, `uso_ia`).

El proveedor de cada acción vive en la tabla `config` (lo edita el admin en T13); la
clave de Groq (`OPENAI_COMPAT_API_KEY`) y los modelos (`GROQ_MODEL` y, opcional para «Dame ideas»,
`GROQ_MODEL_IDEAS`) solo en el `.env`.
"""
import json
import math
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

import jsonschema
from flask import current_app

from ..db import consultar_uno
from . import citas, prompts, terminos_alcance, uso_ia

# Acción (como en sugerencia_ia.accion) → clave de config con su proveedor.
ACCIONES = {
    "ideas": "ia_proveedor_ayuda",
    "revisar": "ia_proveedor_ayuda",
    "extraccion": "ia_proveedor_extraccion",
    "alineacion": "ia_proveedor_revision",
    "instrumento": "ia_proveedor_instrumento",
}
# Razonamiento corto (GROQ_RAZONAMIENTO, por defecto "low") solo en las ayudas breves: gasta muchos menos
# tokens. La revisión de alineación usa el razonamiento por defecto del modelo.
ACCIONES_RAZONAMIENTO_CORTO = {"ideas", "revisar"}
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
    estructurado: bool = False    # Groq: `esquema` va como response_format json_schema (fuera del prompt)
    prompt_manual: str = ""       # prompt para copiar si se cae al modo manual (vacío: el mismo `prompt`)
    terminos_excluidos: list = field(default_factory=list)  # del acuerdo de alcance: no deben aparecer
    textos_oficiales: list = field(default_factory=list)    # OA/AE de DATOS: las citas deben ser textuales
    validador: object = None      # f(datos) -> [errores]: reglas que el esquema no expresa (se reintenta igual)

    def para_copiar(self):
        return self.prompt_manual or self.prompt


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
    """Falla de un proveedor automático, con un mensaje apto para el docente. `alternativa`: qué hacer
    mientras tanto (se agrega al aviso)."""

    def __init__(self, mensaje, alternativa="Copia el prompt y pégalo en Claude."):
        super().__init__(mensaje)
        self.alternativa = alternativa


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

    def pedir(self, pedido, extra=()):
        return {"texto": f"[respuesta falsa] {pedido.prompt}", "modelo": "falso",
                "tokens_entrada": 0, "tokens_salida": 0, "cortada": False}


class OpenAICompatAdapter:
    """Groq (o cualquier API compatible con OpenAI): una petición, sin streaming."""
    automatico = True

    def pedir(self, pedido, extra=()):
        """`extra`: mensajes que siguen al prompt (la respuesta anterior y el mensaje corrector)."""
        cfg = current_app.config
        clave = cfg.get("OPENAI_COMPAT_API_KEY")
        if not clave:
            raise ErrorIA("La IA automática no está configurada en el servidor.")
        base = (cfg.get("OPENAI_COMPAT_BASE_URL") or URL_GROQ).rstrip("/")
        modelo = modelo_de(pedido.accion)
        cuerpo = {"model": modelo, "messages": [{"role": "user", "content": pedido.prompt}, *extra]}
        esfuerzo = cfg.get("GROQ_RAZONAMIENTO")
        if esfuerzo and pedido.accion in ACCIONES_RAZONAMIENTO_CORTO and modelo.startswith("openai/gpt-oss"):
            cuerpo["reasoning_effort"] = esfuerzo
        if pedido.estructurado and pedido.esquema:
            cuerpo["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "respuesta", "strict": True, "schema": esquema_estricto(pedido.esquema)}}
        cuerpo = json.dumps(cuerpo).encode()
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
            detalle = _detalle_http(exc)
            current_app.logger.warning("Groq respondió %s (%s): %s", exc.code, modelo, detalle[:500])
            if exc.code == 429:
                raise _error_limite(detalle, exc.headers.get("Retry-After")) from None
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


def _detalle_http(exc):
    """El mensaje de error de Groq (para el log y para saber qué límite se alcanzó)."""
    try:
        cuerpo = exc.read().decode("utf-8", "replace")
    except OSError:
        return ""
    try:
        return str(json.loads(cuerpo)["error"]["message"])
    except (ValueError, KeyError, TypeError):
        return cuerpo


def _segundos_de_espera(detalle, retry_after):
    """«Please try again in 7m12.5s» (o la cabecera Retry-After) en segundos, redondeado hacia arriba."""
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", detalle)
    if m and any(m.groups()):
        h, mi, s = (float(g) if g else 0 for g in m.groups())
        return math.ceil(h * 3600 + mi * 60 + s)
    try:
        return math.ceil(float(retry_after))
    except (TypeError, ValueError):
        return None


def _espera(segundos):
    if segundos is None:
        return "un rato"
    if segundos < 60:
        return f"unos {segundos} segundos"
    return f"unos {math.ceil(segundos / 60)} minutos"


def _error_limite(detalle, retry_after):
    """Groq limita por minuto (se pasa solo) y por día, por modelo: el aviso dice cuál y cuánto esperar."""
    segundos = _segundos_de_espera(detalle, retry_after)
    if "per minute" in detalle:
        return ErrorIA(f"Groq llegó a su límite por minuto. Espera {_espera(segundos)} y vuelve a intentar.",
                       alternativa="O copia el prompt y pégalo en Claude.")
    if "per day" in detalle:
        return ErrorIA(f"Se agotó la cuota diaria gratuita de Groq para este modelo (se libera en "
                       f"{_espera(segundos)}).")
    return ErrorIA(_mensaje_http(429))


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


def modelo_de(accion):
    """Modelo de Groq para la acción: «Dame ideas» puede tener el suyo (GROQ_MODEL_IDEAS), para que
    su cuota en Groq, que se cuenta por modelo, no compita con la de las revisiones."""
    cfg = current_app.config
    if accion == "ideas" and cfg.get("GROQ_MODEL_IDEAS"):
        return cfg["GROQ_MODEL_IDEAS"]
    return cfg.get("GROQ_MODEL") or MODELO_POR_DEFECTO


def es_automatico(proveedor):
    return ADAPTADORES[proveedor].automatico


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
        return Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.para_copiar())
    usuario_id = (pedido.contexto or {}).get("usuario_id")
    if usuario_id and not uso_ia.reservar(usuario_id):
        limite = uso_ia.limite_diario(usuario_id)
        return Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.para_copiar(),
                         aviso=(f"Llegaste al límite de {limite} consulta{'s' if limite != 1 else ''} "
                                f"automática{'s' if limite != 1 else ''} de hoy. "
                                f"Copia el prompt y pégalo en Claude."))
    try:
        r = adaptador.pedir(pedido)
        datos, errores, excluidos = _revisar(pedido, r["texto"])
        if errores or excluidos:  # un solo reintento, con el problema a la vista del modelo
            current_app.logger.warning("respuesta %s se reintenta: formato=%s, excluidos=%s", pedido.accion,
                                       "; ".join(errores[:3]) or "ok", ", ".join(excluidos) or "-")
            r = _sumar(r, adaptador.pedir(pedido, extra=[
                {"role": "assistant", "content": r["texto"]},
                {"role": "user", "content": _corrector(pedido, errores, excluidos)}]))
            datos, errores, excluidos = _revisar(pedido, r["texto"])
    except ErrorIA as exc:
        respuesta = Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.para_copiar(),
                              aviso=f"{exc} {exc.alternativa}", estado="error")
        uso_ia.registrar(pedido, respuesta)
        return respuesta
    texto, datos = _corregir_citas(pedido, r["texto"].strip(), datos)
    respuesta = Respuesta(
        ok=not errores, proveedor=nombre, texto=texto, datos=datos,
        errores=errores, prompt=pedido.prompt, modelo=r["modelo"],
        tokens_entrada=r["tokens_entrada"], tokens_salida=r["tokens_salida"],
        estado="cortada" if r["cortada"] else ("ok" if not errores else "error"),
    )
    if excluidos:
        respuesta.aviso = (f"Ojo: la respuesta menciona temas que el acuerdo excluye ({', '.join(excluidos)}). "
                           f"Revísala antes de usarla.")
    if usuario_id:
        uso_ia.sumar_tokens(usuario_id, r["tokens_entrada"], r["tokens_salida"])
    uso_ia.registrar(pedido, respuesta)
    return respuesta


def _corregir_citas(pedido, texto, datos):
    """Citas no textuales de OA/AE/competencias → sin comillas y con "(paráfrasis)". Con esquema se
    corrigen los textos del JSON (lo que se muestra); el texto crudo queda tal cual en el registro."""
    if not pedido.textos_oficiales:
        return texto, datos
    if pedido.esquema is None:
        return citas.corregir_citas(texto, pedido.textos_oficiales), datos
    return texto, citas.corregir_en(datos, pedido.textos_oficiales)


def _revisar(pedido, texto):
    """(datos, errores de formato, términos excluidos que aparecen en la respuesta)."""
    datos, errores = _interpretar(texto, pedido.esquema, pedido.validador)
    return datos, errores, terminos_alcance.buscar(texto, pedido.terminos_excluidos)


def _corrector(pedido, errores, excluidos):
    partes = []
    if excluidos:
        partes.append(f"Tu respuesta anterior mencionó {', '.join(excluidos)}, que el acuerdo de alcance de "
                      f"esta unidad excluye. Rehazla sin proponer, sugerir ni marcar como faltante nada de eso.")
    if errores:
        partes.append("Tu respuesta anterior no cumple el formato pedido: " + "; ".join(errores[:3]) + ".")
    partes.append("Responde de nuevo solo con el JSON corregido." if pedido.esquema
                  else "Responde de nuevo con el mismo formato.")
    return " ".join(partes)


def _sumar(primera, segunda):
    """La respuesta del reintento, con los tokens de ambas llamadas."""
    def suma(clave):
        valores = [x[clave] for x in (primera, segunda) if x.get(clave) is not None]
        return sum(valores) if valores else None
    return {**segunda, "tokens_entrada": suma("tokens_entrada"), "tokens_salida": suma("tokens_salida")}


def recibir_respuesta(pedido, texto):
    texto = (texto or "").strip()
    if not texto:
        return Respuesta(ok=False, proveedor="manual", errores=["Pega la respuesta antes de guardar."],
                         prompt=pedido.prompt, estado="error")
    datos, errores = _interpretar(texto, pedido.esquema, pedido.validador)
    texto, datos = _corregir_citas(pedido, texto, datos)
    respuesta = Respuesta(ok=not errores, proveedor="manual", texto=texto, datos=datos,
                          errores=errores, prompt=pedido.prompt, modelo="manual",
                          estado="error" if errores else "ok")
    uso_ia.registrar(pedido, respuesta)  # lo pegado se registra, pero no cuenta para el límite
    return respuesta


def _interpretar(texto, esquema, validador=None):
    """(datos, errores): sin esquema el texto vale tal cual; con esquema, JSON validado (y, si el pedido
    trae `validador`, también sus reglas propias)."""
    if esquema is None:
        return None, []
    try:
        datos = extraer_json(texto)
    except ValueError as exc:
        return None, [str(exc)]
    errores = validar_esquema(datos, esquema)
    if not errores and validador:
        errores = validador(datos)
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


# --- Validación de esquema (jsonschema, con errores en español) --------------------------------

_TIPOS = {"object": "un objeto", "array": "una lista", "string": "texto", "integer": "número entero",
          "number": "número", "boolean": "verdadero o falso", "null": "null"}


def validar_esquema(datos, esquema):
    """Lista de errores legibles ("objetivos[0].codigo: falta este campo"); vacía si es válido."""
    validador = jsonschema.Draft202012Validator(esquema)
    errores = []
    for e in sorted(validador.iter_errors(datos), key=lambda e: [str(p) for p in e.absolute_path]):
        ruta = _ruta(e.absolute_path)
        donde = ruta or "(raíz)"
        if e.validator == "required":
            errores += [f"{_unir(ruta, c)}: falta este campo" for c in e.validator_value if c not in e.instance]
        elif e.validator == "type":
            tipos = [e.validator_value] if isinstance(e.validator_value, str) else e.validator_value
            errores.append(f"{donde}: debe ser {' o '.join(_TIPOS[t] for t in tipos)}")
        elif e.validator == "enum":
            errores.append(f"{donde}: debe ser uno de {', '.join(map(str, e.validator_value))}")
        elif e.validator == "minLength":
            errores.append(f"{donde}: no puede estar vacío" if e.validator_value == 1
                           else f"{donde}: debe tener al menos {e.validator_value} caracteres")
        elif e.validator == "minItems":
            n = e.validator_value
            errores.append(f"{donde}: debe tener al menos {n} elemento{'s' if n != 1 else ''}")
        else:
            errores.append(f"{donde}: {e.message}")
    return list(dict.fromkeys(errores))  # "required" llega una vez por campo faltante


def esquema_estricto(esquema):
    """El esquema como lo pide el modo estricto de structured outputs: cada objeto con todas sus
    propiedades en `required` y `additionalProperties: false`, sin minLength/minItems (eso se valida
    aquí, con `validar_esquema`). Los campos opcionales ya deben admitir null."""
    e = {k: v for k, v in esquema.items() if k not in ("minLength", "minItems")}
    if "enum" in e and "type" not in e and all(isinstance(v, str) for v in e["enum"]):
        e["type"] = "string"
    if "properties" in e:
        e["properties"] = {k: esquema_estricto(v) for k, v in e["properties"].items()}
        e["required"] = list(e["properties"])
        e["additionalProperties"] = False
    if "items" in e:
        e["items"] = esquema_estricto(e["items"])
    return e


def _ruta(partes):
    ruta = ""
    for p in partes:
        ruta = f"{ruta}[{p}]" if isinstance(p, int) else _unir(ruta, p)
    return ruta


def _unir(ruta, clave):
    return f"{ruta}.{clave}" if ruta else clave
