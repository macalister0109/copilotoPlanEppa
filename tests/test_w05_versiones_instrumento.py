"""W05: versiones del instrumento (una por guardado) y «Pedir una modificación» con los controles de R03."""
import copy
import json
import html as h
import re
from pathlib import Path

import pytest
from conftest import login
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_i03_esquemas_instrumentos import PAUTA, PRUEBA
from test_i04_generar_instrumento import _guardado, _pegar, _url, evaluacion  # noqa: F401
from test_i05_editar_instrumento import formulario
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar

PETICION = "Agrega un indicador sobre el uso de bucles"
PAUTA_MOD = {**copy.deepcopy(PAUTA), "indicadores": [*PAUTA["indicadores"],
                                                     {"indicador": "Usa bucles", "puntos": 1}]}


def _versiones(app, evaluacion):  # noqa: F811
    with app.app_context():
        return consultar("SELECT v.numero, v.origen, v.sugerencia_id, v.exigencia, v.contenido "
                         "FROM eppa_instrumento_version v JOIN eppa_instrumento i ON i.id = v.instrumento_id "
                         "WHERE i.evaluacion_id = %s ORDER BY v.numero", (evaluacion,))


def _indicadores(fila):
    contenido = json.loads(fila["contenido"]) if isinstance(fila["contenido"], str) else fila["contenido"]
    return [i["indicador"] for i in contenido["indicadores"]]


def _modificar(cliente, eppa, evaluacion, peticion=PETICION, **extra):  # noqa: F811
    return cliente.post(_url(eppa, evaluacion, "/modificar"), data={"peticion": peticion, **extra})


# --- Migración -----------------------------------------------------------------------------------

def test_migracion_deja_v1_de_los_existentes(app, eppa, evaluacion):  # noqa: F811
    sql = Path("migrations/029_instrumento_versiones.sql").read_text(encoding="utf-8")
    copia = sql[sql.index("INSERT INTO eppa_instrumento_version"):].strip().rstrip(";")
    with app.app_context():
        iid = ejecutar("INSERT INTO eppa_instrumento (eppa_id, evaluacion_id, tipo, titulo, contenido, exigencia) "
                       "VALUES (%s, %s, 'pauta_cotejo', 'Pauta', %s, 55)", (eppa, evaluacion, json.dumps(PAUTA)))
        ejecutar(copia)
        v = consultar_uno("SELECT * FROM eppa_instrumento_version WHERE instrumento_id = %s", (iid,))
        assert v["numero"] == 1 and v["origen"] == "manual" and v["exigencia"] == 55
        assert consultar_uno("SELECT version_actual FROM eppa_instrumento WHERE id = %s", (iid,))["version_actual"] == 1


# --- Una versión por guardado ------------------------------------------------------------------------

def test_pegar_editar_y_volver_a_crear_suman_versiones(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    v = _versiones(app, evaluacion)
    assert [(x["numero"], x["origen"]) for x in v] == [(1, "pegada")] and v[0]["sugerencia_id"]

    datos = formulario("pauta_cotejo", PAUTA)
    assert profe.post(_url(eppa, evaluacion), data=datos).status_code == 302  # sin cambios: no hay versión
    assert len(_versiones(app, evaluacion)) == 1
    datos["indicador-0"] = "Tiene un único inicio claro"
    assert profe.post(_url(eppa, evaluacion), data=datos).status_code == 302
    datos["exigencia"] = "50"
    assert profe.post(_url(eppa, evaluacion), data=datos).status_code == 302  # la exigencia también cuenta
    _pegar(profe, eppa, evaluacion, "prueba", PRUEBA)

    v = _versiones(app, evaluacion)
    assert [(x["numero"], x["origen"]) for x in v] == [(1, "pegada"), (2, "manual"), (3, "manual"), (4, "pegada")]
    assert v[2]["exigencia"] == 50 and v[3]["exigencia"] == 50  # volver a crear conserva la exigencia
    assert _guardado(app, evaluacion)["version_actual"] == 4


def test_con_groq_la_version_es_de_la_ia(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    groq_guion.respuestas = [json.dumps(PAUTA)]
    profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "pauta_cotejo"})
    v = _versiones(app, evaluacion)
    assert [(x["numero"], x["origen"]) for x in v] == [(1, "ia")] and v[0]["sugerencia_id"]


# --- Ver y restaurar ------------------------------------------------------------------------------

def test_ver_y_restaurar_una_version(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA_MOD)
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Versiones" in html and _url(eppa, evaluacion, "/version/1") in html and "v2 (vigente)" in html

    vista = profe.get(_url(eppa, evaluacion, "/version/1")).get_data(as_text=True)
    assert "Versión 1" in vista and "Tiene un único inicio" in vista and "Usa bucles" not in vista
    assert "Volver a esta versión" in vista
    assert problemas(vista) == []
    assert "Volver a esta versión" not in profe.get(_url(eppa, evaluacion, "/version/2")).get_data(as_text=True)
    assert profe.get(_url(eppa, evaluacion, "/version/9")).status_code == 404

    r = profe.post(_url(eppa, evaluacion, "/version/1/restaurar"))
    assert r.status_code == 302
    v = _versiones(app, evaluacion)
    assert [(x["numero"], x["origen"]) for x in v] == [(1, "pegada"), (2, "pegada"), (3, "restaurada")]
    assert _indicadores(v[2]) == _indicadores(v[0])
    guardado = _guardado(app, evaluacion)
    assert guardado["version_actual"] == 3 and "Usa bucles" not in guardado["contenido"]


