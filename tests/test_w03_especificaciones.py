"""W03 – Tabla de especificaciones del instrumento: OA por ítem, cálculo exacto y avisos (CA 8, 9)."""
import copy
import json
from fractions import Fraction

import pytest
from conftest import login
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_i03_esquemas_instrumentos import NIVELES, PAUTA, PRUEBA, RUBRICA
from test_i04_generar_instrumento import _guardado, _pegar, _url, evaluacion  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.db import consultar, ejecutar
from app.services import especificaciones as esp
from app.services import instrumentos as ins
from app.services import prompts

OAS = [("OA 1", "Desarrollar programas simples."), ("OA 2", "Construir bases de datos."),
       ("OA 3", "Instalar sistemas operativos.")]


def _con_oa(datos, campo, codigos):
    d = copy.deepcopy(datos)
    for fila, codigo in zip(d[campo], codigos):
        fila["oa"] = codigo
    return d


# --- Cálculo (sin IA) --------------------------------------------------------------------------

def test_rubrica_por_oa():
    rub = copy.deepcopy(RUBRICA)
    rub["criterios"].append({"criterio": "Claridad", "descriptores": ["a", "b", "c", "d"]})
    t = esp.calcular("rubrica", _con_oa(rub, "criterios", ["OA 1", "OA 2", "OA 1"]), OAS[:2])
    assert [(f["codigo"], f["numeros"], f["puntaje"], f["porcentaje"]) for f in t["filas"]] == [
        ("OA 1", [1, 3], Fraction(8), "66,7"), ("OA 2", [2], Fraction(4), "33,3")]
    assert t["total"] == 12 and t["total_porcentaje"] == "100,0"
    assert t["filas"][0]["indicadores"] == ["Funcionalidad", "Claridad"]
    assert t["filas"][0]["texto"] == "Desarrollar programas simples."


def test_porcentajes_suman_exactamente_100():
    pauta = {"titulo": "P", "instrucciones": "", "indicadores": [
        {"indicador": f"I{n}", "puntos": 1, "oa": oa} for n, oa in enumerate(["OA 1", "OA 2", "OA 3"], 1)]}
    t = esp.calcular("pauta_cotejo", pauta, OAS)
    assert [f["porcentaje"] for f in t["filas"]] == ["33,4", "33,3", "33,3"]  # mayor resto: el primero
    assert sum(Fraction(f["porcentaje"].replace(",", ".")) for f in t["filas"]) == 100


def test_prueba_con_medio_punto_y_total_igual_al_puntaje_maximo():
    prueba = _con_oa(PRUEBA, "items", ["OA 1", "OA 1", "OA 2", "OA 2"])
    t = esp.calcular("prueba", prueba, OAS[:2])
    assert t["total"] == ins.puntaje_maximo("prueba", prueba) == 9.5
    assert [(f["puntaje"], f["porcentaje"]) for f in t["filas"]] == [(Fraction(3), "31,6"),
                                                                    (Fraction(13, 2), "68,4")]
    assert t["filas"][0]["indicadores"] == ["Estructuras"]  # sin repetir


def test_sin_oa_asignado_y_oa_que_no_esta_en_f():
    pauta = {"titulo": "P", "instrucciones": "", "indicadores": [
        {"indicador": "A", "puntos": 1, "oa": "OA 1"}, {"indicador": "B", "puntos": 1},
        {"indicador": "C", "puntos": 2, "oa": "OA 9"}]}
    t = esp.calcular("pauta_cotejo", pauta, OAS[:1])
    assert [f["codigo"] for f in t["filas"]] == ["OA 1", "OA 9", None]
    assert t["filas"][2]["nombre"] == "Sin OA asignado"
    assert "1 ítem no indica qué OA evalúa: asígnalo al editar el instrumento." in t["avisos"]
    assert "El OA 9 no está en la sección F de esta EPPA." in t["avisos"]


