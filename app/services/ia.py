"""Capa de IA intercambiable en modo mixto (S9, T09).

Interfaz que usa el resto de la app (nada fuera de `app/services` conoce a los adaptadores):

- `armar_pedido(accion, prompt, esquema=None, versiones=None) -> Pedido`
- `pedir(pedido, proveedor=None) -> Respuesta`: usa la IA elegida (o la de la acción). Si es de copiar y pegar,
  o si Groq falla, devuelve `manual=True` con el prompt para copiar y un aviso claro.
- `recibir_respuesta(pedido, texto, proveedor=None) -> Respuesta`: lo que el docente pega desde Claude, ChatGPT o Gemini;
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

IA01: cada respuesta con error guarda su `motivo` en sugerencia_ia (ver MOTIVOS). Si la falla fue de Groq
(límite, demora, conexión, 5xx, sin clave), la consulta se devuelve al cupo diario; si la respuesta llegó mal
(formato, cortada), no. La alineación tiene su propio timeout (IA_TIMEOUT_ALINEACION) y su propio razonamiento
(`ia_razonamiento_alineacion`, en Administración → IA).
"""
import json
import math
import re
import time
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
# La alineación tiene su propio razonamiento (config, IA01): "" = el del modelo.
CLAVE_RAZONAMIENTO_ALINEACION = "ia_razonamiento_alineacion"
RAZONAMIENTOS = {"": "El del modelo", "low": "Bajo (low)", "medium": "Medio (medium)", "high": "Alto (high)"}

# Tiempos (segundos). gunicorn y nginx cortan a los 120 s: una consulta, con su reintento, debe caber antes.
TIMEOUT_POR_DEFECTO = 30
TIMEOUT_ALINEACION_POR_DEFECTO = 90
TIMEOUT_MAXIMO = 110
MINIMO_REINTENTO = 15   # si queda menos que esto del presupuesto, no se reintenta

# Por qué falló una consulta (sugerencia_ia.motivo). Los de Groq devuelven el cupo diario; además, http_5xx.
MOTIVOS = {
    "limite_groq": "Límite de Groq", "demora": "Groq tardó demasiado", "conexion": "Sin conexión con Groq",
    "sin_clave": "Groq sin clave en el servidor", "formato": "Respuesta sin el formato pedido",
    "cortada": "Respuesta cortada", "pegada_invalida": "Respuesta pegada no válida",
}
DEVUELVEN_CUPO = {"limite_groq", "demora", "conexion", "sin_clave"}
PROVEEDOR_POR_DEFECTO = {"ia_proveedor_ayuda": "groq"}  # el resto: Claude (copiar y pegar)


@dataclass(frozen=True)
class IA:
    nombre: str
    url: str = ""            # dónde pegar el prompt (las de copiar y pegar)
    automatica: bool = False


# Las IA que puede elegir el docente, en el orden en que se muestran. Groq responde sola; las demás
# son de copiar y pegar (el docente usa su propia cuenta: la app no les envía nada).
IAS = {
    "groq": IA("Groq", automatica=True),
    "claude": IA("Claude", "https://claude.ai/new"),
    "chatgpt": IA("ChatGPT", "https://chatgpt.com/"),
    "gemini": IA("Gemini", "https://gemini.google.com/app"),
}
ANTIGUOS = {"manual": "claude"}  # valor guardado antes de que hubiera varias IA de copiar y pegar
CLAVE_OFRECIDAS = "ia_ofrecidas"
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
    destinos: list = field(default_factory=list)  # si Groq cayó: las IA de copiar y pegar que se ofrecen
    sugerencia_id: int | None = None  # fila de sugerencia_ia (R01: la página la usa para mostrar lo enviado)
    motivo: str | None = None     # por qué falló (IA01, ver MOTIVOS); None si salió bien
    estructurado: bool = False    # el formato JSON viajó aparte, como esquema (R01)

    def insumos(self):
        """Lo que la IA recibió de la EPPA (la parte DATOS del prompt), para «Lo que recibió la IA»."""
        return prompts.insumos(self.prompt)

    def para_pegar(self):
        """Las IA de copiar y pegar que el panel ofrece abrir: la elegida o, si Groq cayó, las ofrecidas."""
        elegida = normalizar(self.proveedor)
        if elegida in IAS and not IAS[elegida].automatica:
            return [elegida]
        return list(self.destinos) or ["claude"]

    def donde_pegar(self):
        """«ChatGPT»; «Claude o Gemini»; «Claude, ChatGPT o Gemini»."""
        nombres = [IAS[x].nombre for x in self.para_pegar()]
        return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " o " + nombres[-1]

    def a_json(self):
        """Lo que recibe static/js/panel_ia.js al guardar una respuesta pegada (T10)."""
        return {"ok": self.ok, "texto": self.texto, "errores": list(self.errores)}


