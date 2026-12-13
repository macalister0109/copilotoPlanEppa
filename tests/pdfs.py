"""PDFs de prueba generados en memoria (no se versionan archivos binarios)."""
import io

from pypdf import PdfWriter


def pdf_de(paginas=3, marca=""):
    """PDF con `paginas` hojas en blanco; `marca` cambia el contenido (y el hash)."""
    w = PdfWriter()
    for _ in range(paginas):
        w.add_blank_page(width=595, height=842)
    if marca:
        w.add_metadata({"/Title": marca})
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def pdf_con_texto(textos):
    """PDF con una página por cada texto (solo ASCII, sin paréntesis ni barras invertidas)."""
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        None,  # /Pages: se completa al final con los hijos
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    hijos = []
    for texto in textos:
        flujo = f"BT /F1 12 Tf 72 720 Td ({texto}) Tj ET".encode("ascii")
        objetos.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(flujo), flujo))
        contenido = len(objetos)
        objetos.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % contenido
        )
        hijos.append(len(objetos))
    kids = b" ".join(b"%d 0 R" % n for n in hijos)
    objetos[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(hijos))

    salida = bytearray(b"%PDF-1.4\n")
    posiciones = []
    for n, cuerpo in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n%s\nendobj\n" % (n, cuerpo)
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for p in posiciones:
        salida += b"%010d 00000 n \n" % p
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objetos) + 1, xref)
    return bytes(salida)
