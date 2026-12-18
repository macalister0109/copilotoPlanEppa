"""Plan anual en Word con la plantilla del colegio (W06).

La plantilla (FORMATO PLAN ANUAL-<año>.docx) no está en el repo: la sube el admin (W06a) o la instala
`flask cargar-semillas`. Cada lugar se ubica por su texto, no por su posición (como en exportar.py):
- el título: el párrafo que empieza con «PLAN ANUAL» (se le cambia el año);
- el bloque modelo: desde el párrafo «Datos» hasta la tabla de «NIVEL | PERÍODO 1…», con el cuadro de texto
  de «NOMBRE PROFESOR:» y «ASIGNATURA:» y el párrafo «DISTRIBUCIÓN de los OA»;
- en la tabla: la fila «COMPETENCIAS» y la de nivel (la primera después del encabezado).
"""
import copy
import io
import re
import unicodedata
import zipfile

from lxml import etree

from . import plantillas

# Los mismos de exportar.py (no se importan de ahí: exportar → eppa → planes → este módulo sería un ciclo).
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "v": "urn:schemas-microsoft-com:vml",
}


def _w(tag, pref="w"):
    return f"{{{NS[pref]}}}{tag}"

CLAVE_PLANTILLA = "plantilla_plan_anual_docx"
CLAVE_NOMBRE_PLANTILLA = "plantilla_plan_anual_nombre"
ARCHIVO_SEMILLA = re.compile(r"^FORMATO PLAN ANUAL-(20\d\d)\.docx$")  # el vacío; no los llenos «… 3ro.docx»

MARCAS = {
    "titulo": "el título «PLAN ANUAL»",
    "datos": "el párrafo «Datos»",
    "cuadro": "el cuadro de texto con «NOMBRE PROFESOR:» y «ASIGNATURA:»",
    "distribucion": "el párrafo «DISTRIBUCIÓN de los OA»",
    "tabla": "la tabla con «NIVEL» y «PERÍODO 1»",
    "competencias": "la fila «COMPETENCIAS» de la tabla",
}


class PlantillaInvalida(Exception):
    """El Word no sirve como plantilla del plan anual (el mensaje dice por qué, para mostrarlo tal cual)."""


def normalizar(texto):
    """'DISTRIBUCIÓN  de los OA' → 'distribucion de los oa'."""
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", t).strip()


def _texto(el):
    return "".join(el.xpath(".//w:t/text()", namespaces=NS))


def _texto_propio(p):
    """Texto del párrafo sin el de los cuadros que contiene."""
    return "".join(p.xpath("./w:r/w:t/text()", namespaces=NS))


def _leer(contenido):
    try:
        zf = zipfile.ZipFile(io.BytesIO(contenido))
        return zf, etree.fromstring(zf.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError):
        raise PlantillaInvalida("El archivo no es un Word (.docx) válido.") from None


def _celdas(fila):
    return fila.findall(_w("tc"))


