"""T09 – Servicio de IA intercambiable: Groq (API compatible con OpenAI) + copiar prompt (C17, C18).

Groq se reemplaza por un servidor HTTP local levantado en el test: se prueba el código
real de la llamada (cabeceras, cuerpo, errores y timeout) sin salir a internet.
"""
import json
import pathlib
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.db import ejecutar
from app.services import ia

CLAVE_FALSA = secrets.token_urlsafe(24)  # generada: ninguna clave literal en el repo


# --- Servidor falso de Groq -------------------------------------------------------

class _Groq(BaseHTTPRequestHandler):
    """Responde según `self.server.modo`; guarda la última petición en `self.server.ultima`."""

    def do_POST(self):
        largo = int(self.headers.get("Content-Length", 0))
        self.server.ultima = {"ruta": self.path, "auth": self.headers.get("Authorization"),
                              "cuerpo": json.loads(self.rfile.read(largo))}
        modo = self.server.modo
        if modo == "lento":
            time.sleep(2)
        codigo, cuerpo = {
            "ok": (200, {"model": "openai/gpt-oss-120b",
                         "choices": [{"message": {"content": self.server.contenido},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 120, "completion_tokens": 45}}),
            "cortada": (200, {"model": "openai/gpt-oss-120b",
                              "choices": [{"message": {"content": "Idea 1: ..."},
                                           "finish_reason": "length"}],
                              "usage": {"prompt_tokens": 10, "completion_tokens": 5}}),
            "cuota": (429, {"error": {"message": "Rate limit reached"}}),
            "clave": (401, {"error": {"message": "Invalid API Key"}}),
            "caido": (500, {"error": {"message": "boom"}}),
            "basura": (200, None),
            "lento": (200, {}),
        }[modo]
        datos = b"<html>no es json" if cuerpo is None else json.dumps(cuerpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        try:
            self.wfile.write(datos)
        except OSError:
            pass  # el cliente ya se rindió (timeout)

    def log_message(self, *args):
        pass


@pytest.fixture
def groq(app, bd):
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Groq)
    servidor.modo, servidor.contenido, servidor.ultima = "ok", "Idea 1: usar un caso real.", None
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    app.config.update(OPENAI_COMPAT_BASE_URL=f"http://127.0.0.1:{servidor.server_port}/openai/v1",
                      OPENAI_COMPAT_API_KEY=CLAVE_FALSA, IA_TIMEOUT=1)
    yield servidor
    servidor.shutdown()
    servidor.server_close()


def _config(app, clave, valor):
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES (%s, %s) "
                 "ON DUPLICATE KEY UPDATE valor = VALUES(valor)", (clave, valor))


ESQUEMA = {
    "type": "object",
    "required": ["objetivos"],
    "properties": {
        "objetivos": {
            "type": "array", "minItems": 1,
            "items": {
                "type": "object", "required": ["codigo", "tipo", "texto"],
                "properties": {
                    "codigo": {"type": "string", "minLength": 1},
                    "tipo": {"enum": ["OA", "OA_habilidad", "OA_actitud", "OA_generico"]},
                    "texto": {"type": "string", "minLength": 1},
                    "horas": {"type": ["integer", "null"]},
                },
            },
        },
    },
}
VALIDO = {"objetivos": [{"codigo": "OA 1", "tipo": "OA", "texto": "Construir algoritmos."}]}


# --- Proveedor por acción -----------------------------------------------------------

def test_proveedores_por_defecto(app, bd):
    with app.app_context():
        assert ia.proveedor_de("ideas") == "groq"
        assert ia.proveedor_de("revisar") == "groq"
        assert ia.proveedor_de("extraccion") == "manual"
        assert ia.proveedor_de("alineacion") == "manual"


def test_proveedor_se_cambia_en_config(app, bd):
    _config(app, "ia_proveedor_ayuda", "manual")
    _config(app, "ia_proveedor_extraccion", "groq")
    with app.app_context():
        assert ia.proveedor_de("ideas") == "manual"
        assert ia.proveedor_de("extraccion") == "groq"


def test_proveedor_desconocido_en_config_cae_a_manual(app, bd):
    _config(app, "ia_proveedor_ayuda", "inventado")
    with app.app_context():
        assert ia.proveedor_de("ideas") == "manual"