class ErrorIA(Exception):
    """Falla de un proveedor automático, con un mensaje apto para el docente. `alternativa`: qué hacer
    mientras tanto (se agrega al aviso). `motivo`: para sugerencia_ia (IA01)."""

    def __init__(self, mensaje, alternativa="Copia el prompt y pégalo en otra IA.", motivo="conexion"):
        super().__init__(mensaje)
        self.alternativa = alternativa
        self.motivo = motivo


def nombre_motivo(motivo):
    """«Groq tardó demasiado»; «Groq respondió 503»; «Sin motivo registrado» (filas antiguas)."""
    if not motivo:
        return "Sin motivo registrado"
    if motivo.startswith("http_"):
        return f"Groq respondió {motivo[5:]}"
    return MOTIVOS.get(motivo, motivo)


def devuelve_cupo(motivo):
    """Si la consulta vuelve al cupo diario: la falla fue de Groq, no de la respuesta."""
    return motivo in DEVUELVEN_CUPO or bool(re.fullmatch(r"http_5\d\d", motivo or ""))


def timeout_de(accion):
    cfg = current_app.config
    if accion == "alineacion":
        return cfg.get("IA_TIMEOUT_ALINEACION", TIMEOUT_ALINEACION_POR_DEFECTO)
    return cfg.get("IA_TIMEOUT", TIMEOUT_POR_DEFECTO)


def tiempo_para_reintentar(transcurrido, normal):
    """Timeout del reintento: el de siempre si cabe en el presupuesto (TIMEOUT_MAXIMO), lo que quede si no, y
    None si queda muy poco (no se reintenta: nginx cortaría la petición)."""
    restante = math.floor(TIMEOUT_MAXIMO - transcurrido)
    if restante < MINIMO_REINTENTO:
        return None
    return min(normal, restante)


def razonamiento(accion, modelo):
    """`reasoning_effort` para Groq (solo modelos gpt-oss), o None."""
    if not modelo.startswith("openai/gpt-oss"):
        return None
    if accion == "alineacion":
        valor = str(leer_config(CLAVE_RAZONAMIENTO_ALINEACION, "") or "").strip()
        return valor if valor in RAZONAMIENTOS and valor else None
    if accion in ACCIONES_RAZONAMIENTO_CORTO:
        return current_app.config.get("GROQ_RAZONAMIENTO") or None
    return None


def leer_config(clave, defecto):
    fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (clave,))
    return fila["valor"] if fila else defecto


# --- Adaptadores ---------------------------------------------------------------------