def ubicar(raiz):
    """{marca: elemento} de la plantilla: titulo, datos, cuadro (mc:AlternateContent), distribucion, tabla,
    encabezado, nivel y competencias (filas). Lanza PlantillaInvalida con todo lo que falte."""
    cuerpo = raiz.find("w:body", NS)
    u = {}
    for el in cuerpo:
        if el.tag == _w("p"):
            texto = normalizar(_texto_propio(el))
            if texto.startswith("plan anual"):
                u.setdefault("titulo", el)
            elif texto == "datos":
                u.setdefault("datos", el)
            elif texto.startswith("distribucion de los oa"):
                u.setdefault("distribucion", el)
            for alt in el.xpath("./w:r/mc:AlternateContent[mc:Choice//wps:txbx]", namespaces=NS):
                caja = normalizar(_texto(alt.find("mc:Choice", NS)))
                if "nombre profesor" in caja and "asignatura" in caja:
                    u.setdefault("cuadro", alt)
        elif el.tag == _w("tbl") and "tabla" not in u:
            filas = el.findall(_w("tr"))
            encabezado = normalizar(_texto(filas[0])) if filas else ""
            if "nivel" in encabezado and "periodo 1" in encabezado:
                u.update(tabla=el, encabezado=filas[0])
                for fila in filas[1:]:
                    celdas = _celdas(fila)
                    if celdas and normalizar(_texto(celdas[0])).startswith("competencias"):
                        u.setdefault("competencias", fila)
                    elif "competencias" not in u:
                        u.setdefault("nivel", fila)
    faltan = [descripcion for marca, descripcion in MARCAS.items() if marca not in u]
    if "tabla" in u and "nivel" not in u:
        faltan.append("una fila vacía entre el encabezado y «COMPETENCIAS»")
    if "tabla" not in u and MARCAS["competencias"] in faltan:
        faltan.remove(MARCAS["competencias"])  # sin tabla, basta con decir que falta la tabla
    if faltan:
        raise PlantillaInvalida("A la plantilla del plan anual le falta: " + "; ".join(faltan) + ".")
    return u


def validar_plantilla(contenido):
    """Reclama (PlantillaInvalida) si el Word no tiene las marcas de la plantilla del plan anual."""
    ubicar(_leer(contenido)[1])


PLANTILLA = plantillas.Plantilla(CLAVE_PLANTILLA, CLAVE_NOMBRE_PLANTILLA, "plan-anual", validar_plantilla,
                                 "FORMATO PLAN ANUAL.docx")


# --- Relleno (W06b) -------------------------------------------------------------------------------

MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
NIVELES = {1: "Primero Medio", 2: "Segundo Medio", 3: "Tercero Medio", 4: "Cuarto Medio"}
PERIODOS = 4
_NO_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def unir(periodos):
    """[(texto, períodos que abarca)]: los períodos consecutivos con el mismo texto (no vacío) van en una celda."""
    segmentos = []
    for texto in periodos:
        if texto and segmentos and segmentos[-1][0] == texto:
            segmentos[-1] = (texto, segmentos[-1][1] + 1)
        else:
            segmentos.append((texto, 1))
    return segmentos


def filas_de_plan(grilla, marcadas, nivel):
    """Las filas de la tabla de un plan. `grilla`: planes.modelo.filas(plan); `marcadas`: {(período, oa, ae o 0)}.
    - Con AE (módulos TP): por cada OA trabajado, una fila de nivel con el OA en los períodos que lo trabajan y una
      de competencias con los AE de cada período.
    - Sin AE (FG y Orientación): una sola fila de nivel con los OA de cada período.
    Cada fila: {tipo: nivel|competencias, primera: texto de la primera celda (None: el de la plantilla), periodos}."""
    def oa_texto(oa):
        return f"{oa['codigo']}: {oa['texto']}"

    filas = []
    if any(f["aes"] for f in grilla):
        for f in grilla:
            oa = f["oa"]
            if f["aes"]:
                por_periodo = [[ae["texto"] for ae in f["aes"] if (p, oa["id"], ae["id"]) in marcadas]
                               for p in range(1, PERIODOS + 1)]
            else:
                por_periodo = [[] if (p, oa["id"], 0) not in marcadas else [""] for p in range(1, PERIODOS + 1)]
            if not any(por_periodo):
                continue
            filas.append({"tipo": "nivel", "primera": nivel,
                          "periodos": [oa_texto(oa) if x else "" for x in por_periodo]})
            if f["aes"]:
                filas.append({"tipo": "competencias", "primera": None,
                              "periodos": ["\n".join(x) for x in por_periodo]})
    else:
        periodos = ["\n".join(oa_texto(f["oa"]) for f in grilla if (p, f["oa"]["id"], 0) in marcadas)
                    for p in range(1, PERIODOS + 1)]
        filas.append({"tipo": "nivel", "primera": nivel, "periodos": periodos})
    return filas or [{"tipo": "nivel", "primera": nivel, "periodos": [""] * PERIODOS}]


