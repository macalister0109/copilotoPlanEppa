"""Instrumentos · I05 – Editar el instrumento en tablas, elegir la exigencia y ver la escala de notas al pie.

Contrato del formulario: titulo, instrucciones, exigencia y, según el tipo, nivel-J-nombre / nivel-J-puntos,
criterio-I y descriptor-I-J (rúbricas), indicador-I y puntos-I (pauta), indicador-I (escala) e
item-I-{tipo,indicador,enunciado,opciones,respuestas,puntos} (prueba; opciones y respuestas, una por línea).
Los botones «accion»: guardar, agregar y borrar:I (agregar y quitar no guardan hasta «guardar»).
"""
import copy
import json

import pytest
from conftest import login
from test_i03_esquemas_instrumentos import ESCALA, PAUTA, PRUEBA, RUBRICA
from test_i04_generar_instrumento import _guardado, _pegar, _url, evaluacion  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import ejecutar


def _num(x):
    return str(x).replace(".", ",")


def formulario(tipo, c, exigencia="60", accion="guardar"):
    f = {"titulo": c["titulo"], "instrucciones": c["instrucciones"], "exigencia": exigencia, "accion": accion}
    for j, n in enumerate(c.get("niveles", [])):
        f[f"nivel-{j}-nombre"], f[f"nivel-{j}-puntos"] = n["nombre"], _num(n["puntos"])
    if tipo in ("rubrica", "rubrica_presentacion"):
        for i, cr in enumerate(c["criterios"]):
            f[f"criterio-{i}"] = cr["criterio"]
            for j, d in enumerate(cr["descriptores"]):
                f[f"descriptor-{i}-{j}"] = d
    elif tipo == "pauta_cotejo":
        for i, ind in enumerate(c["indicadores"]):
            f[f"indicador-{i}"], f[f"puntos-{i}"] = ind["indicador"], _num(ind["puntos"])
    elif tipo == "escala_apreciacion":
        for i, ind in enumerate(c["indicadores"]):
            f[f"indicador-{i}"] = ind["indicador"]
    else:
        for i, it in enumerate(c["items"]):
            f.update({f"item-{i}-tipo": it["tipo"], f"item-{i}-indicador": it["indicador"],
                      f"item-{i}-enunciado": it["enunciado"], f"item-{i}-opciones": "\n".join(it["opciones"]),
                      f"item-{i}-respuestas": "\n".join(it["respuestas"]), f"item-{i}-puntos": _num(it["puntos"])})
    return f


def _contenido(app, evaluacion):  # noqa: F811
    return json.loads(_guardado(app, evaluacion)["contenido"])


@pytest.mark.parametrize("tipo, datos", [("rubrica", RUBRICA), ("rubrica_presentacion", RUBRICA),
                                         ("pauta_cotejo", PAUTA), ("escala_apreciacion", ESCALA),
                                         ("prueba", PRUEBA)])
def test_guardar_sin_cambios_deja_lo_mismo(app, profe, eppa, evaluacion, tipo, datos):  # noqa: F811
    _pegar(profe, eppa, evaluacion, tipo, datos)
    r = profe.post(_url(eppa, evaluacion), data=formulario(tipo, datos))
    assert r.status_code == 302 and r.headers["Location"].endswith(_url(eppa, evaluacion))
    assert _contenido(app, evaluacion) == datos


