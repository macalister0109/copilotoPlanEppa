"""T33 – Word oficial relleno (C22): los 13 cuadros en ambas copias, con el alto ajustado."""
import io
import os
import zipfile
from pathlib import Path

import docx
import pytest
from conftest import login
from lxml import etree
from plantilla_eppa_falsa import ALTO, TITULOS, docx as plantilla_falsa
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t32_exportar_texto import _llenar

from app.db import consultar_uno, ejecutar
from app.services import exportar

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
      "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
      "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
      "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "v": "urn:schemas-microsoft-com:vml"}
REAL = Path(__file__).resolve().parent.parent / "documentos" / "Documentos2026"
FORMATO = REAL / "documentos" / "FORMATO EPPA-2026.docx"
EJEMPLO = REAL / "PBD" / "Fase 2" / "EPPA 03 - PBD.docx"


def _cuadros(textos):
    """13 cuadros con el contenido dado por letra (vacíos los demás)."""
    return [{"letra": letra, "titulo": titulo, "parrafos": textos.get(letra, [])}
            for letra, titulo in exportar.CUADROS]


def _documento(contenido):
    return etree.fromstring(zipfile.ZipFile(io.BytesIO(contenido)).read("word/document.xml"))


def _cajas(contenido):
    """{letra: [cajas]} en orden; cada caja = (párrafos DrawingML, párrafos VML, alto EMU, estilo VML)."""
    letras = {exportar.normalizar_titulo(t): letra for letra, t in exportar.CUADROS}
    salida, actual = {}, None
    for p in _documento(contenido).find("w:body", NS).iterchildren(f"{{{NS['w']}}}p"):
        propio = "".join(p.xpath("./w:r/w:t/text()", namespaces=NS))
        if exportar.normalizar_titulo(propio) in letras:
            actual = letras[exportar.normalizar_titulo(propio)]
            salida[actual] = []
            continue
        for alt in p.xpath("./w:r/mc:AlternateContent[mc:Choice//wps:txbx]", namespaces=NS):
            def textos(caja):
                return ["".join(q.xpath(".//w:t/text()", namespaces=NS)) for q in caja.findall("w:p", NS)]
            choice = alt.xpath("./mc:Choice//wps:txbx/w:txbxContent", namespaces=NS)[0]
            fallback = alt.xpath("./mc:Fallback//v:textbox/w:txbxContent", namespaces=NS)[0]
            alto = int(alt.xpath("./mc:Choice//wp:extent/@cy", namespaces=NS)[0])
            estilo = alt.xpath("./mc:Fallback//v:shape/@style", namespaces=NS)[0]
            salida[actual].append((textos(choice), textos(fallback), alto, estilo))
    return salida


def test_titulos_normalizados():
    assert exportar.normalizar_titulo("B -  Título") == "titulo"
    assert exportar.normalizar_titulo("F. Contenidos Mineduc") == "contenidos mineduc"
    assert exportar.normalizar_titulo("Materiales Pedagógicos") == "materiales pedagogicos"
    assert exportar.normalizar_titulo("Datos") == "datos"


def test_plantilla_sin_los_13_titulos_se_rechaza():
    exportar.validar_plantilla(plantilla_falsa())  # no reclama
    with pytest.raises(exportar.PlantillaInvalida, match="Evaluaciones"):
        exportar.validar_plantilla(plantilla_falsa(titulos=[t for t in TITULOS if t != "Evaluaciones"]))
    with pytest.raises(exportar.PlantillaInvalida):
        exportar.validar_plantilla(b"no es un zip")


def test_rellena_ambas_copias(app):
    textos = {"A": ["NOMBRE PROFESOR: Macarena, Ana", "CURSO: F"], "B": ["El Kiosquito"],
              "I": ["1. Diferenciar ciclos", "2. Usar acumuladores"], "M": []}
    salida = exportar.rellenar_docx(plantilla_falsa(), _cuadros(textos))
    cajas = _cajas(salida)
    assert list(cajas) == [letra for letra, _ in exportar.CUADROS]
    for letra, (choice, fallback, _, _) in ((x, c[0]) for x, c in cajas.items()):
        esperado = textos.get(letra) or [""]
        assert choice == esperado and fallback == esperado, letra
    assert "Fulana de Tal" not in salida.decode("latin-1")  # el nombre de ejemplo de la plantilla se va


def test_se_reabre_con_python_docx(app):
    salida = exportar.rellenar_docx(plantilla_falsa(), _cuadros({"B": ["Título <con> & símbolos"]}))
    documento = docx.Document(io.BytesIO(salida))
    assert any(p.text == "Actividades" for p in documento.paragraphs)
    assert _cajas(salida)["B"][0][0] == ["Título <con> & símbolos"]


def test_cuadros_en_linea_sin_superponerse(app):
    salida = exportar.rellenar_docx(plantilla_falsa(), _cuadros({}))
    raiz = _documento(salida)
    assert not raiz.xpath("//wp:anchor", namespaces=NS)  # en línea con el texto: empujan lo que sigue
    assert len(raiz.xpath("//wp:inline", namespaces=NS)) == 13
    for cajas in _cajas(salida).values():
        assert "position:absolute" not in cajas[0][3]


def test_alto_se_ajusta(app):
    largo = ["Una actividad con bastante detalle sobre lo que harán los estudiantes en clase. " * 3] * 6
    cajas = _cajas(exportar.rellenar_docx(plantilla_falsa(), _cuadros({"B": ["Corto"], "J": largo})))
    assert cajas["B"][0][2] == ALTO  # nunca menos que el alto original
    choice, _, alto, estilo = cajas["J"][0]
    assert alto > ALTO
    assert f"height:{alto / 12700:.2f}pt" in estilo  # la copia VML con el mismo alto


