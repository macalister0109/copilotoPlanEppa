"""W06b: los planes anuales del profesor en el Word del colegio (uno por año y nivel)."""
import io
import zipfile

import pytest
from conftest import login
from lxml import etree
from plantilla_plan_anual_falsa import docx as plantilla
from test_t20_plan_anual import catalogo, profe  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.services import plan_anual_word as paw

NS = paw.NS
W = "{%s}" % NS["w"]


def _xml(contenido):
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        assert "word/numbering.xml" in z.namelist()  # se copian todas las partes de la plantilla
        texto = z.read("word/document.xml").decode("utf-8")
    assert "�" not in texto
    return etree.fromstring(texto.encode("utf-8"))


def _textos(el):
    return "".join(el.xpath(".//w:t/text()", namespaces=NS))


def _tablas(raiz):
    return raiz.xpath("//w:body/w:tbl", namespaces=NS)


def _celdas(fila):
    """[(texto, span)] de una fila."""
    return [(_textos(tc), int((tc.xpath("./w:tcPr/w:gridSpan/@w:val", namespaces=NS) or ["1"])[0]))
            for tc in fila.findall(f"{W}tc")]


# --- Unión de períodos y filas ----------------------------------------------------------------------

def test_unir_periodos_consecutivos_iguales():
    assert paw.unir(["a", "a", "b", ""]) == [("a", 2), ("b", 1), ("", 1)]
    assert paw.unir(["", "", "x", "x"]) == [("", 1), ("", 1), ("x", 2)]  # los vacíos no se unen
    assert paw.unir(["x", "", "x", "x"]) == [("x", 1), ("", 1), ("x", 2)]
    assert paw.unir(["", "", "", ""]) == [("", 1)] * 4


def _grilla_tp():
    aes = [{"id": 11, "codigo": "1.1", "texto": "Diseña algoritmos"},
           {"id": 12, "codigo": "1.2", "texto": "Programa en equipo"},
           {"id": 13, "codigo": "1.3", "texto": "Prueba y corrige"}]
    return [{"oa": {"id": 1, "codigo": "OA 1", "texto": "Desarrollar programas"}, "aes": aes},
            {"oa": {"id": 2, "codigo": "OA 2", "texto": "Sin marcar"}, "aes": [{"id": 21, "codigo": "2.1",
                                                                              "texto": "x"}]}]


def test_filas_de_un_modulo_con_ae():
    marcadas = {(1, 1, 11), (2, 1, 12), (3, 1, 13), (4, 1, 13)}
    filas = paw.filas_de_plan(_grilla_tp(), marcadas, "Tercero Medio")
    assert filas == [
        {"tipo": "nivel", "primera": "Tercero Medio", "periodos": ["OA 1: Desarrollar programas"] * 4},
        {"tipo": "competencias", "primera": None,
         "periodos": ["Diseña algoritmos", "Programa en equipo", "Prueba y corrige", "Prueba y corrige"]},
    ]  # el OA 2, sin marcas, no aparece


def test_oa_solo_en_algunos_periodos_y_varios_ae_en_uno():
    filas = paw.filas_de_plan(_grilla_tp(), {(2, 1, 11), (2, 1, 12), (3, 1, 13)}, "Tercero Medio")
    assert filas[0]["periodos"] == ["", "OA 1: Desarrollar programas", "OA 1: Desarrollar programas", ""]
    assert filas[1]["periodos"] == ["", "Diseña algoritmos\nPrograma en equipo", "Prueba y corrige", ""]


def test_filas_de_una_asignatura_sin_ae():
    grilla = [{"oa": {"id": i, "codigo": f"OA {i}", "texto": f"Texto {i}"}, "aes": []} for i in (1, 2, 3)]
    filas = paw.filas_de_plan(grilla, {(1, 1, 0), (1, 2, 0), (2, 1, 0), (2, 2, 0), (4, 3, 0)}, "Cuarto Medio")
    assert filas == [{"tipo": "nivel", "primera": "Cuarto Medio",
                      "periodos": ["OA 1: Texto 1\nOA 2: Texto 2"] * 2 + ["", "OA 3: Texto 3"]}]


def test_plan_sin_marcas_deja_la_fila_de_nivel_vacia():
    assert paw.filas_de_plan(_grilla_tp(), set(), "Tercero Medio") == [
        {"tipo": "nivel", "primera": "Tercero Medio", "periodos": ["", "", "", ""]}]


# --- Armado con la plantilla ------------------------------------------------------------------------

def _bloques():
    largo = "\n".join(f"OA {i}: Un objetivo con tildes, ñandú y más texto para alargar la celda" for i in range(30))
    return [
        {"profesor": "Fulana Ñúñez", "asignatura": "Diseño de bases de datos",
         "filas": paw.filas_de_plan(_grilla_tp(), {(1, 1, 11), (2, 1, 12), (3, 1, 13), (4, 1, 13)},
                                    "Tercero Medio")},
        {"profesor": "Fulana Ñúñez", "asignatura": "Educación ciudadana",
         "filas": [{"tipo": "nivel", "primera": "Tercero Medio", "periodos": [largo, largo, "", ""]}]},
    ]