class ManualAdapter:
    """Copiar y pegar: la app no llama a nadie; el docente pega el prompt en Claude, ChatGPT o Gemini."""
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

    def pedir(self, pedido, extra=(), timeout=None):
        """`extra`: mensajes que siguen al prompt (la respuesta anterior y el mensaje corrector). `timeout`: el
        del reintento, si queda menos tiempo que el de siempre (IA01)."""
        cfg = current_app.config
        clave = cfg.get("OPENAI_COMPAT_API_KEY")
        if not clave:
            raise ErrorIA("La IA automática no está configurada en el servidor.", motivo="sin_clave")
        base = (cfg.get("OPENAI_COMPAT_BASE_URL") or URL_GROQ).rstrip("/")
        modelo = modelo_de(pedido.accion)
        cuerpo = {"model": modelo, "messages": [{"role": "user", "content": pedido.prompt}, *extra]}
        esfuerzo = razonamiento(pedido.accion, modelo)
        if esfuerzo:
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
            with urllib.request.urlopen(req, timeout=timeout or timeout_de(pedido.accion)) as r:
                datos = json.loads(r.read())
        except urllib.error.HTTPError as exc:
            detalle = _detalle_http(exc)
            current_app.logger.warning("Groq respondió %s (%s, %s): %s", exc.code, pedido.accion, modelo,
                                       detalle[:500])
            if exc.code == 429:
                raise _error_limite(detalle, exc.headers.get("Retry-After")) from None
            raise ErrorIA(_mensaje_http(exc.code), motivo=f"http_{exc.code}") from None
        except (TimeoutError, urllib.error.URLError) as exc:
            demora = isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)
            motivo = "demora" if demora else "conexion"
            current_app.logger.warning("Groq %s (%s, %s, timeout %s s): %s", motivo, pedido.accion, modelo,
                                       timeout or timeout_de(pedido.accion), exc)
            if demora:
                raise ErrorIA("Groq tardó demasiado en responder.", motivo=motivo) from None
            raise ErrorIA("No se pudo conectar con Groq.", motivo=motivo) from None
        except ValueError:
            raise ErrorIA("Groq devolvió una respuesta que no se entiende.", motivo="formato") from None
        try:
            eleccion = datos["choices"][0]
            uso = datos.get("usage") or {}
            return {"texto": eleccion["message"]["content"] or "",
                    "modelo": datos.get("model") or modelo,
                    "tokens_entrada": uso.get("prompt_tokens"),
                    "tokens_salida": uso.get("completion_tokens"),
                    "cortada": eleccion.get("finish_reason") == "length"}
        except (KeyError, IndexError, TypeError):
            raise ErrorIA("Groq devolvió una respuesta que no se entiende.", motivo="formato") from None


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
                       alternativa="O copia el prompt y pégalo en otra IA.", motivo="limite_groq")
    if "per day" in detalle:
        return ErrorIA(f"Se agotó la cuota diaria gratuita de Groq para este modelo (se libera en "
                       f"{_espera(segundos)}).", motivo="limite_groq")
    return ErrorIA(_mensaje_http(429), motivo="limite_groq")


def _mensaje_http(codigo):
    if codigo == 429:
        return "Se agotó por ahora la cuota gratuita de Groq."
    if codigo in (401, 403):
        return "Groq rechazó la clave de acceso configurada en el servidor."
    return f"Groq respondió con un error (código {codigo})."


ADAPTADORES = {"groq": OpenAICompatAdapter, "claude": ManualAdapter, "chatgpt": ManualAdapter,
               "gemini": ManualAdapter, "falso": FalsoAdapter}  # falso: solo tests y desarrollo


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


def normalizar(nombre):
    """Nombre de IA guardado o enviado → el actual («manual» → «claude»)."""
    nombre = (nombre or "").strip()
    return ANTIGUOS.get(nombre, nombre)


def nombre_ia(proveedor):
    """«ChatGPT», «Claude»…; «la IA» si no es una de las conocidas."""
    ia = IAS.get(normalizar(proveedor))
    return ia.nombre if ia else "la IA"


def proveedor_de(accion):
    """La IA por defecto de la acción (la elige el admin). Desconocida → Claude."""
    clave = ACCIONES[accion]
    nombre = normalizar(leer_config(clave, PROVEEDOR_POR_DEFECTO.get(clave, "claude")))
    return nombre if nombre in ADAPTADORES else "claude"