def test_avisos_de_oa_sin_items_y_concentracion():
    pauta = {"titulo": "P", "instrucciones": "", "indicadores": [
        {"indicador": "A", "puntos": 3, "oa": "OA 1"}, {"indicador": "B", "puntos": 1, "oa": "OA 2"}]}
    t = esp.calcular("pauta_cotejo", pauta, OAS, umbral=50)
    assert t["avisos"] == ["El OA 3 no tiene ningún ítem en este instrumento.",
                           "El OA 1 concentra el 75,0 % del puntaje (más del 50 %)."]
    assert esp.calcular("pauta_cotejo", pauta, OAS, umbral=80)["avisos"] == [
        "El OA 3 no tiene ningún ítem en este instrumento."]


def test_con_un_solo_oa_en_f_no_avisa_concentracion():
    pauta = {"titulo": "P", "instrucciones": "", "indicadores": [{"indicador": "A", "puntos": 3, "oa": "OA 1"}]}
    assert esp.calcular("pauta_cotejo", pauta, OAS[:1])["avisos"] == []


def test_escala_usa_el_nivel_maximo():
    escala = {"titulo": "E", "instrucciones": "", "niveles": [{"nombre": "S", "puntos": 3}, {"nombre": "N", "puntos": 0}],
              "indicadores": [{"indicador": "X", "oa": "OA 2"}, {"indicador": "Y", "oa": "OA 2"}]}
    t = esp.calcular("escala_apreciacion", escala, OAS[:2])
    assert [(f["codigo"], f["puntaje"]) for f in t["filas"]] == [("OA 2", Fraction(6))]


# --- Esquema y validación con OA (CA 8) -------------------------------------------------------------

def test_esquema_para_la_ia_exige_oa_del_enum():
    e = ins.esquema("prueba", ["OA 1", "OA 2"])
    item = e["properties"]["items"]["items"]
    assert "oa" in item["required"] and item["properties"]["oa"]["enum"] == ["OA 1", "OA 2"]
    for tipo, ruta in (("rubrica", "criterios"), ("pauta_cotejo", "indicadores"), ("escala_apreciacion", "indicadores")):
        fila = ins.esquema(tipo, ["OA 1"])["properties"][ruta]["items"]
        assert fila["properties"]["oa"]["enum"] == ["OA 1"], tipo
    # Sin OA en F no hay enum vacío (esquema inválido): el OA queda como texto.
    assert "enum" not in ins.esquema("prueba", [])["properties"]["items"]["items"]["properties"]["oa"]


def test_instrumentos_antiguos_sin_oa_siguen_validos():
    for tipo, datos in (("rubrica", RUBRICA), ("prueba", PRUEBA), ("pauta_cotejo", PAUTA)):
        assert ins.validar(tipo, datos) == []


def test_validar_con_codigos():
    rub = _con_oa(RUBRICA, "criterios", ["OA 1", "OA 7"])
    assert ins.validar("rubrica", rub, codigos=["OA 1"]) == [
        "Criterio 2: el OA «OA 7» no está en la sección F de esta EPPA"]
    sin = _con_oa(RUBRICA, "criterios", ["OA 1", ""])  # en la edición, «Sin OA» vale
    assert ins.validar("rubrica", sin, codigos=["OA 1"]) == []
    assert ins.validar("rubrica", sin, codigos=["OA 1"], exigir_oa=True) == [
        "Criterio 2: indica qué OA evalúa"]


def test_ejemplo_del_prompt_trae_oa():
    assert '"oa": "OA 1"' in ins.formato_para_prompt("prueba")


def test_version_del_armado():
    assert prompts.VERSION_ARMADO >= 6


# --- En la app ----------------------------------------------------------------------------------

def _oa_en_f(app, eppa):  # noqa: F811
    """Marca en F los OA de la asignatura de la EPPA; devuelve sus códigos."""
    with app.app_context():
        oas = consultar("SELECT o.id, o.codigo FROM objetivo o JOIN plan_anual p ON p.asignatura_modulo_id = "
                        "o.asignatura_modulo_id JOIN eppa e ON e.plan_anual_id = p.id WHERE e.id = %s "
                        "ORDER BY o.orden", (eppa,))
        for o in oas:
            ejecutar("INSERT IGNORE INTO eppa_oa (eppa_id, objetivo_id) VALUES (%s, %s)", (eppa, o["id"]))
    return [o["codigo"] for o in oas]


