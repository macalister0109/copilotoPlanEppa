"""IA01 – Por qué falló cada consulta a la IA: `sugerencia_ia.motivo`, log de demoras y conexión, desglose en
Uso de la IA, cupo devuelto en los errores de Groq y razonamiento y timeout propios de la alineación."""
import json
import logging
from pathlib import Path

import pytest
from conftest import login
from groq_falso import groq_guion  # noqa: F401

from app import create_app
from app.db import consultar_uno, ejecutar
from app.services import ia

RAIZ = Path(__file__).resolve().parents[1]
ESQUEMA = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"],
           "additionalProperties": False}


@pytest.fixture
def profe(app, bd, crear_usuario):
    return crear_usuario(email="profe@colegio.cl", nombre="Profe", roles=["profesor"])


def _pedido(usuario, accion="ideas", esquema=None):
    pedido = ia.armar_pedido(accion, "Dame ideas", esquema=esquema)
    pedido.contexto = {"usuario_id": usuario}
    return pedido


def _pedir(app, usuario, accion="ideas", esquema=None):
    with app.app_context():
        return ia.pedir(_pedido(usuario, accion, esquema), proveedor="groq")


def _ultima(app):
    with app.app_context():
        return consultar_uno("SELECT estado, motivo FROM sugerencia_ia ORDER BY id DESC LIMIT 1")


def _llamadas(app, usuario):
    with app.app_context():
        fila = consultar_uno("SELECT llamadas FROM uso_ia WHERE usuario_id = %s AND fecha = CURDATE()", (usuario,))
    return fila["llamadas"] if fila else 0


# --- Cada motivo queda guardado; el cupo vuelve solo si falló Groq ----------------------------------

@pytest.mark.parametrize("codigo,motivo,devuelve", [
    (429, "limite_groq", True),
    (500, "http_500", True),
    (503, "http_503", True),
    (401, "http_401", False),
])
def test_errores_http(app, profe, groq_guion, codigo, motivo, devuelve):  # noqa: F811
    groq_guion.codigo = codigo
    r = _pedir(app, profe)
    assert r.manual and _ultima(app) == {"estado": "error", "motivo": motivo}
    assert _llamadas(app, profe) == (0 if devuelve else 1)


def test_demora(app, profe, groq_guion, caplog):  # noqa: F811
    groq_guion.demora = 3  # IA_TIMEOUT = 2
    with caplog.at_level(logging.WARNING):
        r = _pedir(app, profe, accion="revisar")
    assert "tardó demasiado" in r.aviso
    assert _ultima(app) == {"estado": "error", "motivo": "demora"}
    assert _llamadas(app, profe) == 0
    assert "demora" in caplog.text and "revisar" in caplog.text and "gpt-oss" in caplog.text


def test_conexion(app, profe, groq_guion, caplog, monkeypatch):  # noqa: F811
    # En Windows, conectar a un puerto cerrado reintenta ~2 s y termina en demora: se simula el rechazo.
    def rechazar(req, timeout=None):
        raise ia.urllib.error.URLError(ConnectionRefusedError("conexión rechazada"))
    monkeypatch.setattr(ia.urllib.request, "urlopen", rechazar)
    with caplog.at_level(logging.WARNING):
        r = _pedir(app, profe)
    assert "No se pudo conectar" in r.aviso
    assert _ultima(app) == {"estado": "error", "motivo": "conexion"}
    assert _llamadas(app, profe) == 0
    assert "conexion" in caplog.text and "ideas" in caplog.text


def test_formato_no_devuelve_el_cupo(app, profe, groq_guion):  # noqa: F811
    groq_guion.respuestas = ["sin json"]
    r = _pedir(app, profe, esquema=ESQUEMA)
    assert not r.ok and len(groq_guion.peticiones) == 2  # se reintentó una vez
    assert _ultima(app) == {"estado": "error", "motivo": "formato"}
    assert _llamadas(app, profe) == 1


def test_cortada_no_devuelve_el_cupo(app, profe, groq_guion):  # noqa: F811
    groq_guion.cortada = True
    _pedir(app, profe)
    assert _ultima(app) == {"estado": "cortada", "motivo": "cortada"}
    assert _llamadas(app, profe) == 1


def test_ok_sin_motivo(app, profe, groq_guion):  # noqa: F811
    _pedir(app, profe)
    assert _ultima(app) == {"estado": "ok", "motivo": None}


def test_pegada_invalida(app, profe):
    with app.app_context():
        ia.recibir_respuesta(_pedido(profe, esquema=ESQUEMA), "no es json", proveedor="claude")
    assert _ultima(app) == {"estado": "error", "motivo": "pegada_invalida"}