def _limpiar(texto):
    return _NO_XML.sub("", str(texto or ""))


def _poner_texto(contenedor, lineas, modelo_p=None):
    """Reemplaza los párrafos de una celda (o del contenido de un cuadro) por uno por línea, con el formato del
    primer párrafo y de su primer run."""
    parrafos = contenedor.findall(_w("p"))
    modelo_p = modelo_p if modelo_p is not None else (parrafos[0] if parrafos else None)
    ppr = modelo_p.find(_w("pPr")) if modelo_p is not None else None
    rpr = modelo_p.find(f"{_w('r')}/{_w('rPr')}") if modelo_p is not None else None
    for p in parrafos:
        contenedor.remove(p)
    for linea in lineas or [""]:
        p = etree.SubElement(contenedor, _w("p"))
        if ppr is not None:
            p.append(copy.deepcopy(ppr))
        if linea:
            r = etree.SubElement(p, _w("r"))
            if rpr is not None:
                r.append(copy.deepcopy(rpr))
            t = etree.SubElement(r, _w("t"))
            t.text = _limpiar(linea)
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def _anotar(caja, etiqueta, valor):
    """Escribe `valor` después de la etiqueta («NOMBRE PROFESOR:») en su párrafo del cuadro, con su formato."""
    for p in caja.findall(_w("p")):
        if normalizar(_texto(p)).startswith(etiqueta):
            runs = p.findall(_w("r"))
            r = etree.SubElement(p, _w("r"))
            rpr = runs[-1].find(_w("rPr")) if runs else None
            if rpr is not None:
                r.append(copy.deepcopy(rpr))
            t = etree.SubElement(r, _w("t"))
            t.text = " " + _limpiar(valor)
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            return


def _llenar_cuadro(alt, profesor, asignatura):
    """El dato va en ambas copias del cuadro: DrawingML (mc:Choice) y VML (mc:Fallback)."""
    for caja in alt.xpath(".//w:txbxContent", namespaces=NS):
        _anotar(caja, "nombre profesor", profesor)
        _anotar(caja, "asignatura", asignatura)


def _anchos(tabla):
    return [int(x) for x in tabla.xpath("./w:tblGrid/w:gridCol/@w:w", namespaces=NS)]


def _sin_alto_fijo(fila):
    for alto in fila.xpath("./w:trPr/w:trHeight", namespaces=NS):
        alto.attrib.pop(_w("hRule"), None)  # sin hRule, el alto es un mínimo: la fila crece con el texto


def _fila(modelo, anchos, primera, periodos):
    """Una fila nueva copiada de `modelo`: su primera celda (con `primera`, o tal cual si es None) y una celda por
    tramo de períodos iguales, unidas con gridSpan."""
    fila = copy.deepcopy(modelo)
    _sin_alto_fijo(fila)
    celdas = fila.findall(_w("tc"))
    if primera is not None:
        _poner_texto(celdas[0], [primera])
    molde = celdas[1] if len(celdas) > 1 else celdas[0]
    for c in celdas[1:]:
        fila.remove(c)
    columna = 1
    for texto, span in unir(periodos):
        celda = copy.deepcopy(molde)
        tcpr = celda.find(_w("tcPr"))
        if tcpr is None:
            tcpr = etree.Element(_w("tcPr"))
            celda.insert(0, tcpr)
        for viejo in tcpr.findall(_w("gridSpan")):
            tcpr.remove(viejo)
        ancho = sum(anchos[columna:columna + span]) if anchos else None
        tcw = tcpr.find(_w("tcW"))
        if tcw is not None and ancho:
            tcw.set(_w("w"), str(ancho))
            tcw.set(_w("type"), "dxa")
        if span > 1:  # gridSpan va justo después de tcW (orden del esquema)
            nuevo = etree.Element(_w("gridSpan"))
            nuevo.set(_w("val"), str(span))
            tcpr.insert(list(tcpr).index(tcw) + 1 if tcw is not None else 0, nuevo)
        _poner_texto(celda, texto.split("\n") if texto else [])
        fila.append(celda)
        columna += span
    return fila