def test_groq_recibe_el_enum_de_f(app, profe, eppa, evaluacion, groq_guion):  # noqa: F811
    codigos = _oa_en_f(app, eppa)
    assert codigos
    usar_groq(app, "instrumento")
    _config(app, "ia_proveedor_instrumento", "groq")
    groq_guion.respuestas = [json.dumps(_con_oa(RUBRICA, "criterios", [codigos[0]] * 2))]
    profe.post(_url(eppa, evaluacion, "/generar"), data={"tipo": "rubrica"})
    esquema = groq_guion.peticiones[0]["response_format"]["json_schema"]["schema"]
    assert esquema["properties"]["criterios"]["items"]["properties"]["oa"]["enum"] == codigos
    assert json.loads(_guardado(app, evaluacion)["contenido"])["criterios"][0]["oa"] == codigos[0]


def test_pegado_con_oa_inventado_no_se_guarda(app, profe, eppa, evaluacion):  # noqa: F811
    codigos = _oa_en_f(app, eppa)
    r = _pegar(profe, eppa, evaluacion, "rubrica", _con_oa(RUBRICA, "criterios", [codigos[0], "OA 99"]))
    assert r.get_json()["ok"] is False
    assert _guardado(app, evaluacion) is None


def test_vista_impresion_y_avisos(app, profe, eppa, evaluacion):  # noqa: F811
    codigos = _oa_en_f(app, eppa)
    _pegar(profe, eppa, evaluacion, "rubrica", _con_oa(RUBRICA, "criterios", [codigos[0]] * 2))
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Tabla de especificaciones" in html and "100,0 %" in html
    if len(codigos) > 1:
        assert f"El {codigos[1]} no tiene ningún ítem en este instrumento." in html
    assert problemas(html) == []
    impresion = profe.get(_url(eppa, evaluacion, "/imprimir")).get_data(as_text=True)
    assert "Tabla de especificaciones" in impresion.split("Para el docente")[1]  # no en la hoja del estudiante


def test_edicion_con_select_de_oa(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)  # antiguo: guardado antes de W03, sin OA
    codigos = _oa_en_f(app, eppa)
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert 'name="indicador-0-oa"' in html and "Sin OA asignado" in html
    r = profe.post(_url(eppa, evaluacion), data={
        "titulo": "Pauta", "instrucciones": "", "exigencia": "60", "accion": "guardar",
        "indicador-0": "Tiene un único inicio", "puntos-0": "1", "indicador-0-oa": codigos[0],
        "indicador-1": "Usa condicionales", "puntos-1": "2", "indicador-1-oa": "OA 99"})
    assert r.status_code == 422 and "no está en la sección F" in r.get_data(as_text=True)
    r = profe.post(_url(eppa, evaluacion), data={
        "titulo": "Pauta", "instrucciones": "", "exigencia": "60", "accion": "guardar",
        "indicador-0": "Tiene un único inicio", "puntos-0": "1", "indicador-0-oa": codigos[0],
        "indicador-1": "Usa condicionales", "puntos-1": "2", "indicador-1-oa": ""})
    assert r.status_code == 302
    indicadores = json.loads(_guardado(app, evaluacion)["contenido"])["indicadores"]
    assert [i.get("oa") for i in indicadores] == [codigos[0], None]  # sin OA: no se guarda la clave


# --- Umbral en el admin ---------------------------------------------------------------------------

def test_umbral_por_defecto_y_en_el_admin(app, client, crear_usuario):
    with app.app_context():
        assert esp.umbral() == 50
    crear_usuario("admin@x.cl", roles=("admin",))
    login(client, "admin@x.cl")
    html = client.get("/admin/ia").get_data(as_text=True)
    assert 'name="instrumento_umbral_oa"' in html and 'value="50"' in html
    datos = {"ia_ofrecidas": ["groq", "claude"], "ia_proveedor_ayuda": "groq", "ia_proveedor_extraccion": "claude",
             "ia_proveedor_revision": "claude", "ia_proveedor_instrumento": "claude",
             "ia_limite_diario_default": "20", "ia_max_ajustes": "4"}
    assert client.post("/admin/ia", data={**datos, "instrumento_umbral_oa": "5"}).status_code == 422
    assert client.post("/admin/ia", data={**datos, "instrumento_umbral_oa": "70"}).status_code == 302
    with app.app_context():
        assert esp.umbral() == 70
