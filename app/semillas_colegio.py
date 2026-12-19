"""Carga del contenido del colegio que no se versiona (T12b).

El repo es público: el autochequeo y las EPPA de ejemplo viven en `documentos/` (fuera de
git) y se cargan en la BD con:

    flask cargar-semillas <carpeta>

- `AUTOCHEQUEO EPPA_<año>.docx` → `rubrica_item` (versión = año; desactiva las anteriores).
- `EPPA 03 - PBD.docx` y `EPPA 03 - SO.docx` → `ejemplo_eppa`, una fila por sección.
  La sección A (Datos) no se carga: trae el nombre del docente y no aporta al estilo.
- `FORMATO EPPA-<año>.docx` → plantilla del Word que se descarga (T33), en UPLOAD_DIR/plantillas.
- `FORMATO PLAN ANUAL-<año>.docx` → plantilla del plan anual en Word (W06a), igual. No los llenos («… 3ro.docx»).
- `GLOSARIO*.txt` → definiciones de `glosario_termino` (textos del modelo marista). Un bloque por término,
  separados por una línea en blanco: la primera línea es el término, con `[d,h,j]` opcional (slugs de las
  secciones), y las siguientes, la definición. Un término que ya existe conserva su nombre y su orden (y sus
  secciones, si no trae corchetes); uno nuevo se agrega con orden 0. Un término sin definición se omite.

Es idempotente: volver a ejecutarlo reemplaza lo cargado por este comando y nada más.
"""
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import click
from flask.cli import with_appcontext

from .db import transaccion

EJEMPLOS = ("EPPA 03 - PBD.docx", "EPPA 03 - SO.docx")  # tipo EMTP (spec, T12)
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"

# Encabezados de sección de una EPPA (normalizados, sin "B -" ni tildes) → letra.
SECCIONES_EPPA = {
    "datos": "A", "titulo": "B", "duracion": "C", "estrategia de ensenanza": "D",
    "descripcion": "E", "contenidos mineduc": "F", "enfasis colegial": "G",
    "meta de aprendizaje": "H", "metas parciales de aprendizaje": "I",
    "metas parciales": "I", "actividades": "J", "evaluaciones": "K",
    "materiales pedagogicos": "L", "anexos pedagogicos": "M",
}
NO_SE_CARGAN = {"A"}


def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


# --- Lectura del .docx ----------------------------------------------------------------

def leer_parrafos(ruta):
    """Párrafos con texto del documento, sin la copia de respaldo de los cuadros de texto."""
    with zipfile.ZipFile(ruta) as z:
        raiz = ET.fromstring(z.read("word/document.xml"))
    padres = {hijo: padre for padre in raiz.iter() for hijo in padre}
    for respaldo in list(raiz.iter(_MC_FALLBACK)):
        padres[respaldo].remove(respaldo)
    parrafos = []
    for p in raiz.iter(f"{_W}p"):
        # Un párrafo que contiene otros (cuadro de texto) se lee a través de sus hijos.
        if any(True for _ in p.iter(f"{_W}txbxContent")) or p.find(f".//{_W}p") is not None:
            continue
        texto = "".join(t.text or "" for t in p.iter(f"{_W}t")).strip()
        if texto:
            parrafos.append(texto)
    return parrafos


# --- Autochequeo -----------------------------------------------------------------------

_ENCABEZADO = re.compile(r"^([A-N])\s*[.\-]+\s*-?\s*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ .]*):")
_SUBCODIGO = re.compile(r"^([A-N])\.?(\d)\s*\.?\s*-?\s*")
_PUNTOS = re.compile(r"\(\s*(\d+(?:[.,]\d)?)\s*pts?\s*\)", re.I)


def leer_autochequeo(ruta):
    """Ítems del autochequeo: [{'seccion': 'H1', 'descripcion': ..., 'puntaje': 5}, ...]."""
    items, letra, seccion, partes = [], None, None, []
    for linea in leer_parrafos(ruta):
        if linea.startswith("TOTAL") or "TOTAL" in linea.split():
            break
        m = _ENCABEZADO.match(linea)
        if m:
            letra, seccion, partes = m.group(1), m.group(1), []
            continue
        if letra is None:
            continue  # cabecera del formulario
        sub = _SUBCODIGO.match(linea)
        if sub and not partes:
            if sub.group(1) == letra:  # "H1." bajo J es un error del original: se ignora
                seccion = f"{letra}{sub.group(2)}"
            linea = linea[sub.end():]
        partes.append(linea)
        puntos = _PUNTOS.search(linea)
        if puntos:
            texto = _PUNTOS.sub("", " ".join(partes))
            puntaje = float(puntos.group(1).replace(",", "."))
            items.append({"seccion": seccion, "descripcion": " ".join(texto.split()),
                          "puntaje": int(puntaje) if puntaje.is_integer() else puntaje})
            partes, seccion = [], letra
    return items


# --- EPPA de ejemplo --------------------------------------------------------------------

def _seccion_de(linea):
    clave = _normalizar(re.sub(r"^[A-Ma-m]\s*[.\-]+\s*", "", linea))
    return SECCIONES_EPPA.get(clave)


def leer_eppa(ruta):
    """{letra: texto} de una EPPA, sin la sección A ni las secciones vacías."""
    secciones, actual = {}, None
    for linea in leer_parrafos(ruta):
        letra = _seccion_de(linea)
        if letra:
            actual = letra
            continue
        if actual and actual not in NO_SE_CARGAN:
            secciones.setdefault(actual, []).append(linea)
    return {letra: "\n".join(lineas) for letra, lineas in secciones.items() if lineas}