def ofrecidas():
    """Las IA que el admin ofrece a los docentes, en el orden de IAS (nunca ninguna: entonces todas)."""
    guardadas = {normalizar(x) for x in leer_config(CLAVE_OFRECIDAS, ",".join(IAS)).split(",")}
    return [x for x in IAS if x in guardadas] or list(IAS)


def es_pegada(proveedor):
    """Si la respuesta viene de una IA de copiar y pegar (lo que el docente pegó), no de una automática."""
    p = IAS.get(normalizar(proveedor))
    return p is not None and not p.automatica


def de_copiar():
    """Las IA de copiar y pegar que se ofrecen (Claude si el admin solo ofrece Groq)."""
    return [x for x in ofrecidas() if not IAS[x].automatica] or ["claude"]


def elegir(accion, valor):
    """La IA que eligió el docente si se ofrece; si no (o no eligió), la de la acción."""
    valor = normalizar(valor)
    return valor if valor in ofrecidas() else proveedor_de(accion)


def armar_pedido(accion, prompt, esquema=None, versiones=None):
    if accion not in ACCIONES:
        raise ValueError(f"Acción de IA desconocida: {accion!r}")
    # "armado": versión del código que arma el prompt (formato por tarea, verificaciones), para
    # saber con qué reglas se generó cada sugerencia guardada en sugerencia_ia.
    versiones = {**(versiones or {}), "armado": prompts.VERSION_ARMADO}
    return Pedido(accion=accion, prompt=prompt, esquema=esquema, versiones=versiones)


MAX_AJUSTES_POR_DEFECTO = 4
MAX_AJUSTES_TOPE = 10


def max_ajustes():
    """Ajustes permitidos por respuesta en «Pide un ajuste» (R04): config `ia_max_ajustes`, de 0 a 10."""
    valor = str(leer_config("ia_max_ajustes", MAX_AJUSTES_POR_DEFECTO)).strip()
    return int(valor) if valor.isdigit() and int(valor) <= MAX_AJUSTES_TOPE else MAX_AJUSTES_POR_DEFECTO


def _texto_conversacion(conversacion):
    """La conversación que siguió al prompt, para «Prompt enviado» y el registro (R03)."""
    turnos = [f"{'Docente' if m['role'] == 'user' else 'Copiloto'}: {m['content']}" for m in conversacion]
    return "\n\n=== CONVERSACIÓN ===\n" + "\n\n".join(turnos)