def test_el_formulario_trae_lo_guardado(profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert 'name="indicador-0"' in html and "Tiene un único inicio" in html
    assert 'name="exigencia"' in html and 'value="60"' in html


def test_guardar_cambios_y_exigencia(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    f = formulario("pauta_cotejo", PAUTA, exigencia="70")
    f["indicador-0"], f["puntos-0"], f["titulo"] = "Tiene un inicio y un fin", "1,5", "Pauta del diagrama"
    profe.post(_url(eppa, evaluacion), data=f)
    fila = _guardado(app, evaluacion)
    c = json.loads(fila["contenido"])
    assert (fila["titulo"], fila["exigencia"]) == ("Pauta del diagrama", 70)
    assert c["indicadores"][0] == {"indicador": "Tiene un inicio y un fin", "puntos": 1.5}


def test_quitar_y_agregar_no_guardan_hasta_guardar(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    html = profe.post(_url(eppa, evaluacion), data=formulario("pauta_cotejo", PAUTA, accion="borrar:0")) \
        .get_data(as_text=True)
    # El formulario queda sin la fila 0 (la vista de lectura sigue mostrando lo guardado).
    assert 'name="indicador-1"' not in html and ">Usa condicionales</textarea>" in html
    html = profe.post(_url(eppa, evaluacion), data=formulario("pauta_cotejo", PAUTA, accion="agregar")) \
        .get_data(as_text=True)
    assert 'name="indicador-2"' in html
    assert _contenido(app, evaluacion) == PAUTA


def test_agregar_en_cada_tipo(profe, eppa, evaluacion):  # noqa: F811
    for tipo, datos, campo in (("rubrica", RUBRICA, 'name="criterio-2"'), ("escala_apreciacion", ESCALA,
                               'name="indicador-2"'), ("prueba", PRUEBA, 'name="item-4-enunciado"')):
        _pegar(profe, eppa, evaluacion, tipo, datos)
        html = profe.post(_url(eppa, evaluacion), data=formulario(tipo, datos, accion="agregar")).get_data(as_text=True)
        assert campo in html, tipo


def test_error_de_formato_no_guarda(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "prueba", PRUEBA)
    malo = copy.deepcopy(PRUEBA)
    malo["items"][2]["enunciado"] = "Un algoritmo es un conjunto de pasos ordenados."
    r = profe.post(_url(eppa, evaluacion), data=formulario("prueba", malo))
    assert r.status_code == 422 and "____" in r.get_data(as_text=True)
    assert _contenido(app, evaluacion) == PRUEBA


@pytest.mark.parametrize("campo, valor, mensaje", [
    ("puntos-0", "dos", "Indicador 1: el puntaje debe ser un número"),
    ("exigencia", "0", "La exigencia debe ser un número entre 1 y 99"),
    ("exigencia", "100", "La exigencia debe ser un número entre 1 y 99"),
    ("exigencia", "x", "La exigencia debe ser un número entre 1 y 99")])
def test_numeros_invalidos(app, profe, eppa, evaluacion, campo, valor, mensaje):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    f = formulario("pauta_cotejo", PAUTA)
    f[campo] = valor
    r = profe.post(_url(eppa, evaluacion), data=f)
    assert r.status_code == 422 and mensaje in r.get_data(as_text=True)
    assert _guardado(app, evaluacion)["exigencia"] == 60


def test_escala_de_notas_al_pie(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "rubrica", RUBRICA)  # 2 criterios × 4 pts = 8 pts
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Puntaje máximo: 8 pts" in html and "exigencia del 60 %" in html
    assert "<td>5</td><td>4,2</td>" in html and '<td>4</td><td class="text-danger">3,7</td>' in html
    with app.app_context():
        ejecutar("UPDATE eppa_instrumento SET exigencia = 50 WHERE evaluacion_id = %s", (evaluacion,))
    assert "<td>4</td><td>4,0</td>" in profe.get(_url(eppa, evaluacion)).get_data(as_text=True)


def test_codocente_ve_sin_editar(app, client, profe, eppa, evaluacion, crear_usuario):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    client.post("/auth/logout")
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, otra))
    login(client, email="otra@colegio.cl")
    html = client.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert "Tiene un único inicio" in html and 'name="indicador-0"' not in html and "Puntaje máximo" in html
    assert client.post(_url(eppa, evaluacion), data=formulario("pauta_cotejo", PAUTA)).status_code == 403


@pytest.mark.parametrize("tipo, datos", [("rubrica", RUBRICA), ("prueba", PRUEBA)])
def test_formulario_accesible(profe, eppa, evaluacion, tipo, datos):  # noqa: F811
    from test_t35_accesibilidad import problemas
    _pegar(profe, eppa, evaluacion, tipo, datos)
    assert problemas(profe.get(_url(eppa, evaluacion)).get_data(as_text=True)) == []
