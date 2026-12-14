"""Archivos .docx mínimos generados en memoria (no se versiona material del colegio)."""
import zipfile
from xml.sax.saxutils import escape

_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
       'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"')


def _p(texto):
    return f"<w:p><w:r><w:t xml:space=\"preserve\">{escape(texto)}</w:t></w:r></w:p>"


def crear_docx(ruta, parrafos, con_respaldo=False):
    """Escribe un .docx con un párrafo por texto.

    `con_respaldo=True` imita los cuadros de texto de Word: el contenido va dos veces,
    en `mc:Choice` y en `mc:Fallback`, y solo debe leerse una.
    """
    cuerpo = "".join(_p(t) for t in parrafos)
    if con_respaldo:
        cuerpo = (f"<w:p><w:r><mc:AlternateContent><mc:Choice Requires=\"wps\">{cuerpo}"
                  f"</mc:Choice><mc:Fallback>{cuerpo}</mc:Fallback></mc:AlternateContent>"
                  f"</w:r></w:p>")
    xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document {_NS}><w:body>{cuerpo}</w:body></w:document>'
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("word/document.xml", xml)
    return ruta