def test_accion_desconocida(app, bd):
    with app.app_context(), pytest.raises(ValueError):
        ia.armar_pedido("inventada", "hola")


# --- pedir(): Groq ------------------------------------------------------------------

def test_groq_responde(app, groq):
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "Dame ideas para la sección H",
                                     versiones={"sistema_base": 1}))
    assert r.ok and not r.manual
    assert r.texto == "Idea 1: usar un caso real."
    assert (r.proveedor, r.modelo) == ("groq", "openai/gpt-oss-120b")
    assert (r.tokens_entrada, r.tokens_salida) == (120, 45)
    assert r.estado == "ok"

    pedido = groq.ultima
    assert pedido["ruta"] == "/openai/v1/chat/completions"
    assert pedido["auth"] == f"Bearer {CLAVE_FALSA}"
    assert pedido["cuerpo"]["model"] == "openai/gpt-oss-120b"
    assert pedido["cuerpo"]["messages"] == [{"role": "user",
                                             "content": "Dame ideas para la sección H"}]
    assert pedido["cuerpo"].get("stream") in (None, False)


def test_modelo_se_cambia_en_config(app, groq):
    _config(app, "ia_modelo", "llama-3.3-70b-versatile")
    with app.app_context():
        ia.pedir(ia.armar_pedido("ideas", "x"))
    assert groq.ultima["cuerpo"]["model"] == "llama-3.3-70b-versatile"


def test_respuesta_cortada(app, groq):
    groq.modo = "cortada"
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("revisar", "x"))
    assert r.ok and r.estado == "cortada"


def test_groq_con_esquema_valida_el_json(app, groq):
    groq.contenido = "Aquí va:\n```json\n" + json.dumps(VALIDO) + "\n```"
    _config(app, "ia_proveedor_extraccion", "groq")
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("extraccion", "x", esquema=ESQUEMA))
    assert r.ok and r.datos == VALIDO and r.errores == []


@pytest.mark.parametrize("modo,mensaje", [
    ("cuota", "cuota"),
    ("clave", "clave"),
    ("caido", "500"),
    ("basura", "respuesta que no se entiende"),
    ("lento", "tardó demasiado"),
])
def test_si_groq_falla_ofrece_copiar_prompt(app, groq, modo, mensaje):
    groq.modo = modo
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "Mi prompt"))
    assert not r.ok and r.manual
    assert mensaje in r.aviso
    assert r.prompt == "Mi prompt"     # el panel lo muestra para copiar
    assert r.estado == "error"
    assert CLAVE_FALSA not in r.aviso


def test_sin_clave_no_llama_y_ofrece_copiar(app, groq):
    app.config["OPENAI_COMPAT_API_KEY"] = ""
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "x"))
    assert r.manual and "no está configurada" in r.aviso
    assert groq.ultima is None


# --- pedir(): manual y falso ---------------------------------------------------------

def test_accion_manual_no_llama_a_groq(app, groq):
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("extraccion", "Prompt de extracción", esquema=ESQUEMA))
    assert r.manual and r.aviso == ""   # es lo esperado, no un error
    assert r.prompt == "Prompt de extracción"
    assert groq.ultima is None


def test_adaptador_falso(app, bd):
    _config(app, "ia_proveedor_ayuda", "falso")
    with app.app_context():
        r = ia.pedir(ia.armar_pedido("ideas", "hola"))
    assert r.ok and r.proveedor == "falso" and "hola" in r.texto


# --- recibir_respuesta(): lo que se pega desde Claude ----------------------------------

@pytest.mark.parametrize("texto", [
    json.dumps(VALIDO),
    "```json\n" + json.dumps(VALIDO, indent=2) + "\n```",
    "Claro, aquí tienes el JSON:\n```\n" + json.dumps(VALIDO) + "\n```\nEspero que sirva.",
    "Resultado: " + json.dumps(VALIDO) + " — fin.",
])
def test_extrae_json_aunque_venga_con_texto(app, bd, texto):
    with app.app_context():
        r = ia.recibir_respuesta(ia.armar_pedido("extraccion", "p", esquema=ESQUEMA), texto)
    assert r.ok and r.datos == VALIDO and r.proveedor == "manual"