def pedir(pedido, proveedor=None, conversacion=()):
    """`conversacion` (R03): mensajes que siguen al prompt (respuestas anteriores y ajustes del docente)."""
    # Groq gratis: 8.000 tokens por minuto. El tamaño aproximado (caracteres / 4) permite vigilarlo.
    current_app.logger.info("prompt %s: %d caracteres, ~%d tokens", pedido.accion, len(pedido.prompt),
                            len(pedido.prompt) // 4)
    nombre = proveedor if proveedor in ADAPTADORES else proveedor_de(pedido.accion)
    adaptador = ADAPTADORES[nombre]()
    if not adaptador.automatico:
        return Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.para_copiar())
    usuario_id = (pedido.contexto or {}).get("usuario_id")
    if usuario_id and not uso_ia.reservar(usuario_id):
        limite = uso_ia.limite_diario(usuario_id)
        return Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.para_copiar(), destinos=de_copiar(),
                         aviso=(f"Llegaste al límite de {limite} consulta{'s' if limite != 1 else ''} "
                                f"automática{'s' if limite != 1 else ''} de hoy. "
                                f"Copia el prompt y pégalo en otra IA."))
    conversacion = list(conversacion)
    inicio = time.monotonic()
    try:
        r = adaptador.pedir(pedido, extra=conversacion) if conversacion else adaptador.pedir(pedido)
        datos, errores, excluidos = _revisar(pedido, r["texto"])
        normal = timeout_de(pedido.accion)
        plazo = tiempo_para_reintentar(time.monotonic() - inicio, normal)
        if (errores or excluidos) and plazo is None:
            current_app.logger.warning("respuesta %s sin reintento: no queda tiempo", pedido.accion)
        elif errores or excluidos:  # un solo reintento, con el problema a la vista del modelo
            current_app.logger.warning("respuesta %s se reintenta: formato=%s, excluidos=%s", pedido.accion,
                                       "; ".join(errores[:3]) or "ok", ", ".join(excluidos) or "-")
            # El timeout solo se pasa si es menor que el de siempre (hay tests que reemplazan `pedir`).
            menos = {"timeout": plazo} if plazo < normal else {}
            r = _sumar(r, adaptador.pedir(pedido, extra=[
                *conversacion,
                {"role": "assistant", "content": r["texto"]},
                {"role": "user", "content": _corrector(pedido, errores, excluidos)}], **menos))
            datos, errores, excluidos = _revisar(pedido, r["texto"])
    except ErrorIA as exc:
        respuesta = Respuesta(ok=False, proveedor=nombre, manual=True, prompt=pedido.para_copiar(),
                              aviso=f"{exc} {exc.alternativa}", estado="error", destinos=de_copiar(),
                              motivo=exc.motivo)
        if usuario_id and devuelve_cupo(exc.motivo):
            uso_ia.devolver(usuario_id)
        uso_ia.registrar(pedido, respuesta)
        return respuesta
    texto, datos = _corregir_citas(pedido, r["texto"].strip(), datos)
    respuesta = Respuesta(
        ok=not errores, proveedor=nombre, texto=texto, datos=datos,
        errores=errores, prompt=pedido.prompt + (_texto_conversacion(conversacion) if conversacion else ""),
        modelo=r["modelo"],
        tokens_entrada=r["tokens_entrada"], tokens_salida=r["tokens_salida"],
        estado="cortada" if r["cortada"] else ("ok" if not errores else "error"),
        motivo="cortada" if r["cortada"] else ("formato" if errores else None),
    )
    if excluidos:
        respuesta.aviso = (f"Ojo: la respuesta menciona temas que el acuerdo excluye ({', '.join(excluidos)}). "
                           f"Revísala antes de usarla.")
    respuesta.estructurado = pedido.estructurado
    if usuario_id:
        uso_ia.sumar_tokens(usuario_id, r["tokens_entrada"], r["tokens_salida"])
    respuesta.sugerencia_id = uso_ia.registrar(pedido, respuesta)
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


def recibir_respuesta(pedido, texto, proveedor=None):
    """Lo que el docente pega desde la IA de copiar y pegar `proveedor` (desconocida → Claude)."""
    proveedor = normalizar(proveedor)
    if proveedor not in IAS or IAS[proveedor].automatica:
        proveedor = "claude"
    texto = (texto or "").strip()
    if not texto:
        return Respuesta(ok=False, proveedor=proveedor, errores=["Pega la respuesta antes de guardar."],
                         prompt=pedido.prompt, estado="error")
    datos, errores = _interpretar(texto, pedido.esquema, pedido.validador)
    texto, datos = _corregir_citas(pedido, texto, datos)
    respuesta = Respuesta(ok=not errores, proveedor=proveedor, texto=texto, datos=datos,
                          errores=errores, prompt=pedido.para_copiar(), modelo=proveedor,
                          estado="error" if errores else "ok", motivo="pegada_invalida" if errores else None)
    # Lo pegado se registra (con el prompt que se copió), pero no cuenta para el límite.
    respuesta.sugerencia_id = uso_ia.registrar(pedido, respuesta)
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
                         f"columna {error.colno}. Pide a la IA que lo corrija.") from None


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
