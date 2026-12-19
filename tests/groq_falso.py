"""Groq falso con guion (correcciones IA): responde en orden los textos de `servidor.respuestas`
(el último se repite) y guarda cada petición en `servidor.peticiones`, para contar reintentos.

    def test_x(groq_guion):
        groq_guion.respuestas = ["primera respuesta", "segunda respuesta"]
        ...
        assert len(groq_guion.peticiones) == 2

`groq_guion.codigo = 429` hace que responda con ese error HTTP, con el cuerpo `groq_guion.error`
y las cabeceras `groq_guion.cabeceras` (para simular los mensajes de límite de Groq).
`groq_guion.demora = 3` espera esos segundos antes de responder (más que IA_TIMEOUT = 2: simula una demora).
`groq_guion.cortada = True` responde con finish_reason «length».
"""
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.db import ejecutar


class _Guion(BaseHTTPRequestHandler):
    def do_POST(self):
        largo = int(self.headers.get("Content-Length", 0))
        servidor = self.server
        servidor.peticiones.append(json.loads(self.rfile.read(largo)))
        if servidor.demora:
            time.sleep(servidor.demora)
        if servidor.codigo != 200:
            codigo, cuerpo = servidor.codigo, servidor.error
        else:
            texto = servidor.respuestas.pop(0) if len(servidor.respuestas) > 1 else servidor.respuestas[0]
            codigo, cuerpo = 200, {"model": "openai/gpt-oss-120b",
                                   "choices": [{"message": {"content": texto},
                                               "finish_reason": "length" if servidor.cortada else "stop"}],
                                   "usage": {"prompt_tokens": 100, "completion_tokens": 20}}
        datos = json.dumps(cuerpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        for nombre, valor in (servidor.cabeceras if codigo != 200 else {}).items():
            self.send_header(nombre, valor)
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *args):
        pass


@pytest.fixture
def groq_guion(app, bd):
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Guion)
    servidor.respuestas, servidor.peticiones, servidor.codigo = ["Idea 1: un caso real."], [], 200
    servidor.error, servidor.cabeceras = {"error": {"message": "error simulado"}}, {}
    servidor.demora, servidor.cortada = 0, False
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    app.config.update(OPENAI_COMPAT_BASE_URL=f"http://127.0.0.1:{servidor.server_port}/openai/v1",
                      OPENAI_COMPAT_API_KEY=secrets.token_urlsafe(24), IA_TIMEOUT=2)
    yield servidor
    servidor.shutdown()
    servidor.server_close()


def usar_groq(app, *acciones):
    """Pone Groq como proveedor de las acciones dadas: 'ayuda' y/o 'revision'."""
    with app.app_context():
        for accion in acciones:
            ejecutar("INSERT INTO config (clave, valor) VALUES (%s, 'groq') "
                     "ON DUPLICATE KEY UPDATE valor = 'groq'", (f"ia_proveedor_{accion}",))