# --- Glosario ------------------------------------------------------------------------------

_TERMINO = re.compile(r"^(.+?)\s*(?:\[([^\]]*)\])?$")


def leer_glosario(ruta):
    """[{'termino', 'secciones' (lista o None), 'definicion'}, ...] de un GLOSARIO*.txt."""
    from .eppa.secciones import POR_SLUG
    terminos = []
    for bloque in re.split(r"\n\s*\n", Path(ruta).read_text(encoding="utf-8-sig").strip()):
        lineas = [l.strip() for l in bloque.splitlines() if l.strip()]
        if len(lineas) < 2:
            continue  # término sin definición
        m = _TERMINO.match(lineas[0])
        secciones = None
        if m.group(2) is not None:
            secciones = [x.strip() for x in m.group(2).split(",") if x.strip()]
            malas = [x for x in secciones if x not in POR_SLUG]
            if malas:
                raise ValueError(f"Glosario, «{m.group(1)}»: secciones desconocidas {', '.join(malas)}")
        terminos.append({"termino": m.group(1), "secciones": secciones, "definicion": "\n".join(lineas[1:])})
    return terminos


# --- Carga en la BD ----------------------------------------------------------------------

def _buscar(carpeta, patron):
    return sorted(Path(carpeta).rglob(patron))


def cargar(carpeta):
    """Carga lo que encuentre en `carpeta`. Devuelve líneas de resumen (vacía si no halló nada)."""
    resumen = []
    for ruta in _buscar(carpeta, "AUTOCHEQUEO*EPPA*.docx")[-1:]:  # el más reciente por nombre
        anio = re.search(r"(20\d\d)", ruta.stem)
        version = int(anio.group(1)) if anio else 1
        items = leer_autochequeo(ruta)
        with transaccion() as cur:
            cur.execute("DELETE FROM rubrica_item WHERE version = %s", (version,))
            cur.execute("UPDATE rubrica_item SET activa = FALSE WHERE version <> %s", (version,))
            for i in items:
                cur.execute(
                    "INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max, activa) "
                    "VALUES (%s, %s, %s, %s, TRUE)",
                    (version, i["seccion"], i["descripcion"], i["puntaje"]))
        total = sum(i["puntaje"] for i in items)
        resumen.append(f"Autochequeo {version}: {len(items)} ítems ({total:g} pts)")

    for nombre in EJEMPLOS:
        for ruta in _buscar(carpeta, nombre)[:1]:
            fuente = ruta.stem
            secciones = leer_eppa(ruta)
            with transaccion() as cur:
                cur.execute("DELETE FROM ejemplo_eppa WHERE fuente = %s", (fuente,))
                for letra, texto in sorted(secciones.items()):
                    cur.execute(
                        "INSERT INTO ejemplo_eppa (tipo, seccion, texto, fuente) "
                        "VALUES ('EMTP', %s, %s, %s)", (letra, texto, fuente))
            resumen.append(f"{fuente}: {len(secciones)} secciones ({', '.join(sorted(secciones))})")

    for ruta in _buscar(carpeta, "FORMATO EPPA*.docx")[-1:]:  # el Word oficial vacío (T33)
        from .services.exportar import instalar_plantilla
        instalar_plantilla(ruta.read_bytes(), ruta.name)
        resumen.append(f"Plantilla EPPA: {ruta.name}")

    # W06a: solo el formato vacío («FORMATO PLAN ANUAL-2026.docx»), no los llenos de la misma carpeta
    # («FORMATO PLAN ANUAL-2026 3ro.docx»). Si hay varios años, el más reciente.
    from .services import plan_anual_word as paw
    for ruta in sorted(r for r in _buscar(carpeta, "FORMATO PLAN ANUAL-*.docx")
                       if paw.ARCHIVO_SEMILLA.match(r.name))[-1:]:
        paw.PLANTILLA.instalar(ruta.read_bytes(), ruta.name)
        resumen.append(f"Plantilla plan anual: {ruta.name}")

    for ruta in _buscar(carpeta, "GLOSARIO*.txt")[-1:]:
        terminos, nuevos = leer_glosario(ruta), 0
        with transaccion() as cur:
            for t in terminos:
                cur.execute("SELECT id FROM glosario_termino WHERE termino = %s", (t["termino"],))
                fila = cur.fetchone()
                secciones = ",".join(t["secciones"]) if t["secciones"] is not None else None
                if fila:
                    cur.execute("UPDATE glosario_termino SET definicion = %s, secciones = COALESCE(%s, secciones) "
                                "WHERE id = %s", (t["definicion"], secciones, fila["id"]))
                else:
                    nuevos += 1
                    cur.execute("INSERT INTO glosario_termino (termino, definicion, secciones, orden) "
                                "VALUES (%s, %s, %s, 0)", (t["termino"], t["definicion"], secciones or ""))
        resumen.append(f"Glosario: {len(terminos)} definiciones ({nuevos} término{'' if nuevos == 1 else 's'} "
                       f"nuevo{'' if nuevos == 1 else 's'})")
    return resumen


@click.command("cargar-semillas")
@click.argument("carpeta", type=click.Path(exists=True, file_okay=False))
@with_appcontext
def comando_cargar_semillas(carpeta):
    """Carga el autochequeo, las EPPA de ejemplo, el Word oficial y el glosario desde CARPETA (fuera del repo)."""
    try:
        resumen = cargar(carpeta)
    except ValueError as e:
        raise click.ClickException(str(e))
    if not resumen:
        raise click.ClickException(
            f"No encontré el autochequeo ni las EPPA de ejemplo en {carpeta}.")
    for linea in resumen:
        click.echo(linea)
