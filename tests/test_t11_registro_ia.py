"""T11 – Registro de respuestas de la IA y contador diario (C15b, C16)."""
import json

import pytest
from test_t16_extraccion import admin, plantillas, tramo  # noqa: F401  (fixtures compartidas)

from app.db import consultar, consultar_uno, ejecutar
from app.services import ia, prompts, uso_ia


@pytest.fixture
def profe(app, bd, crear_usuario):
    return crear_usuario(email="profe@colegio.cl", nombre="Profe", roles=["profesor"])


def _config(app, clave, valor):
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES (%s, %s) ON DUPLICATE KEY UPDATE valor = %s",
                 (clave, valor, valor))


def _uso(app, usuario):
    with app.app_context():
        return consultar_uno("SELECT llamadas, tokens_entrada, tokens_salida FROM uso_ia "
                             "WHERE usuario_id = %s", (usuario,))


def _registros(app):
    with app.app_context():
        return consultar("SELECT * FROM sugerencia_ia ORDER BY id")


def _pedido(usuario, **contexto):
    pedido = ia.armar_pedido("ideas", "Dame ideas para la meta", versiones={"sistema_base": 1, "seccion_H": 2})
    pedido.contexto = {"usuario_id": usuario, **contexto}
    return pedido


# --- Contador ---------------------------------------------------------------------------

def test_limite_global(app, profe):
    _config(app, "ia_limite_diario_default", "3")
    with app.app_context():
        assert [uso_ia.reservar(profe) for _ in range(4)] == [True, True, True, False]
    assert _uso(app, profe)["llamadas"] == 3


def test_limite_por_defecto_es_40(app, profe):
    with app.app_context():
        assert uso_ia.limite_diario(profe) == 40


def test_limite_del_usuario_manda(app, profe):
    _config(app, "ia_limite_diario_default", "10")
    with app.app_context():
        ejecutar("UPDATE usuario SET limite_ia_diario = 1 WHERE id = %s", (profe,))
        assert [uso_ia.reservar(profe) for _ in range(2)] == [True, False]


def test_limite_cero_no_permite(app, profe):
    _config(app, "ia_limite_diario_default", "0")
    with app.app_context():
        assert uso_ia.reservar(profe) is False
        assert uso_ia.usadas_hoy(profe) == 0


def test_config_invalida_usa_40(app, profe):
    _config(app, "ia_limite_diario_default", "muchas")
    with app.app_context():
        assert uso_ia.limite_diario(profe) == 40


# --- Registro al pedir ------------------------------------------------------------------

def test_pedir_registra_y_cuenta(app, profe):
    _config(app, "ia_proveedor_ayuda", "falso")
    with app.app_context():
        r = ia.pedir(_pedido(profe, seccion="bc"))
    assert r.ok and not r.manual
    (fila,) = _registros(app)
    assert (fila["usuario_id"], fila["accion"], fila["seccion"], fila["proveedor"], fila["modelo"],
            fila["estado"]) == (profe, "ideas", "bc", "falso", "falso", "ok")
    assert json.loads(fila["prompt_versiones"]) == {"sistema_base": 1, "seccion_H": 2, "armado": prompts.VERSION_ARMADO}
    assert fila["respuesta"].startswith("[respuesta falsa]")
    assert _uso(app, profe)["llamadas"] == 1


def test_tokens_se_suman(app, profe, monkeypatch):
    _config(app, "ia_proveedor_ayuda", "falso")
    monkeypatch.setattr(ia.FalsoAdapter, "pedir", lambda self, p: {
        "texto": "ok", "modelo": "m", "tokens_entrada": 100, "tokens_salida": 20, "cortada": False})
    with app.app_context():
        ia.pedir(_pedido(profe))
        ia.pedir(_pedido(profe))
    assert _uso(app, profe) == {"llamadas": 2, "tokens_entrada": 200, "tokens_salida": 40}
    assert _registros(app)[0]["tokens_entrada"] == 100


def test_al_llegar_al_limite_no_llama_y_ofrece_copiar(app, profe, monkeypatch):
    _config(app, "ia_proveedor_ayuda", "falso")
    _config(app, "ia_limite_diario_default", "1")

    with app.app_context():
        ia.pedir(_pedido(profe))

        def no_llamar(self, pedido):
            raise AssertionError("no debía llamar a la IA")
        monkeypatch.setattr(ia.FalsoAdapter, "pedir", no_llamar)
        r = ia.pedir(_pedido(profe))
    assert r.manual and not r.ok
    assert "límite de 1 consulta" in r.aviso and "Copia el prompt" in r.aviso
    assert r.prompt == "Dame ideas para la meta"
    assert len(_registros(app)) == 1


def test_falla_del_proveedor_queda_registrada(app, profe, monkeypatch):
    _config(app, "ia_proveedor_ayuda", "falso")

    def falla(self, pedido):
        raise ia.ErrorIA("Groq tardó demasiado en responder.", motivo="demora")
    monkeypatch.setattr(ia.FalsoAdapter, "pedir", falla)
    with app.app_context():
        r = ia.pedir(_pedido(profe))
    assert r.manual
    (fila,) = _registros(app)
    assert (fila["estado"], fila["respuesta"], fila["proveedor"], fila["motivo"]) == ("error", None, "falso", "demora")
    assert _uso(app, profe)["llamadas"] == 0  # IA01: la falla fue de Groq, la consulta vuelve al cupo


def test_sin_contexto_no_registra(app, profe):
    _config(app, "ia_proveedor_ayuda", "falso")
    with app.app_context():
        assert ia.pedir(ia.armar_pedido("ideas", "x")).ok
    assert _registros(app) == []


def test_manual_no_registra_hasta_que_pegan(app, profe):
    _config(app, "ia_proveedor_ayuda", "manual")
    with app.app_context():
        assert ia.pedir(_pedido(profe)).manual
    assert _registros(app) == [] and _uso(app, profe) is None


def test_respuesta_pegada_se_registra_sin_contar(app, profe):
    with app.app_context():
        r = ia.recibir_respuesta(_pedido(profe, seccion="h"), "Tres ideas: ...")
        ia.recibir_respuesta(_pedido(profe), "   ")
    assert r.ok
    (fila,) = _registros(app)
    assert (fila["proveedor"], fila["modelo"], fila["estado"], fila["respuesta"], fila["seccion"]) == (
        "claude", "claude", "ok", "Tres ideas: ...", "h")
    assert _uso(app, profe) is None


# --- Extracción de programas (T16) -----------------------------------------------------------

def test_extraccion_pegada_queda_con_tramo_y_admin(app, admin, tramo):  # noqa: F811
    t = tramo()
    admin.post(f"/programas/tramos/{t}/extraer", data={"respuesta": "no es json"})
    (fila,) = _registros(app)
    with app.app_context():
        admin_id = consultar_uno("SELECT id FROM usuario WHERE email = 'admin@colegio.cl'")["id"]
    assert (fila["usuario_id"], fila["tramo_id"], fila["accion"], fila["estado"]) == (admin_id, t, "extraccion", "error")


def test_extraccion_automatica_cuenta(app, admin, tramo):  # noqa: F811
    t = tramo()
    _config(app, "ia_proveedor_extraccion", "falso")
    admin.get(f"/programas/tramos/{t}/extraer")
    (fila,) = _registros(app)
    assert (fila["tramo_id"], fila["proveedor"]) == (t, "falso")
    assert _uso(app, fila["usuario_id"])["llamadas"] == 1