def _llenar_tabla(tabla, encabezado, modelo_nivel, modelo_comp, filas):
    anchos = _anchos(tabla)
    for tr in tabla.findall(_w("tr")):
        if tr is not encabezado:
            tabla.remove(tr)
    for f in filas:
        modelo = modelo_comp if f["tipo"] == "competencias" else modelo_nivel
        tabla.append(_fila(modelo, anchos, f["primera"], f["periodos"]))


def _salto_de_pagina():
    p = etree.Element(_w("p"))
    r = etree.SubElement(p, _w("r"))
    etree.SubElement(r, _w("br")).set(_w("type"), "page")
    return p


def _poner_anio(titulo, anio):
    textos = titulo.xpath("./w:r/w:t", namespaces=NS)
    for t in textos:
        if re.search(r"20\d\d", t.text or ""):
            t.text = re.sub(r"20\d\d", str(anio), t.text)
            return
    if textos:
        textos[-1].text = (textos[-1].text or "").rstrip() + f" {anio}"


def armar(contenido, anio, bloques):
    """El Word (bytes) con un bloque «Datos … tabla» por plan, separados por un salto de página.
    `bloques`: [{profesor, asignatura, filas}] (filas de `filas_de_plan`). PlantillaInvalida si no sirve."""
    zf, raiz = _leer(contenido)
    u = ubicar(raiz)
    _poner_anio(u["titulo"], anio)
    cuerpo = raiz.find("w:body", NS)
    hijos = list(cuerpo)
    desde, hasta = hijos.index(u["datos"]), hijos.index(u["tabla"])
    if desde > hasta:
        raise PlantillaInvalida("En la plantilla del plan anual, el párrafo «Datos» debe ir antes de la tabla.")
    modelo = hijos[desde:hasta + 1]
    i_cuadro = next(i for i, el in enumerate(modelo) if u["cuadro"] in el.iter())
    filas_tabla = u["tabla"].findall(_w("tr"))
    i_enc, i_niv, i_comp = (filas_tabla.index(u[k]) for k in ("encabezado", "nivel", "competencias"))
    usados = [int(i) for i in raiz.xpath("//wp:docPr/@id", namespaces=NS) if i.isdigit()]
    ids = iter(range(max(usados, default=0) + 1, 10 ** 9))
    nuevos = []
    for n, b in enumerate(bloques):
        copia = [copy.deepcopy(el) for el in modelo]
        if n:
            nuevos.append(_salto_de_pagina())
            for el in copia:
                for doc_pr in el.xpath(".//wp:docPr", namespaces=NS):
                    doc_pr.set("id", str(next(ids)))
                for forma in el.xpath(".//v:shape", namespaces=NS):
                    forma.set("id", f"{forma.get('id', 'forma')}_{n}")
                    forma.attrib.pop("{urn:schemas-microsoft-com:office:office}spid", None)
        alt = copia[i_cuadro].xpath(".//mc:AlternateContent[mc:Choice//wps:txbx]", namespaces=NS)
        alt = next(a for a in alt if "nombre profesor" in normalizar(_texto(a.find("mc:Choice", NS))))
        _llenar_cuadro(alt, b["profesor"], b["asignatura"])
        tabla = copia[-1]
        filas = tabla.findall(_w("tr"))
        _llenar_tabla(tabla, filas[i_enc], filas[i_niv], filas[i_comp], b["filas"])
        nuevos += copia
    for el in modelo:
        cuerpo.remove(el)
    for k, el in enumerate(nuevos):
        cuerpo.insert(desde + k, el)
    documento = etree.tostring(raiz, xml_declaration=True, encoding="UTF-8", standalone=True)
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for info in zf.infolist():
            z.writestr(info, documento if info.filename == "word/document.xml" else zf.read(info.filename))
    return salida.getvalue()