def test_codocente_ve_versiones_pero_no_restaura_ni_modifica(app, client, profe, eppa, evaluacion,  # noqa: F811
                                                            crear_usuario):
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA_MOD)
    client.post("/auth/logout")
    co = crear_usuario(email="co@colegio.cl", nombre="Co", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')", (eppa, co))
    login(client, email="co@colegio.cl")
    html = client.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Versiones" in html and "Pedir una modificación" not in html
    vista = client.get(_url(eppa, evaluacion, "/version/1")).get_data(as_text=True)
    assert "Tiene un único inicio" in vista and "Volver a esta versión" not in vista
    assert client.post(_url(eppa, evaluacion, "/version/1/restaurar")).status_code == 403
    assert _modificar(client, eppa, evaluacion).status_code == 403


# --- Pedir una modificación ---------------------------------------------------------------------------

def test_modificacion_con_groq(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Pedir una modificación" in html and 'name="peticion"' in html
    groq_guion.respuestas = [json.dumps(PAUTA_MOD)]
    r = _modificar(profe, eppa, evaluacion)
    assert r.status_code == 302 and "sugerencia=" in r.headers["Location"]

    mensajes = groq_guion.peticiones[0]["messages"]
    assert mensajes[-1]["role"] == "user" and PETICION in mensajes[-1]["content"]
    assert mensajes[-2]["role"] == "assistant" and "Tiene un único inicio" in mensajes[-2]["content"]
    assert groq_guion.peticiones[0]["response_format"]["type"] == "json_schema"  # mismo esquema

    v = _versiones(app, evaluacion)
    assert [(x["numero"], x["origen"]) for x in v] == [(1, "pegada"), (2, "modificacion")]
    assert "Usa bucles" in _indicadores(v[1])
    with app.app_context():
        s = consultar_uno("SELECT prompt, prompt_versiones FROM sugerencia_ia WHERE id = %s", (v[1]["sugerencia_id"],))
    assert json.loads(s["prompt_versiones"])["ajuste"] == 1
    assert PETICION in s["prompt"] and "Tiene un único inicio" in s["prompt"]


def test_respuesta_invalida_no_crea_version(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    groq_guion.respuestas = ['{"titulo": "x"}']
    r = _modificar(profe, eppa, evaluacion)
    assert r.status_code == 200 and "No se pudo hacer la modificación" in r.get_data(as_text=True)
    assert len(_versiones(app, evaluacion)) == 1


def test_maximo_de_modificaciones_seguidas(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    _config(app, "ia_max_ajustes", "1")
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    groq_guion.respuestas = [json.dumps(PAUTA_MOD)]
    assert _modificar(profe, eppa, evaluacion).status_code == 302
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Llegaste al máximo de 1 modificación seguida" in html and 'name="peticion"' not in html
    r = _modificar(profe, eppa, evaluacion)  # el servidor lo revisa igual
    assert r.status_code == 200 and len(groq_guion.peticiones) == 1 and len(_versiones(app, evaluacion)) == 2
    # Una edición a mano no reinicia la cuenta; volver a crear el instrumento sí.
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    assert _modificar(profe, eppa, evaluacion).status_code == 302


def test_peticion_vacia_o_larga(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    for peticion in ("  ", "x" * 501):
        r = _modificar(profe, eppa, evaluacion, peticion)
        assert r.status_code == 200 and "Escribe qué quieres cambiar" in r.get_data(as_text=True)
    assert len(_versiones(app, evaluacion)) == 1


def test_privacidad_en_la_peticion(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    usar_groq(app, "instrumento")
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    groq_guion.respuestas = [json.dumps(PAUTA_MOD)]
    peticion = "Adapta el instrumento para el estudiante con RUT 12.345.678-5"
    html = _modificar(profe, eppa, evaluacion, peticion).get_data(as_text=True)
    assert "Enviar igual" in html and "12.345.678-5" in html and not groq_guion.peticiones
    assert peticion in html  # la petición se conserva para enviarla igual
    r = _modificar(profe, eppa, evaluacion, peticion, confirmado_pii="1")
    assert r.status_code == 302 and len(groq_guion.peticiones) == 1


def test_modificacion_en_copiar_y_pegar(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    r = _modificar(profe, eppa, evaluacion)
    html = r.get_data(as_text=True)

    prompt = h.unescape(re.search(r'id="panel-ia-prompt"[^>]*>(.*?)</textarea>', html, re.S).group(1))
    assert r.status_code == 200 and "INSTRUMENTO ACTUAL" in prompt and "Tiene un único inicio" in prompt
    assert PETICION in prompt and "MODIFICACIÓN PEDIDA" in prompt
    assert re.search(r'type="hidden" name="peticion" value="Agrega un indicador', html)  # viaja con lo pegado
    texto = "```json\n" + json.dumps(PAUTA_MOD, ensure_ascii=False) + "\n```"
    r = profe.post(_url(eppa, evaluacion, "/respuesta?tipo=pauta_cotejo"),
                   data={"respuesta": texto, "peticion": PETICION}, headers={"Accept": "application/json"})
    assert r.get_json()["ok"]
    v = _versiones(app, evaluacion)
    assert [(x["numero"], x["origen"]) for x in v] == [(1, "pegada"), (2, "modificacion")]
    with app.app_context():
        s = consultar_uno("SELECT prompt, prompt_versiones FROM sugerencia_ia WHERE id = %s", (v[1]["sugerencia_id"],))
    assert PETICION in s["prompt"] and json.loads(s["prompt_versiones"])["ajuste"] == 1


@pytest.mark.parametrize("ruta", ["/version/1", "/modificar"])
def test_sin_instrumento_es_404(profe, eppa, evaluacion, ruta):  # noqa: F811
    r = profe.get(_url(eppa, evaluacion, ruta)) if ruta.startswith("/version") else _modificar(profe, eppa, evaluacion)
    assert r.status_code == 404
