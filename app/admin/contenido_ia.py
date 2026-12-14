"""Contenido que alimenta a la IA y a los formularios (T13c, solo admin):

- /admin/rubrica: ítems del autochequeo (criterios por sección y revisión de alineación).
- /admin/ejemplos: ejemplos de estilo por tipo y sección (van al prompt de "Dame ideas").
- /admin/opciones: chips de estrategias, énfasis, rasgos maristas e instrumentos.

Nada se borra: se desactiva. Las EPPA guardan los chips por su texto y las revisiones copian la
descripción de cada ítem, así que el texto de un chip no se cambia (se crea otro y se desactiva
el viejo) y editar un ítem no altera las revisiones ya hechas."""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

import pymysql
from flask import abort, flash, redirect, render_template, request, url_for

from ..db import consultar, consultar_uno, ejecutar
from ..permisos import requiere_rol
from ..services import privacidad
from ..services.exportar import CUADROS
from . import bp

SECCIONES = dict(CUADROS)  # {"A": "Datos", ...}
_SECCION_RUBRICA = re.compile(r"[A-M][0-9]?")
TIPOS_EJEMPLO = ("EMTP", "FG")
TIPOS_OPCION = {
    "estrategia": "Estrategias de enseñanza (D)",
    "enfasis": "Énfasis colegial (G)",
    "rasgo_marista": "Rasgos del estilo marista (G)",
    "instrumento": "Instrumentos de evaluación (K)",
}
MAX_TEXTO_EJEMPLO = 20000
MAX_TEXTO_OPCION = 120


def _texto(form, campo):
    return (form.get(campo) or "").replace("\r\n", "\n").strip()


def _alternar(tabla, columna, fila_id):
    """Activa o desactiva una fila. Tabla y columna son constantes de este módulo."""
    sql = {("rubrica_item", "activa"): "UPDATE rubrica_item SET activa = NOT activa WHERE id = %s",
           ("ejemplo_eppa", "activo"): "UPDATE ejemplo_eppa SET activo = NOT activo WHERE id = %s",
           ("catalogo_opcion", "activo"): "UPDATE catalogo_opcion SET activo = NOT activo WHERE id = %s"}
    if ejecutar(sql[(tabla, columna)], (fila_id,)) != 1:
        abort(404)


# --- Autochequeo --------------------------------------------------------------------

def version_vigente():
    fila = consultar_uno("SELECT MAX(version) AS v FROM rubrica_item WHERE activa") or {}
    fila = fila if fila.get("v") else (consultar_uno("SELECT MAX(version) AS v FROM rubrica_item") or {})
    return fila.get("v") or date.today().year


def validar_item(form):
    datos = {"seccion": _texto(form, "seccion").upper(), "descripcion": _texto(form, "descripcion"),
             "puntaje_max": _texto(form, "puntaje_max").replace(",", ".")}
    errores = []
    if not _SECCION_RUBRICA.fullmatch(datos["seccion"]):
        errores.append("La sección es una letra de la A a la M, con un número si el ítem es de una "
                       "parte (por ejemplo H o H1).")
    if not datos["descripcion"]:
        errores.append("Escribe la descripción del ítem.")
    try:
        puntaje = Decimal(datos["puntaje_max"])
        if not (Decimal("0") < puntaje < Decimal("100")) or puntaje != puntaje.quantize(Decimal("0.1")):
            raise InvalidOperation
        datos["puntaje_max"] = puntaje
    except InvalidOperation:
        errores.append("El puntaje máximo es un número mayor que 0 y menor que 100, con un decimal "
                       "como máximo (por ejemplo 2 o 1,5).")
    return datos, errores


def _render_rubrica(form=None, errores=(), codigo=200):
    items = consultar("SELECT id, version, seccion, descripcion, puntaje_max, activa FROM rubrica_item "
                      "ORDER BY activa DESC, version DESC, seccion, id")
    activos = [i for i in items if i["activa"]]
    return render_template(
        "admin/rubrica.html", items=items, version=version_vigente(), n_activos=len(activos),
        total=sum(i["puntaje_max"] for i in activos), form=form or {}, errores=errores,
    ), codigo


@bp.get("/rubrica")
@requiere_rol("admin")
def rubrica():
    return _render_rubrica()


