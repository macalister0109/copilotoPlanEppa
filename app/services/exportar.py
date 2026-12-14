"""Exportación de la EPPA en el orden del formato oficial A–M: texto (T32) y Word (T33).

`armar_eppa_a_m` es la única fuente del contenido: la usan el texto de "Copiar EPPA" y el
relleno del Word, así ambos salen siempre en el mismo orden y con lo mismo (spec 6.4).
Cada cuadro es {letra, titulo, parrafos}: un párrafo por línea, como irán en el Word.

El Word oficial tiene 13 cuadros de texto flotantes de alto fijo (noAutofit), cada uno en dos
copias: DrawingML (mc:Choice) y VML (mc:Fallback, para Word antiguo). `rellenar_docx`:
  1. ubica cada cuadro por el título que lo precede, no por posición;
  2. escribe los párrafos en ambas copias, con el formato del primer párrafo del cuadro;
  3. deja los cuadros "en línea con el texto" y quita los párrafos vacíos que les reservaban
     espacio: así un cuadro más alto empuja lo que sigue en vez de taparlo, y salta de página
     entero en vez de quedar cortado al pie;
  4. estima el alto según el largo del texto (nunca menos que el original) y, si no cabe en
     una página, reparte los párrafos en varios cuadros seguidos.
"""
import copy
import hashlib
import io
import math
import os
import re
import unicodedata
import zipfile
from datetime import datetime

from flask import current_app
from lxml import etree

from ..db import consultar, consultar_uno, transaccion
from ..eppa import listas
from ..eppa import modelo as m
from ..eppa import secciones as sec

# Los 13 cuadros del Word oficial, en orden (T33 los ubica por estos títulos).
CUADROS = (
    ("A", "Datos"), ("B", "Título"), ("C", "Duración"), ("D", "Estrategia de enseñanza"),
    ("E", "Descripción"), ("F", "Contenidos Mineduc"), ("G", "Énfasis colegial"),
    ("H", "Meta de aprendizaje"), ("I", "Metas parciales de aprendizaje"), ("J", "Actividades"),
    ("K", "Evaluaciones"), ("L", "Materiales pedagógicos"), ("M", "Anexos pedagógicos"),
)
NIVELES = {1: "Primero Medio", 2: "Segundo Medio", 3: "Tercero Medio", 4: "Cuarto Medio"}
SIN_COMPLETAR = "(sin completar)"


def _lineas(texto):
    """Un párrafo por línea no vacía (lo que el docente escribió con Enter)."""
    return [linea.strip() for linea in (texto or "").splitlines() if linea.strip()]


def _numerados(items):
    """Lista numerada; si un ítem tiene varias líneas, la primera lleva el número."""
    parrafos = []
    for n, texto in enumerate(items, 1):
        lineas = _lineas(texto) or [""]
        parrafos.append(f"{n}. {lineas[0]}".rstrip())
        parrafos.extend(lineas[1:])
    return parrafos


def _con_etiqueta(etiqueta, texto):
    lineas = _lineas(texto)
    return [f"{etiqueta}: {lineas[0]}", *lineas[1:]] if lineas else []


def _chips(valor):
    return ", ".join(sec.lista_json(valor))


def _datos(eppa):
    nombres = ", ".join(d["nombre"] for d in m.docentes(eppa["id"]))  # el responsable primero
    cursos = consultar("SELECT c.nivel, c.letra FROM eppa_curso ec JOIN curso c ON c.id = ec.curso_id "
                       "WHERE ec.eppa_id = %s ORDER BY c.nivel, c.letra", (eppa["id"],))
    niveles = ", ".join(NIVELES.get(n, f"{n}° Medio") for n in sorted({c["nivel"] for c in cursos}))
    return [f"NOMBRE PROFESOR: {nombres}", f"ASIGNATURA: {eppa['asignatura']}",
            f"NIVEL: {niveles}", "CURSO: " + ", ".join(c["letra"] for c in cursos)]