def test_armar_un_bloque_por_plan():
    raiz = _xml(paw.armar(plantilla(), 2027, _bloques()))
    cuerpo = raiz.find(f"{W}body")
    textos = [_textos(p) for p in cuerpo.findall(f"{W}p")]
    assert "PLAN ANUAL 2027" in textos and "PLAN ANUAL 2026" not in textos
    datos = [p for p in cuerpo.findall(f"{W}p") if _textos(p) == "Datos"]
    assert len(datos) == 2  # numeración de Word: A/B y después C/D, con el mismo numId
    assert all(p.xpath("./w:pPr/w:numPr/w:numId/@w:val", namespaces=NS) == ["4"] for p in datos)
    assert len(raiz.xpath("//w:br[@w:type='page']", namespaces=NS)) == 1  # un salto entre los dos bloques

    for nombre in ("Diseño de bases de datos", "Educación ciudadana"):
        cajas = raiz.xpath(f"//w:txbxContent[contains(., '{nombre}')]", namespaces=NS)
        assert len(cajas) == 2  # la versión DrawingML y la VML
        for caja in cajas:
            parrafos = [_textos(p) for p in caja.findall(f"{W}p")]
            assert parrafos == ["NOMBRE PROFESOR: Fulana Ñúñez", f"ASIGNATURA: {nombre}"]
    ids = raiz.xpath("//wp:docPr/@id", namespaces=NS)
    assert len(ids) == len(set(ids)) == 3  # el logo y un cuadro por bloque


def test_tablas_con_union_de_periodos_y_sin_alto_fijo():
    tabla_tp, tabla_fg = _tablas(_xml(paw.armar(plantilla(), 2027, _bloques())))
    filas = tabla_tp.findall(f"{W}tr")
    assert len(filas) == 3  # encabezado, nivel y competencias: la fila vacía de más se descarta
    assert _celdas(filas[0])[0] == ("NIVEL", 1)
    assert _celdas(filas[1]) == [("Tercero Medio", 1), ("OA 1: Desarrollar programas", 4)]
    assert _celdas(filas[2]) == [("COMPETENCIAS", 1), ("Diseña algoritmos", 1), ("Programa en equipo", 1),
                                 ("Prueba y corrige", 2)]
    ancho = filas[2].findall(f"{W}tc")[3].xpath("./w:tcPr/w:tcW/@w:w", namespaces=NS)
    assert ancho == [str(2127 + 1967)]  # la celda unida mide lo de sus columnas
    assert not tabla_tp.xpath(".//w:trHeight[@w:hRule='exact']", namespaces=NS)

    filas = tabla_fg.findall(f"{W}tr")
    assert len(filas) == 2  # sin AE: sin fila de competencias
    celdas = filas[1].findall(f"{W}tc")
    assert len(celdas) == 4 and _celdas(filas[1])[2:] == [("", 1), ("", 1)]  # períodos vacíos, sin relleno
    assert len(celdas[1].findall(f"{W}p")) == 30  # una línea por OA, sin cortar nada
    assert "OA 29: Un objetivo con tildes, ñandú" in _textos(celdas[1])


def test_la_plantilla_invalida_reclama():
    with pytest.raises(paw.PlantillaInvalida):
        paw.armar(plantilla(sin="tabla"), 2027, _bloques())


# --- Ruta y «Mis planes» ------------------------------------------------------------------------------

@pytest.fixture
def con_plantilla(app, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    with app.app_context():
        paw.PLANTILLA.instalar(plantilla(), "FORMATO PLAN ANUAL-2026.docx")


def test_mis_planes_ofrece_el_word_por_anio_y_nivel(app, profe, plan, con_plantilla):  # noqa: F811
    html = profe.get("/planes").get_data(as_text=True)
    assert "Descargar Word (3° medio 2026)" in html and 'href="/planes/word/2026/3"' in html
    assert "4° medio" not in html  # el plan es de un módulo de 3° (aunque tenga un curso de 4°)
    assert 'href="/planes/word/2026/3"' in profe.get(f"/planes/{plan}").get_data(as_text=True)

    r = profe.get("/planes/word/2026/3")
    assert r.status_code == 200 and r.mimetype == paw.MIME
    assert "filename*=UTF-8''Plan%20anual%202026%20-%203%C2%B0%20medio.docx" in r.headers["Content-Disposition"]
    raiz = _xml(r.data)
    texto = _textos(raiz)
    assert "Programación y bases de datos" in texto and "NOMBRE PROFESOR: Macarena" in texto
    assert "Tercero Medio" in texto and "Construye algoritmos y diagramas de flujo" in texto


def test_solo_los_planes_propios_y_del_nivel(app, client, catalogo, plan, con_plantilla, crear_usuario):  # noqa: F811
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    login(client, email="otra@colegio.cl")
    assert client.get("/planes/word/2026/3").status_code == 404  # no tiene planes de 3° en 2026
    with app.app_context():
        programa = consultar_uno("SELECT programa_id FROM plan_anual WHERE id = %s", (plan,))["programa_id"]
        ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                 "VALUES (%s, %s, %s, 2026)", (otra, catalogo["asig"]["PBD"], programa))
    texto = _textos(_xml(client.get("/planes/word/2026/3").data))
    assert "NOMBRE PROFESOR: Otra" in texto and "Macarena" not in texto


def test_sin_plantilla_avisa(app, profe, plan, tmp_path):  # noqa: F811
    app.config["UPLOAD_DIR"] = str(tmp_path)
    html = profe.get("/planes").get_data(as_text=True)
    assert "Descargar Word" not in html
    r = profe.get("/planes/word/2026/3", follow_redirects=True)
    assert "Aún no hay una plantilla del plan anual" in r.get_data(as_text=True)