def test_cuadro_muy_largo_se_divide(app):
    largo = [f"{n}. Actividad número {n}: " + "detalle de la secuencia de clases. " * 6 for n in range(1, 41)]
    salida = exportar.rellenar_docx(plantilla_falsa(), _cuadros({"J": largo}))
    cajas = _cajas(salida)["J"]
    assert len(cajas) >= 2
    assert [t for c in cajas for t in c[0]] == largo  # todo, en orden, sin repetir
    assert [t for c in cajas for t in c[1]] == largo
    assert all(c[2] <= exportar.ALTO_MAXIMO for c in cajas)
    ids = _documento(salida).xpath("//wp:docPr/@id", namespaces=NS)
    assert len(ids) == len(set(ids))


@pytest.mark.skipif(not (FORMATO.exists() and EJEMPLO.exists()), reason="documentos/ del colegio no está")
def test_formato_real_con_eppa_03_pbd(app):
    from app.semillas_colegio import leer_eppa
    secciones = leer_eppa(EJEMPLO)
    textos = {letra: [linea for linea in texto.splitlines() if linea.strip()]
              for letra, texto in secciones.items()}
    textos["A"] = ["NOMBRE PROFESOR: Macarena", "ASIGNATURA: Programación y bases de datos",
                   "NIVEL: Tercero Medio", "CURSO: F"]
    plantilla = FORMATO.read_bytes()
    exportar.validar_plantilla(plantilla)
    salida = exportar.rellenar_docx(plantilla, _cuadros(textos))
    docx.Document(io.BytesIO(salida))
    cajas = _cajas(salida)
    for letra, esperado in textos.items():
        assert [t for c in cajas[letra] for t in c[0]] == esperado, letra
        assert [t for c in cajas[letra] for t in c[1]] == esperado, letra


# --- Plantilla vigente y descarga ---------------------------------------------------------

@pytest.fixture
def con_plantilla(app, tmp_path, bd):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    with app.app_context():
        return exportar.instalar_plantilla(plantilla_falsa())


def test_instalar_plantilla(app, con_plantilla, tmp_path):
    with app.app_context():
        assert consultar_uno("SELECT valor FROM config WHERE clave = 'plantilla_eppa_docx'")["valor"] == con_plantilla
        assert exportar.plantilla_actual() == plantilla_falsa()
        with pytest.raises(exportar.PlantillaInvalida):
            exportar.instalar_plantilla(plantilla_falsa(titulos=("Datos",)))
        assert consultar_uno("SELECT valor FROM config WHERE clave = 'plantilla_eppa_docx'")["valor"] == con_plantilla
    assert os.path.isfile(os.path.join(tmp_path, con_plantilla))


def test_descargar_word(app, profe, eppa, catalogo, crear_usuario, con_plantilla):  # noqa: F811
    _llenar(app, eppa, catalogo, crear_usuario)
    html = profe.get(f"/eppa/{eppa}/exportar").get_data(as_text=True)
    assert f'href="/eppa/{eppa}/exportar.docx"' in html
    r = profe.get(f"/eppa/{eppa}/exportar.docx")
    assert r.status_code == 200
    assert r.mimetype == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    disposicion = r.headers["Content-Disposition"]
    assert "attachment" in disposicion and "EPPA%2003%20-%20Programaci%C3%B3n" in disposicion
    cajas = _cajas(r.data)
    assert cajas["B"][0][0] == ["El Kiosquito"]
    assert cajas["A"][0][0][0] == "NOMBRE PROFESOR: Macarena, Ana Pérez"
    # Los codocentes también descargan; los ajenos no.
    profe.post("/auth/logout")
    login(profe, email="ana@colegio.cl")
    assert profe.get(f"/eppa/{eppa}/exportar.docx").status_code == 200
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    profe.post("/auth/logout")
    login(profe, email="otra@colegio.cl")
    assert profe.get(f"/eppa/{eppa}/exportar.docx").status_code == 404


def test_sin_plantilla_ofrece_el_texto(app, profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/exportar").get_data(as_text=True)
    assert "exportar.docx" not in html and "plantilla" in html
    r = profe.get(f"/eppa/{eppa}/exportar.docx", follow_redirects=True)
    assert "Aún no hay una plantilla de Word" in r.get_data(as_text=True)


def test_plantilla_danada_ofrece_el_texto(app, profe, eppa, con_plantilla):  # noqa: F811
    with open(os.path.join(app.config["UPLOAD_DIR"], con_plantilla), "wb") as f:
        f.write(plantilla_falsa(titulos=("Datos",)))
    r = profe.get(f"/eppa/{eppa}/exportar.docx", follow_redirects=True)
    html = r.get_data(as_text=True)
    assert "No se pudo armar el Word" in html and "Copiar EPPA" in html


def test_cargar_semillas_instala_la_plantilla(app, bd, tmp_path):
    carpeta = tmp_path / "documentos"
    carpeta.mkdir()
    (carpeta / "FORMATO EPPA-2026.docx").write_bytes(plantilla_falsa())
    app.config["UPLOAD_DIR"] = str(tmp_path / "uploads")
    with app.app_context():
        from app.semillas_colegio import cargar
        resumen = cargar(carpeta)
        assert any("Plantilla EPPA" in linea for linea in resumen)
        assert exportar.plantilla_actual() == plantilla_falsa()
        ejecutar("DELETE FROM config WHERE clave = 'plantilla_eppa_docx'")