def _oa(eppa):
    filas = consultar(
        "SELECT o.codigo AS oa_codigo, o.texto AS oa_texto, ae.codigo AS ae_codigo, ae.texto AS ae_texto "
        "FROM eppa_oa eo JOIN objetivo o ON o.id = eo.objetivo_id "
        "LEFT JOIN aprendizaje_esperado ae ON ae.id = eo.aprendizaje_esperado_id "
        "WHERE eo.eppa_id = %s ORDER BY o.orden, o.id, ae.orden, ae.id", (eppa["id"],))
    parrafos, ultimo = [], None
    for f in filas:
        if f["oa_codigo"] != ultimo:
            parrafos.append(f"{f['oa_codigo']}: {f['oa_texto']}")
            ultimo = f["oa_codigo"]
        if f["ae_codigo"]:
            parrafos.append(f"Aprendizaje Esperado {f['ae_codigo']}: {f['ae_texto']}")
    return parrafos + _con_etiqueta("Contenidos declarativos", eppa.get("contenido_declarativo"))


def _sello(eppa):
    parrafos = []
    if _chips(eppa.get("enfasis_sel")):
        parrafos.append("Énfasis colegial: " + _chips(eppa.get("enfasis_sel")))
    parrafos += _lineas(eppa.get("enfasis_detalle"))
    if _chips(eppa.get("rasgos_sel")):
        parrafos.append("Estilo marista: " + _chips(eppa.get("rasgos_sel")))
    parrafos += _lineas(eppa.get("sello_marista"))
    return parrafos + _con_etiqueta("Aprendizaje de todos", eppa.get("aprendizaje_de_todos"))


def _metas_actividades_evaluaciones(eppa):
    metas = listas.filas(listas.LISTAS["i"], eppa["id"])
    num_meta = {x["id"]: n for n, x in enumerate(metas, 1)}
    acts = listas.filas(listas.LISTAS["j"], eppa["id"])
    num_act = {x["id"]: n for n, x in enumerate(acts, 1)}
    evals = listas.filas(listas.LISTAS["k"], eppa["id"])

    def actividad(a):
        extra = [f"meta parcial {num_meta[a['meta_parcial_id']]}"] if a["meta_parcial_id"] in num_meta else []
        extra += [f"{a['horas']} h"] if a["horas"] else []
        lineas = _lineas(a["descripcion"]) or [""]
        lineas[0] += f" ({' · '.join(extra)})" if extra else ""
        return "\n".join(lineas)

    def evaluacion(e):
        partes = [listas.PROPOSITOS.get(e["proposito"], e["proposito"] or ""), e["instrumento"] or ""]
        if e["actividad_id"] in num_act:
            partes.append(f"actividad {num_act[e['actividad_id']]}")
        texto = " · ".join(p for p in partes if p)
        return texto + (f": {e['que_evalua']}" if e.get("que_evalua") else "")

    return (_numerados(x["texto"] for x in metas), _numerados(actividad(a) for a in acts),
            _numerados(evaluacion(e) for e in evals))


def armar_eppa_a_m(eppa):
    """Los 13 cuadros del formato oficial con su contenido, en orden A–M."""
    metas, actividades, evaluaciones = _metas_actividades_evaluaciones(eppa)
    horas = eppa.get("duracion_horas")
    contenido = {
        "A": _datos(eppa),
        "B": _lineas(eppa.get("titulo")),
        "C": [f"{horas} horas pedagógicas"] if horas else [],
        "D": ([_chips(eppa.get("estrategias_sel"))] if _chips(eppa.get("estrategias_sel")) else [])
             + _lineas(eppa.get("estrategia")),
        "E": _lineas(eppa.get("descripcion")),
        "F": _oa(eppa),
        "G": _sello(eppa),
        "H": _lineas(eppa.get("meta")) + _con_etiqueta("Tarea auténtica", eppa.get("tarea_autentica")),
        "I": metas, "J": actividades, "K": evaluaciones,
        "L": _lineas(eppa.get("materiales")),
        "M": _lineas(eppa.get("anexos")),
    }
    return [{"letra": letra, "titulo": titulo, "parrafos": contenido[letra]} for letra, titulo in CUADROS]


