"""W04: el instrumento en Word (sin plantilla del colegio), con tildes y ñ en el contenido y en el nombre."""
import copy
import io
import zipfile
from urllib.parse import unquote

import pytest
from conftest import login
from lxml import etree
from test_i03_esquemas_instrumentos import ESCALA, PAUTA, PRUEBA, RUBRICA
from test_i04_generar_instrumento import _pegar, _url, evaluacion  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_w03_especificaciones import _oa_en_f

from app.db import ejecutar
from app.services import word_instrumento as wi

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TITULO = "Evaluación del año: diseño ñandú"
ACENTOS = "Explica cómo el ñandú elige la opción más rápida"


def _documento(contenido):
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        nombres = set(z.namelist())
        assert {"[Content_Types].xml", "_rels/.rels", "word/document.xml"} <= nombres
        for nombre in nombres:
            if nombre.endswith(".xml") or nombre.endswith(".rels"):
                etree.fromstring(z.read(nombre))  # todo el XML se abre
        xml = z.read("word/document.xml").decode("utf-8")
    assert "�" not in xml
    return xml


def _texto(xml):
    """Texto plano del documento, con «¶» por párrafo y «⏎» en los saltos de página."""
    raiz = etree.fromstring(xml.encode("utf-8"))
    partes = []
    for el in raiz.iter(f"{W}t", f"{W}br", f"{W}p"):
        if el.tag == f"{W}t":
            partes.append(el.text or "")
        elif el.tag == f"{W}br" and el.get(f"{W}type") == "page":
            partes.append("⏎")
        elif el.tag == f"{W}p":
            partes.append("¶")
    return "".join(partes)


def _prueba():
    p = copy.deepcopy(PRUEBA)
    p["titulo"] = TITULO
    p["items"][3]["enunciado"] = ACENTOS
    p["items"][3]["respuestas"] = ["Compara el año y la señal"]
    return p


# --- Servicio ------------------------------------------------------------------------------------

def test_nombre_de_archivo_con_tildes_y_sin_caracteres_prohibidos():
    assert wi.nombre_archivo("Evaluación: año 1/2") == "Instrumento - Evaluación año 1 2.docx"
    assert wi.nombre_archivo("   ") == "Instrumento.docx"


def test_texto_invalido_para_xml_se_limpia():
    assert wi.limpiar("a\x00b\x0bc\ttab\nlínea") == "abc\ttab\nlínea"


# --- Ruta ----------------------------------------------------------------------------------------

def test_descarga_prueba_con_tildes_pauta_al_final(app, profe, eppa, evaluacion):  # noqa: F811
    r = _pegar(profe, eppa, evaluacion, "prueba", _prueba())
    assert r.get_json()["ok"]
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert _url(eppa, evaluacion, ".docx") in html and "Descargar Word" in html

    r = profe.get(_url(eppa, evaluacion, ".docx"))
    assert r.status_code == 200
    assert r.mimetype == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    disposicion = r.headers["Content-Disposition"]
    assert disposicion.startswith("attachment;")
    assert 'filename="Instrumento - Evaluacion del ano diseno nandu.docx"' in disposicion  # ASCII
    assert "filename*=UTF-8''" in disposicion
    assert unquote(disposicion.split("filename*=UTF-8''")[1]) == f"Instrumento - {TITULO.replace(':', '')}.docx"

    texto = _texto(_documento(r.data))
    assert TITULO in texto and ACENTOS in texto
    assert "Meta de aprendizaje" in texto and "Diseñar un algoritmo de turnos para Gesta" in texto
    assert "Prueba escrita" in texto and "Exigencia" in texto and "60 %" in texto
    estudiante, docente = texto.split("⏎", 1)
    assert "Compara el año y la señal" not in estudiante  # sin respuestas en la hoja del estudiante
    assert "Bucle" in estudiante  # (es una opción)
    assert "Pauta de corrección" in docente and "Compara el año y la señal" in docente
    assert "Tabla de especificaciones" in docente and "100,0 %" in docente
    assert "Escala de notas" in docente and "4,0" in docente


@pytest.mark.parametrize("tipo, datos", [("rubrica", RUBRICA), ("pauta_cotejo", PAUTA),
                                         ("escala_apreciacion", ESCALA)])
def test_descarga_de_tablas(app, profe, eppa, evaluacion, tipo, datos):  # noqa: F811
    _pegar(profe, eppa, evaluacion, tipo, datos)
    r = profe.get(_url(eppa, evaluacion, ".docx"))
    assert r.status_code == 200
    xml = _documento(r.data)
    assert "<w:tbl>" in xml
    texto = _texto(xml)
    fila = (datos.get("criterios") or datos["indicadores"])[0]
    assert (fila.get("criterio") or fila["indicador"]) in texto
    if "niveles" in datos:
        assert datos["niveles"][0]["nombre"] in texto
    assert "Pauta de corrección" not in texto  # solo la prueba tiene respuestas


def test_documento_lo_abre_python_docx(app, profe, eppa, evaluacion):  # noqa: F811
    docx = pytest.importorskip("docx")
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)  # sin OA: guardado antes de marcar F
    _oa_en_f(app, eppa)
    documento = docx.Document(io.BytesIO(profe.get(_url(eppa, evaluacion, ".docx")).data))
    assert documento.paragraphs[0].text
    assert len(documento.tables) >= 3  # ficha, pauta, especificaciones (y escala)


def test_permisos(app, client, profe, eppa, evaluacion, crear_usuario):  # noqa: F811
    assert profe.get(_url(eppa, evaluacion, ".docx")).status_code == 404  # sin instrumento
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    client.post("/auth/logout")
    co = crear_usuario(email="co@colegio.cl", nombre="Co", roles=["profesor"])
    crear_usuario(email="ajena@colegio.cl", nombre="Ajena", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, co))
    login(client, email="co@colegio.cl")
    assert client.get(_url(eppa, evaluacion, ".docx")).status_code == 200  # el codocente también descarga
    client.post("/auth/logout")
    login(client, email="ajena@colegio.cl")
    assert client.get(_url(eppa, evaluacion, ".docx")).status_code in (403, 404)
