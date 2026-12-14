"""Un Word mínimo con la misma estructura que FORMATO EPPA-2026.docx (que no está en git).

Cada título va en un párrafo y, en el párrafo siguiente, un cuadro de texto flotante de alto
fijo (noAutofit), duplicado en DrawingML (mc:Choice) y VML (mc:Fallback), seguido de párrafos
vacíos que reservan su espacio. Los títulos llevan las variantes del original ("B -  Título",
"F. Contenidos Mineduc", mayúsculas en "Materiales Pedagógicos").
"""
import io
import zipfile

TITULOS = ("Datos", "B -  Título", "Duración", "Estrategia de enseñanza", "Descripción",
           "F. Contenidos Mineduc", "Énfasis colegial", "Meta de aprendizaje",
           "Metas parciales de aprendizaje", "Actividades", "Evaluaciones",
           "Materiales Pedagógicos", "Anexos Pedagógicos")
ALTO = 508000  # 40 pt en EMU
ANCHO = 6496050

_NS = (
    'xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:o="urn:schemas-microsoft-com:office:office" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
    'mc:Ignorable="w14 wp14"'
)
_PARRAFO_CAJA = ('<w:p><w:pPr><w:spacing/><w:rPr><w:lang w:val="es-MX"/></w:rPr></w:pPr>'
                 '<w:r><w:rPr><w:lang w:val="es-MX"/></w:rPr><w:t xml:space="preserve">{}</w:t></w:r></w:p>')


def _cuadro(n, texto_inicial=""):
    contenido = _PARRAFO_CAJA.format(texto_inicial)
    return (
        '<w:p><w:pPr><w:spacing/></w:pPr><w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
        f'<wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" relativeHeight="{n}" '
        'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
        '<wp:positionH relativeFrom="column"><wp:posOffset>41275</wp:posOffset></wp:positionH>'
        '<wp:positionV relativeFrom="paragraph"><wp:posOffset>120650</wp:posOffset></wp:positionV>'
        f'<wp:extent cx="{ANCHO}" cy="{ALTO}"/><wp:effectExtent l="0" t="0" r="19050" b="19050"/><wp:wrapNone/>'
        f'<wp:docPr id="{n}" name="Cuadro de texto {n}"/><wp:cNvGraphicFramePr/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
        '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{ANCHO}" cy="{ALTO}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></wps:spPr>'
        f'<wps:txbx><w:txbxContent>{contenido}</w:txbxContent></wps:txbx>'
        '<wps:bodyPr lIns="91440" tIns="45720" rIns="91440" bIns="45720" anchor="t">'
        '<a:prstTxWarp prst="textNoShape"/><a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic>'
        '<wp14:sizeRelV relativeFrom="margin"><wp14:pctHeight>0</wp14:pctHeight></wp14:sizeRelV>'
        '</wp:anchor></w:drawing></mc:Choice><mc:Fallback><w:pict>'
        f'<v:shape id="shape {n}" o:spid="_x0000_s{n}" type="#_x0000_t202" '
        'style="position:absolute;z-index:1;mso-position-horizontal-relative:text;margin-left:3.25pt;'
        'mso-position-vertical-relative:text;margin-top:9.50pt;width:511.50pt;height:40.00pt;'
        'mso-wrap-distance-left:9.00pt;v-text-anchor:top;visibility:visible;" fillcolor="#FFFFFF" '
        f'strokecolor="#000000"><v:textbox inset="0,0,0,0"><w:txbxContent>{contenido}</w:txbxContent>'
        '</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>'
    )


def _titulo(texto):
    return f'<w:p><w:pPr><w:keepNext/></w:pPr><w:r><w:rPr><w:b/></w:rPr><w:t>{texto}</w:t></w:r></w:p>'


_VACIO = '<w:p><w:pPr><w:spacing w:after="225"/></w:pPr><w:r><w:rPr><w:lang w:val="es-MX"/></w:rPr></w:r></w:p>'


def documento(titulos=TITULOS):
    partes = [_titulo("Estrategia para proyectos de aprendizaje - EPPA"), _VACIO]
    for n, t in enumerate(titulos, 1):
        inicial = "NOMBRE PROFESOR: Fulana de Tal" if t == "Datos" else ""
        partes += [_titulo(t), _cuadro(n, inicial), _VACIO, _VACIO, _VACIO]
    cuerpo = "".join(partes) + ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                                '<w:pgMar w:top="383" w:right="1138" w:bottom="750" w:left="850"/></w:sectPr>')
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_NS}><w:body>{cuerpo}</w:body></w:document>'


def docx(titulos=TITULOS):
    """Siempre los mismos bytes para los mismos títulos (fecha fija en el zip), para poder compararlos."""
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
                   '</Types>')
        poner("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                   '</Relationships>')
        poner("word/_rels/document.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>')
        poner("word/document.xml", documento(titulos))
    return buf.getvalue()