def encabezado(eppa):
    numero = f"EPPA {eppa['numero']:02d}" if eppa.get("numero") else "EPPA"
    return f"{numero} · {eppa['asignatura']} · {eppa['anio']} · Período {eppa['periodo']}"


def texto_a_m(eppa, cuadros):
    """Texto plano (sin markdown) para pegar en un correo o en otro documento."""
    bloques = [encabezado(eppa)]
    for c in cuadros:
        bloques.append(f"{c['letra']} · {c['titulo']}\n" + ("\n".join(c["parrafos"]) or SIN_COMPLETAR))
    return "\n\n".join(bloques) + "\n"


def nombre_archivo(eppa):
    numero = f"EPPA {eppa['numero']:02d}" if eppa.get("numero") else "EPPA"
    nombre = f"{numero} - {eppa['asignatura']} - Período {eppa['periodo']}.docx"
    return re.sub(r'[\\/:*?"<>|]+', " ", nombre)


# --- Word oficial (T33) ------------------------------------------------------------------

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "v": "urn:schemas-microsoft-com:vml",
}
EMU_POR_PT = 12700
# Un cuadro en línea no se parte entre páginas: más alto que esto (≈ una página A4 útil menos
# el título) se reparte en varios cuadros.
ALTO_MAXIMO = 650 * EMU_POR_PT
_LINEA = 1.3      # alto de línea / tamaño de letra (Calibri con interlineado 1,08, con holgura)
_ANCHO_LETRA = 0.5  # ancho medio de un carácter / tamaño de letra (de más, para no cortar)
_ESPACIO_PARRAFO = 8  # pt después de cada párrafo (docDefaults de la plantilla)
_VML_FLOTANTE = ("position", "z-index", "margin-left", "margin-top", "mso-position-horizontal",
                 "mso-position-horizontal-relative", "mso-position-vertical",
                 "mso-position-vertical-relative", "mso-wrap-distance-left", "mso-wrap-distance-right",
                 "mso-wrap-distance-top", "mso-wrap-distance-bottom")
CLAVE_PLANTILLA = "plantilla_eppa_docx"
CLAVE_NOMBRE_PLANTILLA = "plantilla_eppa_nombre"  # el nombre con que se subió, para mostrarlo


class PlantillaInvalida(Exception):
    """El Word no sirve como plantilla EPPA (el mensaje dice por qué, para mostrarlo tal cual)."""


def _w(tag, pref="w"):
    return f"{{{NS[pref]}}}{tag}"


def normalizar_titulo(texto):
    """'B -  Título' → 'titulo'; 'F. Contenidos Mineduc' → 'contenidos mineduc'."""
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"^[a-m]\s*[-.)]\s*", "", t)


_LETRA_DE_TITULO = {normalizar_titulo(t): letra for letra, t in CUADROS}


def _leer(contenido):
    try:
        zf = zipfile.ZipFile(io.BytesIO(contenido))
        return zf, etree.fromstring(zf.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError):
        raise PlantillaInvalida("El archivo no es un Word (.docx) válido.") from None


def _texto_propio(p):
    """Texto del párrafo sin el de los cuadros que contiene."""
    return "".join(p.xpath("./w:r/w:t/text()", namespaces=NS))