@bp.post("/rubrica")
@requiere_rol("admin")
def agregar_item_rubrica():
    datos, errores = validar_item(request.form)
    if errores:
        return _render_rubrica(datos, errores, 422)
    ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max, activa) "
             "VALUES (%s, %s, %s, %s, TRUE)",
             (version_vigente(), datos["seccion"], datos["descripcion"], datos["puntaje_max"]))
    flash("Ítem agregado al autochequeo.", "success")
    return redirect(url_for("admin.rubrica"))


@bp.post("/rubrica/<int:item_id>")
@requiere_rol("admin")
def editar_item_rubrica(item_id):
    if not consultar_uno("SELECT id FROM rubrica_item WHERE id = %s", (item_id,)):
        abort(404)
    datos, errores = validar_item(request.form)
    if errores:
        return _render_rubrica(errores=errores, codigo=422)
    ejecutar("UPDATE rubrica_item SET seccion = %s, descripcion = %s, puntaje_max = %s WHERE id = %s",
             (datos["seccion"], datos["descripcion"], datos["puntaje_max"], item_id))
    flash("Ítem actualizado.", "success")
    return redirect(url_for("admin.rubrica"))


@bp.post("/rubrica/<int:item_id>/activa")
@requiere_rol("admin")
def alternar_item_rubrica(item_id):
    _alternar("rubrica_item", "activa", item_id)
    return redirect(url_for("admin.rubrica"))


# --- Ejemplos -----------------------------------------------------------------------

def validar_ejemplo(form, nuevo=True):
    datos = {"texto": _texto(form, "texto"), "fuente": _texto(form, "fuente")}
    errores = []
    if nuevo:
        datos["tipo"] = _texto(form, "tipo")
        datos["seccion"] = _texto(form, "seccion").upper()
        if datos["tipo"] not in TIPOS_EJEMPLO:
            errores.append("Elige el tipo: EMTP o FG.")
        if datos["seccion"] not in SECCIONES:
            errores.append("Elige una sección de la A a la M.")
    if not datos["texto"]:
        errores.append("Escribe el texto del ejemplo.")
    elif len(datos["texto"]) > MAX_TEXTO_EJEMPLO:
        errores.append(f"El ejemplo es demasiado largo (máximo {MAX_TEXTO_EJEMPLO:,} caracteres).".replace(",", "."))
    if len(datos["fuente"]) > 150:
        errores.append("La fuente puede tener hasta 150 caracteres.")
    return datos, errores


def _hallazgos(datos, form):
    """Posibles datos de estudiantes en el texto, salvo que el admin ya confirmó que no lo son."""
    return [] if form.get("confirmar_privacidad") else privacidad.detectar(datos["texto"])


def _render_ejemplos(form=None, errores=(), hallazgos=(), codigo=200):
    ejemplos = consultar("SELECT id, tipo, seccion, texto, fuente, activo FROM ejemplo_eppa "
                         "ORDER BY tipo, seccion, activo DESC, id")
    return render_template(
        "admin/ejemplos.html", ejemplos=ejemplos, secciones=SECCIONES, tipos=TIPOS_EJEMPLO,
        form=form or {"tipo": "EMTP", "seccion": "H"}, errores=errores, hallazgos=hallazgos,
    ), codigo


@bp.get("/ejemplos")
@requiere_rol("admin")
def ejemplos():
    return _render_ejemplos()


@bp.post("/ejemplos")
@requiere_rol("admin")
def agregar_ejemplo():
    datos, errores = validar_ejemplo(request.form)
    hallazgos = [] if errores else _hallazgos(datos, request.form)
    if errores or hallazgos:
        return _render_ejemplos(datos, errores, hallazgos, 422)
    ejecutar("INSERT INTO ejemplo_eppa (tipo, seccion, texto, fuente) VALUES (%s, %s, %s, %s)",
             (datos["tipo"], datos["seccion"], datos["texto"], datos["fuente"] or None))
    flash("Ejemplo agregado. Se usa desde la próxima consulta de esa sección.", "success")
    return redirect(url_for("admin.ejemplos"))