def test_sin_json(app, bd):
    with app.app_context():
        r = ia.recibir_respuesta(ia.armar_pedido("extraccion", "p", esquema=ESQUEMA),
                                 "No pude leer el PDF, lo siento.")
    assert not r.ok and r.errores == ["No encontré un JSON en la respuesta pegada."]


def test_json_mal_formado(app, bd):
    with app.app_context():
        r = ia.recibir_respuesta(ia.armar_pedido("extraccion", "p", esquema=ESQUEMA),
                                 '```json\n{"objetivos": [ {"codigo": "OA 1",, } ]}\n```')
    assert not r.ok and "no es válido" in r.errores[0]


def test_respuesta_vacia(app, bd):
    with app.app_context():
        r = ia.recibir_respuesta(ia.armar_pedido("ideas", "p"), "   ")
    assert not r.ok and r.errores == ["Pega la respuesta antes de guardar."]


def test_sin_esquema_guarda_el_texto_tal_cual(app, bd):
    with app.app_context():
        r = ia.recibir_respuesta(ia.armar_pedido("ideas", "p"), "  Idea A\nIdea B  ")
    assert r.ok and r.texto == "Idea A\nIdea B" and r.datos is None


# --- Validación contra el esquema (errores legibles) ----------------------------------

@pytest.mark.parametrize("datos,error", [
    ({}, "objetivos: falta este campo"),
    ({"objetivos": "OA 1"}, "objetivos: debe ser una lista"),
    ({"objetivos": []}, "objetivos: debe tener al menos 1 elemento"),
    ({"objetivos": [{"tipo": "OA", "texto": "t"}]}, "objetivos[0].codigo: falta este campo"),
    ({"objetivos": [{"codigo": "", "tipo": "OA", "texto": "t"}]},
     "objetivos[0].codigo: no puede estar vacío"),
    ({"objetivos": [{"codigo": 1, "tipo": "OA", "texto": "t"}]},
     "objetivos[0].codigo: debe ser texto"),
    ({"objetivos": [{"codigo": "OA 1", "tipo": "Otro", "texto": "t"}]},
     "objetivos[0].tipo: debe ser uno de OA, OA_habilidad, OA_actitud, OA_generico"),
    ({"objetivos": [{"codigo": "OA 1", "tipo": "OA", "texto": "t", "horas": "10"}]},
     "objetivos[0].horas: debe ser número entero o null"),
])
def test_errores_de_esquema_legibles(datos, error):
    assert error in ia.validar_esquema(datos, ESQUEMA)


def test_esquema_acepta_datos_validos_y_null():
    datos = {"objetivos": [{"codigo": "OA 1", "tipo": "OA", "texto": "t", "horas": None}]}
    assert ia.validar_esquema(datos, ESQUEMA) == []


def test_booleano_no_cuenta_como_entero():
    assert ia.validar_esquema(True, {"type": "integer"}) == ["(raíz): debe ser número entero"]


def test_errores_se_juntan_todos():
    datos = {"objetivos": [{"tipo": "X"}, {"codigo": "OA 2", "tipo": "OA"}]}
    errores = ia.validar_esquema(datos, ESQUEMA)
    assert len(errores) == 4  # codigo, tipo y texto del 0, y texto del 1
    assert "objetivos[1].texto: falta este campo" in errores


# --- Aislamiento: el resto de la app no conoce a los adaptadores ----------------------

def test_adaptadores_solo_dentro_de_services():
    """Cambiar de proveedor (o agregar uno de pago) no toca código fuera de app/services."""
    raiz = pathlib.Path(__file__).resolve().parent.parent / "app"
    adaptadores = re.compile(r"Adapter\b|api\.groq\.com|urllib\.request|chat/completions")
    variables = re.compile(r"OPENAI_COMPAT")  # solo app/__init__.py las lee del entorno
    culpables = []
    for p in raiz.rglob("*.py"):
        rel = p.relative_to(raiz)
        if rel.parts[0] == "services":
            continue
        texto = p.read_text(encoding="utf-8")
        if adaptadores.search(texto) or (str(rel) != "__init__.py" and variables.search(texto)):
            culpables.append(str(rel))
    assert culpables == []