def _cuadros_de(raiz):
    """{letra: párrafo que contiene el cuadro}. El cuadro es el primero tras su título."""
    encontrados, pendiente = {}, None
    for p in raiz.find("w:body", NS).iterchildren(_w("p")):
        letra = _LETRA_DE_TITULO.get(normalizar_titulo(_texto_propio(p)))
        if letra:
            pendiente = letra
        elif pendiente and p.xpath("./w:r/mc:AlternateContent[mc:Choice//wps:txbx]", namespaces=NS):
            encontrados.setdefault(pendiente, p)
            pendiente = None
    faltan = [titulo for letra, titulo in CUADROS if letra not in encontrados]
    if faltan:
        raise PlantillaInvalida("A la plantilla le faltan estos cuadros (o su título encima): "
                                + ", ".join(faltan) + ".")
    return encontrados


def validar_plantilla(contenido):
    """Reclama (PlantillaInvalida) si el Word no tiene los 13 cuadros con sus títulos."""
    _cuadros_de(_leer(contenido)[1])


def _vacio(p):
    """Párrafo que solo reserva espacio: sin texto, cuadros, saltos ni cambio de sección."""
    if "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip():
        return False
    return not p.xpath(".//w:drawing | .//w:pict | .//mc:AlternateContent | .//w:br | .//w:sectPr",
                       namespaces=NS)


def _quitar_espaciadores(p):
    """Quita los párrafos vacíos entre el título y el cuadro, y los de después salvo uno."""
    anterior = p.getprevious()
    while anterior is not None and anterior.tag == _w("p") and _vacio(anterior):
        quitar, anterior = anterior, anterior.getprevious()
        quitar.getparent().remove(quitar)
    siguiente, primero = p.getnext(), True
    while siguiente is not None and siguiente.tag == _w("p") and _vacio(siguiente):
        quitar, siguiente = siguiente, siguiente.getnext()
        if primero:
            primero = False
        else:
            quitar.getparent().remove(quitar)


def _con_titulo(p):
    """El título (ya sin espaciadores en medio) no queda solo al pie de página: va con su cuadro."""
    titulo = p.getprevious()
    if titulo is None or titulo.tag != _w("p"):
        return
    ppr = titulo.find(_w("pPr"))
    if ppr is None:
        ppr = etree.SubElement(titulo, _w("pPr"))  # SubElement reutiliza el prefijo w: del documento
        titulo.insert(0, ppr)
    if ppr.find(_w("keepNext")) is None:
        # En pPr, keepNext va justo después de pStyle (orden del esquema).
        ppr.insert(0 if ppr.find(_w("pStyle")) is None else 1, etree.SubElement(ppr, _w("keepNext")))


def _solo_el_cuadro(p):
    """Quita los espacios sueltos que acompañan al cuadro en su párrafo: en línea, un espacio
    con letra más grande desalinea el borde del cuadro respecto de su texto."""
    for r in p.findall(_w("r")):
        if not r.xpath(".//mc:AlternateContent | .//w:drawing | .//w:pict", namespaces=NS) \
                and not "".join(r.xpath(".//w:t/text()", namespaces=NS)).strip():
            p.remove(r)


def _en_linea(alt):
    """Pasa el cuadro de flotante a "en línea con el texto" (ambas copias)."""
    for ancla in alt.xpath("./mc:Choice//wp:anchor", namespaces=NS):
        padre = ancla.getparent()
        en_linea = etree.SubElement(padre, _w("inline", "wp"), distT="0", distB="0", distL="0", distR="0")
        for tag in ("extent", "effectExtent", "docPr", "cNvGraphicFramePr"):
            hijo = ancla.find(_w(tag, "wp"))
            if hijo is not None:
                en_linea.append(hijo)
        en_linea.append(ancla.find(_w("graphic", "a")))
        padre.remove(ancla)
    for forma in alt.xpath("./mc:Fallback//v:shape", namespaces=NS):
        estilo = [d for d in (forma.get("style") or "").split(";")
                  if d.strip() and d.split(":")[0].strip() not in _VML_FLOTANTE]
        forma.set("style", ";".join(estilo) + ";")
        for hijo in list(forma):
            if etree.QName(hijo).localname in ("wrap", "anchorlock"):
                forma.remove(hijo)