@bp.post("/ejemplos/<int:ejemplo_id>")
@requiere_rol("admin")
def editar_ejemplo(ejemplo_id):
    if not consultar_uno("SELECT id FROM ejemplo_eppa WHERE id = %s", (ejemplo_id,)):
        abort(404)
    datos, errores = validar_ejemplo(request.form, nuevo=False)
    hallazgos = [] if errores else _hallazgos(datos, request.form)
    if errores or hallazgos:
        if hallazgos:
            errores = [f"El ejemplo {ejemplo_id} parece tener datos de estudiantes "
                       f"({', '.join(h['texto'] for h in hallazgos)}). Quítalos, o marca "
                       "«No son datos de estudiantes» y guarda de nuevo."]
        return _render_ejemplos(errores=errores, codigo=422)
    ejecutar("UPDATE ejemplo_eppa SET texto = %s, fuente = %s WHERE id = %s",
             (datos["texto"], datos["fuente"] or None, ejemplo_id))
    flash("Ejemplo actualizado.", "success")
    return redirect(url_for("admin.ejemplos"))


@bp.post("/ejemplos/<int:ejemplo_id>/activo")
@requiere_rol("admin")
def alternar_ejemplo(ejemplo_id):
    _alternar("ejemplo_eppa", "activo", ejemplo_id)
    return redirect(url_for("admin.ejemplos"))


# --- Opciones (chips) ---------------------------------------------------------------

def _orden(form, errores):
    valor = _texto(form, "orden") or "0"
    if not valor.isdigit() or int(valor) > 999:
        errores.append("El orden es un número entero de 0 a 999.")
        return 0
    return int(valor)


def _render_opciones(form=None, errores=(), codigo=200):
    opciones = consultar("SELECT id, tipo, texto, detalle, orden, activo FROM catalogo_opcion "
                         "ORDER BY tipo, activo DESC, orden, texto")
    return render_template(
        "admin/opciones.html", opciones=opciones, tipos=TIPOS_OPCION,
        form=form or {"tipo": "estrategia", "orden": "0"}, errores=errores, max_texto=MAX_TEXTO_OPCION,
    ), codigo


@bp.get("/opciones")
@requiere_rol("admin")
def opciones():
    return _render_opciones()


@bp.post("/opciones")
@requiere_rol("admin")
def agregar_opcion():
    errores = []
    datos = {"tipo": _texto(request.form, "tipo"), "texto": _texto(request.form, "texto"),
             "detalle": _texto(request.form, "detalle")}
    datos["orden"] = _orden(request.form, errores)
    if datos["tipo"] not in TIPOS_OPCION:
        errores.append("Elige a qué lista pertenece la opción.")
    if not datos["texto"]:
        errores.append("Escribe el texto de la opción.")
    elif len(datos["texto"]) > MAX_TEXTO_OPCION:
        errores.append(f"El texto puede tener hasta {MAX_TEXTO_OPCION} caracteres.")
    if not errores:
        try:
            ejecutar("INSERT INTO catalogo_opcion (tipo, texto, detalle, orden) VALUES (%s, %s, %s, %s)",
                     (datos["tipo"], datos["texto"], datos["detalle"] or None, datos["orden"]))
        except pymysql.err.IntegrityError:
            errores.append(f"Ya existe «{datos['texto']}» en esa lista. Si está inactiva, actívala.")
    if errores:
        return _render_opciones(datos, errores, 422)
    flash("Opción agregada. Aparece desde ya en los formularios de las EPPA.", "success")
    return redirect(url_for("admin.opciones"))


@bp.post("/opciones/<int:opcion_id>")
@requiere_rol("admin")
def editar_opcion(opcion_id):
    if not consultar_uno("SELECT id FROM catalogo_opcion WHERE id = %s", (opcion_id,)):
        abort(404)
    errores = []
    orden = _orden(request.form, errores)
    if errores:
        return _render_opciones(errores=errores, codigo=422)
    ejecutar("UPDATE catalogo_opcion SET detalle = %s, orden = %s WHERE id = %s",
             (_texto(request.form, "detalle") or None, orden, opcion_id))
    flash("Opción actualizada.", "success")
    return redirect(url_for("admin.opciones"))


@bp.post("/opciones/<int:opcion_id>/activo")
@requiere_rol("admin")
def alternar_opcion(opcion_id):
    _alternar("catalogo_opcion", "activo", opcion_id)
    return redirect(url_for("admin.opciones"))
