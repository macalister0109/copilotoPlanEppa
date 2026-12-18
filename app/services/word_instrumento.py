"""El instrumento de evaluación en Word (W04), armado desde cero (sin plantilla del colegio).

Mismo enfoque que exportar.py: un .docx mínimo escrito a mano (zip con XML), sin dependencias nuevas.
- Hoja del estudiante: ficha (asignatura, cursos, OA, meta, tipo, puntaje y exigencia), datos del estudiante,
  instrucciones y el instrumento (ítems con opciones, o la rúbrica, pauta o escala como tabla).
- Después de un salto de página, para el docente: «Pauta de corrección» (solo la prueba), la tabla de
  especificaciones (W03) y la escala de notas.
Todo el texto pasa por `limpiar` y se escapa: el contenido viene de la IA o del docente.
"""
import io
import re
import zipfile
from xml.sax.saxutils import escape

from . import instrumentos as ins

MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_NO_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")  # prohibidos en XML 1.0
_NO_ARCHIVO = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
_ANCHO_UTIL = 9638  # A4 con márgenes de 2 cm, en veinteavos de punto
_COLUMNAS_ESCALA = 4  # pares Puntaje/Nota por fila de la tabla de la escala

_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""
_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""
_STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {_W}>
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
<w:sz w:val="22"/><w:lang w:val="es-CL"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="160"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>
<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/>
<w:pPr><w:keepNext/><w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="1"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/>
<w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/>
<w:left w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/>
<w:right w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/>
<w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders>
<w:tblCellMar><w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>
</w:styles>"""


def limpiar(texto):
    """Texto sin los caracteres que XML no admite (Word no abriría el archivo)."""
    return _NO_XML.sub("", str(texto if texto is not None else ""))


def nombre_archivo(titulo):
    """«Instrumento - <título>.docx», sin los caracteres que Windows no acepta en un nombre."""
    limpio = re.sub(r"\s+", " ", _NO_ARCHIVO.sub(" ", limpiar(titulo))).strip(" .")[:120].strip()
    return f"Instrumento - {limpio}.docx" if limpio else "Instrumento.docx"


def _n(x):
    """Número con coma decimal: 2.5 → «2,5»."""
    return f"{float(x):g}".replace(".", ",")


# --- Piezas de WordprocessingML ---------------------------------------------------------------------

def _run(texto, negrita=False):
    """Un run; los saltos de línea del texto pasan a <w:br/>."""
    rpr = "<w:rPr><w:b/></w:rPr>" if negrita else ""
    partes = limpiar(texto).split("\n")
    cuerpo = "<w:br/>".join(f'<w:t xml:space="preserve">{escape(p)}</w:t>' for p in partes)
    return f"<w:r>{rpr}{cuerpo}</w:r>"


def _p(*runs, estilo=None, sangria=0, alinear=None):
    """Un párrafo. `runs`: textos (str) o pares (texto, negrita)."""
    ppr = ""
    if estilo or sangria or alinear:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{estilo}"/>' if estilo else "") \
              + (f'<w:ind w:left="{sangria}"/>' if sangria else "") \
              + (f'<w:jc w:val="{alinear}"/>' if alinear else "") + "</w:pPr>"
    contenido = "".join(_run(r) if isinstance(r, str) else _run(*r) for r in runs)
    return f"<w:p>{ppr}{contenido}</w:p>"


def _salto_de_pagina():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def _celda(texto, ancho, negrita=False, alinear=None):
    lineas = limpiar(texto).split("\n") if texto not in (None, "") else [""]
    parrafos = "".join(_p((linea, negrita), alinear=alinear) for linea in lineas)
    return f'<w:tc><w:tcPr><w:tcW w:w="{ancho}" w:type="dxa"/></w:tcPr>{parrafos}</w:tc>'


def _tabla(encabezado, filas, anchos=None, primera_negrita=False, derecha=()):
    """Tabla con bordes. `encabezado`: lista de títulos (se repite en cada página) o None. `derecha`: índices de
    columnas alineadas a la derecha (números)."""
    columnas = len(encabezado or filas[0])
    anchos = anchos or [_ANCHO_UTIL // columnas] * columnas
    grid = "".join(f'<w:gridCol w:w="{a}"/>' for a in anchos)
    xml = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="{sum(anchos)}" w:type="dxa"/>'
           f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>']
    if encabezado:
        celdas = "".join(_celda(t, a, negrita=True) for t, a in zip(encabezado, anchos))
        xml.append(f'<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>{celdas}</w:tr>')
    for fila in filas:
        celdas = "".join(_celda(t, a, negrita=primera_negrita and i == 0, alinear="right" if i in derecha else None)
                         for i, (t, a) in enumerate(zip(fila, anchos)))
        xml.append(f"<w:tr><w:trPr><w:cantSplit/></w:trPr>{celdas}</w:tr>")
    xml.append("</w:tbl>")
    return "".join(xml) + _p("")  # Word exige un párrafo entre tablas seguidas y al final de una celda


def _anchos(*proporciones):
    total = sum(proporciones)
    anchos = [_ANCHO_UTIL * p // total for p in proporciones]
    anchos[0] += _ANCHO_UTIL - sum(anchos)
    return anchos


# --- Contenido ---------------------------------------------------------------------------------------

def _ficha(eppa, instrumento, oas, escala):
    tipo = instrumento["tipo"]
    oa = "\n".join(f"{codigo}: {texto}" for codigo, texto in oas) or "Sin OA elegidos en la sección F"
    filas = [("Asignatura", eppa.get("asignatura") or ""), ("Curso(s)", eppa.get("cursos") or ""),
             ("Objetivos de aprendizaje", oa), ("Meta de aprendizaje", eppa.get("meta") or "Sin completar"),
             ("Tipo de instrumento", ins.NOMBRES[tipo]),
             ("Puntaje total", f"{_n(escala['maximo'])} pts" if escala else "Sin puntaje"),
             ("Exigencia", f"{instrumento['exigencia']} % para la nota 4,0")]
    return _tabla(None, filas, _anchos(1, 3), primera_negrita=True)


def _datos_estudiante(escala):
    xml = _p("Nombre: ______________________________   Curso: ________   Fecha: ________")
    if escala:
        xml += _p(f"Puntaje: ______ de {_n(escala['maximo'])} pts      Nota: ______")
    return xml


def _cuerpo(tipo, c):
    xml = []
    if c.get("instrucciones"):
        xml.append(_p(("Instrucciones: ", True), c["instrucciones"]))
    if tipo in ("rubrica", "rubrica_presentacion"):
        niveles = c["niveles"]
        encabezado = ["Criterio"] + [f"{n['nombre']} ({_n(n['puntos'])} pts)" for n in niveles]
        filas = [[cr["criterio"], *cr["descriptores"]] for cr in c["criterios"]]
        xml.append(_tabla(encabezado, filas, _anchos(3, *[4] * len(niveles)), primera_negrita=True))
    elif tipo == "pauta_cotejo":
        filas = [[i["indicador"], "", "", _n(i["puntos"])] for i in c["indicadores"]]
        xml.append(_tabla(["Indicador", "Sí", "No", "Puntaje"], filas, _anchos(12, 1, 1, 2), derecha=(3,)))
    elif tipo == "escala_apreciacion":
        niveles = c["niveles"]
        encabezado = ["Indicador"] + [f"{n['nombre']} ({_n(n['puntos'])})" for n in niveles]
        filas = [[i["indicador"], *[""] * len(niveles)] for i in c["indicadores"]]
        xml.append(_tabla(encabezado, filas, _anchos(4 * len(niveles), *[2] * len(niveles))))
    else:
        for numero, it in enumerate(c["items"], 1):
            xml.append(_p((f"{numero}. ", True), it["enunciado"],
                          f"   ({ins.TIPOS_ITEM[it['tipo']]}, {_n(it['puntos'])} pts)"))
            if it["tipo"] == "seleccion_multiple":
                xml += [_p(f"{chr(ord('a') + k)}) {o}", sangria=567) for k, o in enumerate(it["opciones"])]
            elif it["tipo"] == "verdadero_falso":
                xml.append(_p("V ____   F ____", sangria=567))
            elif it["tipo"] == "desarrollo":
                xml += [_p("_" * 80, sangria=0) for _ in range(3)]
    return "".join(xml)


def _pauta(c):
    filas = [[str(n), it["enunciado"], " / ".join(it["respuestas"]), _n(it["puntos"])]
             for n, it in enumerate(c["items"], 1)]
    return _p("Pauta de corrección", estilo="Heading2") \
        + _tabla(["N°", "Ítem", "Respuesta esperada", "Puntaje"], filas, _anchos(1, 8, 8, 2), derecha=(3,))


def _especificaciones(t):
    xml = [_p("Tabla de especificaciones", estilo="Heading2")]
    xml += [_p(f"Aviso: {a}") for a in t["avisos"]]
    filas = [[f["nombre"] + (f"\n{f['texto']}" if f.get("texto") else ""), "; ".join(f["indicadores"]),
              ", ".join(str(x) for x in f["numeros"]), _n(f["puntaje"]), f"{f['porcentaje']} %"]
             for f in t["filas"]]
    filas.append(["Total", "", "", t["total_texto"], f"{t['total_porcentaje']} %"])
    xml.append(_tabla(["OA", "Indicadores o criterios", "Ítems", "Puntaje", "%"], filas,
                      _anchos(6, 6, 2, 2, 2), derecha=(3, 4)))
    return "".join(xml)


def _escala(e):
    xml = [_p("Escala de notas", estilo="Heading2"),
           _p(f"Puntaje máximo: {_n(e['maximo'])} pts. Nota 4,0 con {_n(round(float(e['aprobacion']), 2))} pts "
              f"(exigencia del {e['exigencia']} %). Nota mínima 2,0 y máxima 7,0.")]
    pares = [(_n(p), f"{float(n):.1f}".replace(".", ",")) for p, n in e["tabla"]]
    alto = -(-len(pares) // _COLUMNAS_ESCALA)  # por columnas, como se lee una escala impresa
    filas = []
    for r in range(alto):
        fila = []
        for k in range(_COLUMNAS_ESCALA):
            i = k * alto + r
            fila += list(pares[i]) if i < len(pares) else ["", ""]
        filas.append(fila)
    encabezado = ["Puntaje", "Nota"] * _COLUMNAS_ESCALA
    xml.append(_tabla(encabezado, filas, derecha=tuple(range(2 * _COLUMNAS_ESCALA))))
    return "".join(xml)


def armar(eppa, instrumento, oas, especificaciones=None, escala=None):
    """El .docx (bytes). `oas`: [(código, texto)] de F; `especificaciones` y `escala`: ya calculadas (o None)."""
    c, tipo = instrumento["contenido"], instrumento["tipo"]
    partes = [_p(f"{eppa.get('asignatura') or ''} · {eppa.get('cursos') or ''} · {eppa.get('anio') or ''}"),
              _p(c["titulo"], estilo="Title"), _ficha(eppa, instrumento, oas, escala),
              _datos_estudiante(escala), _cuerpo(tipo, c), _salto_de_pagina(),
              _p(f"Para el docente: {c['titulo']}", estilo="Heading1")]
    if tipo == "prueba":
        partes.append(_pauta(c))
    if especificaciones:
        partes.append(_especificaciones(especificaciones))
    if escala:
        partes.append(_escala(escala))
    seccion = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" '
               'w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>')
    documento = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {_W}><w:body>'
                 + "".join(partes) + seccion + "</w:body></w:document>")
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        z.writestr("word/styles.xml", _STYLES)
        z.writestr("word/document.xml", documento.encode("utf-8"))
    return salida.getvalue()