def _poner_alto(alt, alto):
    for el in alt.xpath("./mc:Choice//wp:extent | ./mc:Choice//wps:spPr/a:xfrm/a:ext", namespaces=NS):
        el.set("cy", str(alto))
    for forma in alt.xpath("./mc:Fallback//v:shape", namespaces=NS):
        estilo = [d for d in (forma.get("style") or "").split(";")
                  if d.strip() and d.split(":")[0].strip() != "height"]
        forma.set("style", ";".join(estilo + [f"height:{alto / EMU_POR_PT:.2f}pt"]) + ";")


def _poner_textos(alt, textos, modelo_ppr, modelo_rpr):
    cajas = alt.xpath("./mc:Choice//wps:txbx/w:txbxContent | ./mc:Fallback//v:textbox/w:txbxContent",
                      namespaces=NS)
    for caja in cajas:
        for hijo in list(caja):
            caja.remove(hijo)
        for texto in textos:
            p = etree.SubElement(caja, _w("p"))
            if modelo_ppr is not None:
                p.append(copy.deepcopy(modelo_ppr))
            if texto:
                r = etree.SubElement(p, _w("r"))
                if modelo_rpr is not None:
                    r.append(copy.deepcopy(modelo_rpr))
                t = etree.SubElement(r, _w("t"))
                t.text = texto
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def _modelo(alt):
    """pPr y rPr del primer párrafo del cuadro (el formato que conservamos) y tamaño de letra."""
    primero = alt.xpath("./mc:Choice//wps:txbx/w:txbxContent/w:p", namespaces=NS)
    ppr = primero[0].find(_w("pPr")) if primero else None
    runs = primero[0].xpath("./w:r[w:t]", namespaces=NS) or primero[0].findall(_w("r")) if primero else []
    rpr = runs[0].find(_w("rPr")) if runs else None
    tam = rpr.find(_w("sz")) if rpr is not None else None
    letra = int(tam.get(_w("val"))) / 2 if tam is not None else 11
    return ppr, rpr, letra


def _repartir(textos, alt, letra):
    """[(párrafos, alto EMU)]: uno o más cuadros, cada uno de alto ≤ ALTO_MAXIMO si se puede."""
    ext = alt.xpath("./mc:Choice//wp:extent", namespaces=NS)[0]
    cuerpo = alt.xpath("./mc:Choice//wps:bodyPr", namespaces=NS)
    margen = {k: int(cuerpo[0].get(k, 91440 if k[0] in "lr" else 45720)) if cuerpo else 0
              for k in ("lIns", "rIns", "tIns", "bIns")}
    ancho = (int(ext.get("cx")) - margen["lIns"] - margen["rIns"]) / EMU_POR_PT
    por_linea = max(20, int(ancho / (letra * _ANCHO_LETRA)))
    relleno = (margen["tIns"] + margen["bIns"]) / EMU_POR_PT + 6

    def alto(texto):
        return math.ceil(max(1, len(texto)) / por_linea) * letra * _LINEA + _ESPACIO_PARRAFO

    maximo = ALTO_MAXIMO / EMU_POR_PT - relleno
    grupos, actual, suma = [], [], 0
    for texto in textos or [""]:
        h = alto(texto)
        if actual and suma + h > maximo:
            grupos.append((actual, suma))
            actual, suma = [], 0
        actual.append(texto)
        suma += h
    grupos.append((actual, suma))
    original = int(ext.get("cy"))
    return [(g, max(int((h + relleno) * EMU_POR_PT), original if n == 0 else 0))
            for n, (g, h) in enumerate(grupos)]


