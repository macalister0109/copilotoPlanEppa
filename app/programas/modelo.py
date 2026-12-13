"""Programas de estudio: validación del formulario, lectura del PDF y registro (T14).

El PDF se guarda en UPLOAD_DIR con nombre `<sha256>.pdf`: el mismo archivo siempre
tiene el mismo nombre, y `programa.pdf_sha256` (único) detecta los duplicados.
"""
import hashlib
import io
import os
import tempfile
from datetime import date

from flask import current_app
from pypdf import PdfReader

from ..admin.modelo_catalogos import TIPOS, entero
from ..db import consultar, consultar_uno, ejecutar


class PdfInvalido(Exception):
    pass


def listar_programas():
    return consultar(
        "SELECT p.id, p.titulo, p.tipo, p.version, p.anio_vigencia_desde, p.vigente, "
        "p.pdf_paginas, p.creado_en, e.nombre AS especialidad, "
        "COUNT(t.id) AS tramos, COALESCE(SUM(t.estado = 'aprobado'), 0) AS aprobados "
        "FROM programa p JOIN especialidad e ON e.id = p.especialidad_id "
        "LEFT JOIN programa_tramo t ON t.programa_id = p.id "
        "GROUP BY p.id ORDER BY p.vigente DESC, p.creado_en DESC, p.id DESC"
    )


def buscar_por_hash(sha):
    return consultar_uno("SELECT id, titulo FROM programa WHERE pdf_sha256 = %s", (sha,))


def validar(form):
    """Devuelve (datos_limpios, errores) de los campos de texto del formulario."""
    datos = {
        "titulo": " ".join((form.get("titulo") or "").split()),
        "tipo": form.get("tipo") or "",
        "especialidad_id": entero(form.get("especialidad_id"), 1, 2**31),
        "version": " ".join((form.get("version") or "").split()),
        "anio_vigencia_desde": (form.get("anio_vigencia_desde") or "").strip(),
    }
    errores = []
    if not datos["titulo"]:
        errores.append("Escribe el título del programa.")
    elif len(datos["titulo"]) > 200:
        errores.append("El título puede tener hasta 200 caracteres.")
    if datos["tipo"] not in TIPOS:
        errores.append("Elige el tipo: EMTP o FG.")
    if datos["especialidad_id"] is None or not consultar_uno(
        "SELECT id FROM especialidad WHERE id = %s", (datos["especialidad_id"],)
    ):
        errores.append("Elige la especialidad.")
    if not datos["version"]:
        errores.append("Escribe la versión (por ejemplo, 'Decreto 954/2015' o '2019').")
    elif len(datos["version"]) > 60:
        errores.append("La versión puede tener hasta 60 caracteres.")
    anio = entero(datos["anio_vigencia_desde"], 1990, date.today().year + 5)
    if anio is None:
        errores.append("Revisa el año de vigencia (desde 1990).")
    else:
        datos["anio_vigencia_desde"] = anio
    return datos, errores


def contar_paginas(contenido):
    """Número de páginas del PDF; PdfInvalido si no se puede leer."""
    if not contenido.startswith(b"%PDF-"):
        raise PdfInvalido("El archivo no es un PDF válido.")
    try:
        lector = PdfReader(io.BytesIO(contenido))
        if lector.is_encrypted and not lector.decrypt(""):
            raise PdfInvalido("El PDF está protegido con contraseña: sube una copia sin clave.")
        paginas = len(lector.pages)
    except PdfInvalido:
        raise
    except Exception as exc:  # pypdf lanza varios tipos según el daño del archivo
        raise PdfInvalido("El archivo no es un PDF válido o está dañado.") from exc
    if paginas == 0:
        raise PdfInvalido("El archivo no es un PDF válido: no tiene páginas.")
    return paginas


def guardar_archivo(contenido, sha):
    """Escribe el PDF de forma atómica como <sha>.pdf y devuelve ese nombre."""
    carpeta = current_app.config["UPLOAD_DIR"]
    os.makedirs(carpeta, exist_ok=True)
    nombre = f"{sha}.pdf"
    destino = os.path.join(carpeta, nombre)
    if not os.path.exists(destino):
        fd, temporal = tempfile.mkstemp(dir=carpeta, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(contenido)
            os.replace(temporal, destino)
        except BaseException:
            if os.path.exists(temporal):
                os.remove(temporal)
            raise
    return nombre


def sha256(contenido):
    return hashlib.sha256(contenido).hexdigest()


def crear(datos, ruta, sha, paginas, usuario_id):
    return ejecutar(
        "INSERT INTO programa (titulo, tipo, especialidad_id, version, anio_vigencia_desde, "
        "pdf_ruta, pdf_sha256, pdf_paginas, subido_por) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (datos["titulo"], datos["tipo"], datos["especialidad_id"], datos["version"],
         datos["anio_vigencia_desde"], ruta, sha, paginas, usuario_id),
    )
