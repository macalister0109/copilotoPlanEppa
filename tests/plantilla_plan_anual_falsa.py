"""Un Word mínimo con la estructura de FORMATO PLAN ANUAL-2026.docx (que no está en git, W06).

- un logo (imagen en el cuerpo, con su `wp:docPr`) y el título «PLAN ANUAL 2026»;
- «Datos» y «DISTRIBUCIÓN de los OA» con numeración automática de Word (numId 4, letras mayúsculas);
- un cuadro de texto anclado (DrawingML en mc:Choice y VML en mc:Fallback) con «NOMBRE PROFESOR:» y
  «ASIGNATURA:»;
- una tabla de 5 columnas: encabezado NIVEL | PERÍODO 1 | PERIODO 2 | PERIODO 3 | PERÍODO 4, una fila vacía de
  alto 453, otra de alto 427 y la fila «COMPETENCIAS».
`sin` quita una de las marcas (para probar la validación).
"""
import io
import zipfile

from plantilla_eppa_falsa import _NS

ANCHOS = (2069, 2042, 2126, 2127, 1967)
_RPR = '<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="20"/></w:rPr>'


def _p(texto, numerado=False, negrita=False):
    ppr = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="4"/></w:numPr></w:pPr>' if numerado else ""
    rpr = "<w:rPr><w:b/></w:rPr>" if negrita else ""
    return f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{texto}</w:t></w:r></w:p>'


_VACIO = "<w:p/>"


def _logo():
    return ('<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            '<wp:extent cx="900000" cy="600000"/><wp:docPr id="1" name="Imagen 1"/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"/></a:graphic>'
            '</wp:inline></w:drawing></w:r></w:p>')


def _caja(etiquetas):
    contenido = "".join(f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr><w:r>{_RPR}<w:t xml:space="preserve">{e}</w:t>'
                        "</w:r></w:p>" for e in etiquetas)
    return (
        '<w:p><w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
        '<wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" relativeHeight="2" '
        'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
        '<wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH>'
        '<wp:positionV relativeFrom="paragraph"><wp:posOffset>60000</wp:posOffset></wp:positionV>'
        '<wp:extent cx="6120000" cy="648000"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
        '<wp:docPr id="2" name="Cuadro de texto 2"/><wp:cNvGraphicFramePr/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
        '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="6120000" cy="648000"/>'
        '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></wps:spPr>'
        f'<wps:txbx><w:txbxContent>{contenido}</w:txbxContent></wps:txbx>'
        '<wps:bodyPr anchor="t"><a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic>'
        '</wp:anchor></w:drawing></mc:Choice><mc:Fallback><w:pict>'
        '<v:shape id="cuadro2" o:spid="_x0000_s2" type="#_x0000_t202" '
        'style="position:absolute;margin-left:0;margin-top:4.7pt;width:481.9pt;height:51pt;z-index:2" '
        f'fillcolor="#FFFFFF"><v:textbox><w:txbxContent>{contenido}</w:txbxContent></v:textbox></v:shape>'
        '</w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>'
    )


def _celda(texto, ancho, negrita=False):
    return (f'<w:tc><w:tcPr><w:tcW w:w="{ancho}" w:type="dxa"/></w:tcPr>'
            f'<w:p><w:r>{"<w:rPr><w:b/></w:rPr>" if negrita else _RPR}<w:t xml:space="preserve">{texto}</w:t>'
            "</w:r></w:p></w:tc>")


def _fila(textos, alto, negrita_primera=False):
    celdas = "".join(_celda(t, a, negrita_primera and i == 0) for i, (t, a) in enumerate(zip(textos, ANCHOS)))
    return f'<w:tr><w:trPr><w:trHeight w:val="{alto}"/></w:trPr>{celdas}</w:tr>'


def _tabla(encabezado=True, competencias=True):
    grid = "".join(f'<w:gridCol w:w="{a}"/>' for a in ANCHOS)
    filas = []
    if encabezado:
        filas.append(_fila(["NIVEL", "PERÍODO 1", "PERIODO 2", "PERIODO 3", "PERÍODO 4"], 427, True))
    filas += [_fila([""] * 5, 453), _fila([""] * 5, 427)]
    if competencias:
        filas.append(_fila(["COMPETENCIAS", "", "", "", ""], 427, True))
    return ('<w:tbl><w:tblPr><w:tblStyle w:val="Tablaconcuadrcula"/><w:tblW w:w="0" w:type="auto"/></w:tblPr>'
            f'<w:tblGrid>{grid}</w:tblGrid>{"".join(filas)}</w:tbl>')


def documento(sin=None):
    partes = [_VACIO, _logo(), _VACIO]
    if sin != "titulo":
        partes.append(_p("PLAN ANUAL 2026", negrita=True))
    partes.append(_VACIO)
    if sin != "datos":
        partes.append(_p("Datos", numerado=True))
    if sin != "cuadro":
        partes.append(_caja(["NOMBRE PROFESOR:", "ASIGNATURA:"]))
    partes += [_VACIO, _VACIO]
    if sin != "distribucion":
        partes.append(_p("DISTRIBUCIÓN de los OA", numerado=True))
    partes.append(_VACIO)
    if sin != "tabla":
        partes.append(_tabla(encabezado=sin != "encabezado", competencias=sin != "competencias"))
    partes += [_VACIO, _VACIO]
    cuerpo = "".join(partes) + ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
                                '<w:pgMar w:top="1417" w:right="1701" w:bottom="1417" w:left="1701"/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_NS}><w:body>{cuerpo}'
            "</w:body></w:document>")


_NUMERACION = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="upperLetter"/>'
    '<w:lvlText w:val="%1."/></w:lvl></w:abstractNum><w:num w:numId="4"><w:abstractNumId w:val="0"/></w:num>'
    "</w:numbering>")


def docx(sin=None):
    """Siempre los mismos bytes (fecha fija en el zip), para poder compararlos."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def poner(nombre, datos):
            z.writestr(zipfile.ZipInfo(nombre, date_time=(2026, 1, 1, 0, 0, 0)), datos,
                       compress_type=zipfile.ZIP_DEFLATED)
        poner("[Content_Types].xml",
              '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
              '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
              "</Types>")
        poner("_rels/.rels",
              '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
              "</Relationships>")
        poner("word/_rels/document.xml.rels",
              '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
              "</Relationships>")
        poner("word/numbering.xml", _NUMERACION)
        poner("word/document.xml", documento(sin))
    return buf.getvalue()