def _rellenar_cuadro(p, textos, ids):
    alt = p.xpath("./w:r/mc:AlternateContent[mc:Choice//wps:txbx]", namespaces=NS)[0]
    modelo_ppr, modelo_rpr, letra = _modelo(alt)
    grupos = _repartir(textos, alt, letra)
    _en_linea(alt)
    _quitar_espaciadores(p)
    _solo_el_cuadro(p)
    _con_titulo(p)
    ultimo = p
    for n, (grupo, alto) in enumerate(grupos):
        if n == 0:
            actual = p
        else:
            actual = copy.deepcopy(p)
            ultimo.addnext(actual)
            nuevo = next(ids)
            for doc_pr in actual.xpath(".//wp:docPr", namespaces=NS):
                doc_pr.set("id", str(nuevo))
            for forma in actual.xpath(".//v:shape", namespaces=NS):
                forma.set("id", f"{forma.get('id', 'shape')}_{nuevo}")
                spid = "{urn:schemas-microsoft-com:office:office}spid"
                if forma.get(spid):
                    forma.set(spid, f"_x0000_s{nuevo}")
        a = actual.xpath("./w:r/mc:AlternateContent[mc:Choice//wps:txbx]", namespaces=NS)[0]
        _poner_textos(a, grupo, modelo_ppr, modelo_rpr)
        _poner_alto(a, alto)
        ultimo = actual


def rellenar_docx(plantilla, cuadros):
    """El Word oficial con los 13 cuadros rellenos (bytes). PlantillaInvalida si no sirve."""
    zf, raiz = _leer(plantilla)
    destino = _cuadros_de(raiz)
    usados = [int(i) for i in raiz.xpath("//wp:docPr/@id", namespaces=NS) if i.isdigit()]
    ids = iter(range(max(usados, default=0) + 1, 10 ** 9))
    for c in cuadros:
        _rellenar_cuadro(destino[c["letra"]], c["parrafos"], ids)
    documento = etree.tostring(raiz, xml_declaration=True, encoding="UTF-8", standalone=True)
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for info in zf.infolist():
            z.writestr(info, documento if info.filename == "word/document.xml" else zf.read(info.filename))
    return salida.getvalue()


# --- Plantilla vigente --------------------------------------------------------------------

def instalar_plantilla(contenido, nombre_original="FORMATO EPPA.docx"):
    """Valida y guarda el Word en UPLOAD_DIR/plantillas, y lo deja como vigente. Devuelve su ruta
    relativa. Si no es válido, reclama sin tocar la plantilla vigente."""
    validar_plantilla(contenido)
    nombre = f"plantillas/eppa-{hashlib.sha256(contenido).hexdigest()[:16]}.docx"
    ruta = os.path.join(current_app.config["UPLOAD_DIR"], nombre)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(contenido)
    with transaccion() as cur:
        for clave, valor in ((CLAVE_PLANTILLA, nombre), (CLAVE_NOMBRE_PLANTILLA, nombre_original[:255])):
            cur.execute("INSERT INTO config (clave, valor) VALUES (%s, %s) "
                        "ON DUPLICATE KEY UPDATE valor = VALUES(valor)", (clave, valor))
    return nombre


def _ruta_plantilla():
    fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (CLAVE_PLANTILLA,))
    if not fila:
        return None
    ruta = os.path.join(current_app.config["UPLOAD_DIR"], fila["valor"])
    return ruta if os.path.isfile(ruta) else None


def hay_plantilla():
    return _ruta_plantilla() is not None


def datos_plantilla():
    """{'nombre', 'ruta', 'subida_en'} de la plantilla vigente, o None si no hay."""
    ruta = _ruta_plantilla()
    if ruta is None:
        return None
    fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (CLAVE_NOMBRE_PLANTILLA,))
    return {"nombre": fila["valor"] if fila else os.path.basename(ruta), "ruta": ruta,
            "subida_en": datetime.fromtimestamp(os.path.getmtime(ruta))}


def plantilla_actual():
    """Los bytes del Word vigente, o None si no hay."""
    ruta = _ruta_plantilla()
    if ruta is None:
        return None
    with open(ruta, "rb") as f:
        return f.read()
