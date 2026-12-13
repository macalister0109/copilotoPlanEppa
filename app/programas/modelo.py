"""Programas de estudio: validación del formulario, lectura del PDF y registro (T14).

El PDF se guarda en UPLOAD_DIR con nombre `<sha256>.pdf`: el mismo archivo siempre
tiene el mismo nombre, y `programa.pdf_sha256` (único) detecta los duplicados.
"""
import hashlib
import io
import json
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


# --- Detalle y tramos (T15) -------------------------------------------------------

MAX_PAGINAS_TRAMO = 25  # cabe en un mensaje de Claude (decisión 8 de la spec)


def obtener_programa(programa_id):
    return consultar_uno(
        "SELECT p.*, e.nombre AS especialidad FROM programa p "
        "JOIN especialidad e ON e.id = p.especialidad_id WHERE p.id = %s", (programa_id,)
    )


def ruta_pdf(programa):
    return os.path.join(current_app.config["UPLOAD_DIR"], programa["pdf_ruta"])


def texto_paginas(programa, desde, hasta=None):
    """Texto de las páginas desde..hasta (1-based, inclusive); None si falta el archivo."""
    ruta = ruta_pdf(programa)
    if not os.path.exists(ruta):
        return None
    lector = PdfReader(ruta)
    return "\n".join(
        lector.pages[n - 1].extract_text() or "" for n in range(desde, (hasta or desde) + 1)
    )


def textos_por_pagina(programa, desde, hasta):
    """[(n, texto), ...] de las páginas desde..hasta abriendo el PDF una vez; None si falta."""
    ruta = ruta_pdf(programa)
    if not os.path.exists(ruta):
        return None
    lector = PdfReader(ruta)
    return [(n, lector.pages[n - 1].extract_text() or "") for n in range(desde, hasta + 1)]


def listar_tramos(programa_id):
    tramos = consultar(
        "SELECT t.id, t.etiqueta, t.pagina_desde, t.pagina_hasta, t.estado, t.error, "
        "t.no_encontrados, a.nombre AS asignatura, a.nivel FROM programa_tramo t "
        "JOIN asignatura_modulo a ON a.id = t.asignatura_modulo_id "
        "WHERE t.programa_id = %s ORDER BY t.pagina_desde, t.id", (programa_id,)
    )
    for t in tramos:
        t["no_encontrados"] = json.loads(t["no_encontrados"]) if t["no_encontrados"] else []
    return tramos


def asignaturas_para_tramo():
    return consultar(
        "SELECT a.id, a.nombre, a.nivel, e.nombre AS especialidad FROM asignatura_modulo a "
        "JOIN especialidad e ON e.id = a.especialidad_id WHERE a.activo "
        "ORDER BY e.nombre, a.nivel, a.nombre"
    )


def validar_tramo(form, total_paginas):
    datos = {
        "asignatura_modulo_id": entero(form.get("asignatura_modulo_id"), 1, 2**31),
        "etiqueta": " ".join((form.get("etiqueta") or "").split()),
        "pagina_desde": entero(form.get("pagina_desde"), 1, total_paginas),
        "pagina_hasta": entero(form.get("pagina_hasta"), 1, total_paginas),
    }
    errores = []
    if datos["asignatura_modulo_id"] is None or not consultar_uno(
        "SELECT id FROM asignatura_modulo WHERE id = %s AND activo",
        (datos["asignatura_modulo_id"],),
    ):
        errores.append("Elige la asignatura o módulo.")
    if not datos["etiqueta"]:
        errores.append("Escribe una etiqueta (por ejemplo, 'Módulo 3' o 'Unidad 1').")
    elif len(datos["etiqueta"]) > 150:
        errores.append("La etiqueta puede tener hasta 150 caracteres.")
    desde, hasta = datos["pagina_desde"], datos["pagina_hasta"]
    if desde is None or hasta is None:
        errores.append(f"Las páginas deben estar entre 1 y {total_paginas}.")
    elif hasta < desde:
        errores.append("La página final no puede ser anterior a la inicial.")
    elif hasta - desde + 1 > MAX_PAGINAS_TRAMO:
        errores.append(f"Un tramo puede tener máximo {MAX_PAGINAS_TRAMO} páginas "
                       f"(este tiene {hasta - desde + 1}). Divídelo en dos.")
    return datos, errores


def crear_tramo(programa_id, datos):
    return ejecutar(
        "INSERT INTO programa_tramo (programa_id, asignatura_modulo_id, etiqueta, "
        "pagina_desde, pagina_hasta) VALUES (%s, %s, %s, %s, %s)",
        (programa_id, datos["asignatura_modulo_id"], datos["etiqueta"],
         datos["pagina_desde"], datos["pagina_hasta"]),
    )