# --- Alineación: timeout y razonamiento propios ----------------------------------------------------

class _Capturar:
    """Reemplaza urlopen: guarda el timeout y el cuerpo de cada llamada y responde «ok»."""

    def __init__(self):
        self.llamadas = []

    def __call__(self, req, timeout=None):
        self.llamadas.append({"timeout": timeout, "cuerpo": json.loads(req.data)})
        cuerpo = json.dumps({"model": "openai/gpt-oss-120b", "usage": {},
                             "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}).encode()

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return cuerpo
        return R()


@pytest.fixture
def capturar(app, monkeypatch):
    c = _Capturar()
    monkeypatch.setattr(ia.urllib.request, "urlopen", c)
    app.config.update(OPENAI_COMPAT_API_KEY="clave-de-prueba", IA_TIMEOUT=30, IA_TIMEOUT_ALINEACION=90)
    return c


def test_alineacion_usa_su_propio_timeout(app, profe, capturar):
    _pedir(app, profe, accion="alineacion")
    _pedir(app, profe, accion="ideas")
    assert [x["timeout"] for x in capturar.llamadas] == [90, 30]


def test_timeouts_desde_el_entorno(monkeypatch):
    monkeypatch.setenv("IA_TIMEOUT", "40")
    monkeypatch.delenv("IA_TIMEOUT_ALINEACION", raising=False)
    app = create_app({"TESTING": True})
    assert app.config["IA_TIMEOUT"] == 40 and app.config["IA_TIMEOUT_ALINEACION"] == 90
    monkeypatch.setenv("IA_TIMEOUT_ALINEACION", "500")  # más que nginx y gunicorn (120 s): se acota
    assert create_app({"TESTING": True}).config["IA_TIMEOUT_ALINEACION"] == ia.TIMEOUT_MAXIMO


def test_variables_en_produccion():
    assert "IA_TIMEOUT_ALINEACION" in (RAIZ / "docker-compose.prod.yml").read_text(encoding="utf-8")
    assert "IA_TIMEOUT_ALINEACION=90" in (RAIZ / ".env.example").read_text(encoding="utf-8")


@pytest.mark.parametrize("valor,esperado", [("medium", "medium"), ("low", "low"), ("", None)])
def test_razonamiento_de_la_alineacion(app, profe, capturar, valor, esperado):
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES ('ia_razonamiento_alineacion', %s) "
                 "ON DUPLICATE KEY UPDATE valor = %s", (valor, valor))
    _pedir(app, profe, accion="alineacion")
    assert capturar.llamadas[-1]["cuerpo"].get("reasoning_effort") == esperado


@pytest.mark.parametrize("transcurrido,normal,esperado", [
    (5, 90, 90),     # queda tiempo de sobra: el timeout de siempre
    (60, 90, 50),    # 110 s de presupuesto: el reintento usa lo que queda
    (100, 90, None),  # muy poco: no se reintenta
])
def test_tiempo_del_reintento(transcurrido, normal, esperado):
    assert ia.tiempo_para_reintentar(transcurrido, normal) == esperado


# --- Administración ----------------------------------------------------------------------------------

@pytest.fixture
def admin(client, crear_usuario):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def test_admin_guarda_el_razonamiento(app, admin):
    from app.admin.ia import valores_actuales
    with app.app_context():
        datos = {**valores_actuales(), "ia_razonamiento_alineacion": "high"}
    datos["ia_ofrecidas"] = datos["ia_ofrecidas"]
    assert admin.post("/admin/ia", data=datos).status_code == 302
    with app.app_context():
        assert ia.leer_config("ia_razonamiento_alineacion", None) == "high"
    assert admin.post("/admin/ia", data={**datos, "ia_razonamiento_alineacion": "extremo"}).status_code == 422
    assert 'id="ia_razonamiento_alineacion"' in admin.get("/admin/ia").get_data(as_text=True)


def test_uso_desglosa_los_errores(app, admin, crear_usuario):
    profe_id = crear_usuario(email="otro@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        for accion, motivo in (("alineacion", "demora"), ("alineacion", "demora"), ("ideas", "limite_groq"),
                               ("alineacion", None)):
            ejecutar("INSERT INTO sugerencia_ia (usuario_id, accion, prompt_versiones, proveedor, modelo, estado, "
                     "motivo) VALUES (%s, %s, '{}', 'groq', 'm', 'error', %s)", (profe_id, accion, motivo))
    html = admin.get("/admin/uso").get_data(as_text=True)
    assert "Groq tardó demasiado · revisión de alineación: 2" in html
    assert "Límite de Groq · ideas: 1" in html
    assert "Sin motivo registrado · revisión de alineación: 1" in html
