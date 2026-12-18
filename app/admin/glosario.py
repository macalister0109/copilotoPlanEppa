"""Administración → Glosario (R05, solo admin): término, definición, secciones relacionadas, orden y activo.

Las definiciones vienen del modelo marista (las escribe el admin). Nada se borra: se desactiva."""
import pymysql
from flask import abort, flash, redirect, render_template, request, url_for

from ..db import consultar, consultar_uno, ejecutar
from ..eppa import secciones as sec
from ..permisos import requiere_rol
from . import bp

MAX_TERMINO = 80
MAX_DEFINICION = 2000
SECCIONES = {s.slug: s.paso for s in sec.SECCIONES}  # {"h": "H · Meta", ...}


def validar(form):
    datos = {"termino": (form.get("termino") or "").strip(),
             "definicion": (form.get("definicion") or "").strip() or None,
             "secciones": [s for s in SECCIONES if s in form.getlist("secciones")],
             "orden": (form.get("orden") or "0").strip()}
    errores = []
    if not datos["termino"]:
        errores.append("Escribe el término.")
    elif len(datos["termino"]) > MAX_TERMINO:
        errores.append(f"El término puede tener hasta {MAX_TERMINO} caracteres.")
    if datos["definicion"] and len(datos["definicion"]) > MAX_DEFINICION:
        errores.append(f"La definición puede tener hasta {MAX_DEFINICION} caracteres.")
    if any(s not in SECCIONES for s in form.getlist("secciones")):
        errores.append("Elige secciones válidas.")
    if not (datos["orden"].isdigit() and int(datos["orden"]) <= 999):
        errores.append("El orden debe ser un número entero entre 0 y 999.")
    else:
        datos["orden"] = int(datos["orden"])
    return datos, errores


def _guardar(sql, datos, *extra):
    """INSERT o UPDATE; un término repetido es un error del formulario, no un 500."""
    try:
        ejecutar(sql, (datos["termino"], datos["definicion"], ",".join(datos["secciones"]), datos["orden"], *extra))
    except pymysql.err.IntegrityError:
        return [f"Ya existe el término «{datos['termino']}»."]
    return []


def _render(form=None, errores=(), editando=None, codigo=200):
    terminos = consultar("SELECT id, termino, definicion, secciones, orden, activo FROM glosario_termino "
                         "ORDER BY activo DESC, orden, termino")
    for t in terminos:
        t["lista"] = [s for s in t["secciones"].split(",") if s]
    return render_template("admin/glosario.html", terminos=terminos, secciones=SECCIONES, errores=errores,
                           form=form or {"secciones": [], "orden": 0}, editando=editando), codigo


@bp.get("/glosario")
@requiere_rol("admin")
def glosario():
    return _render()


@bp.post("/glosario")
@requiere_rol("admin")
def agregar_termino():
    datos, errores = validar(request.form)
    errores = errores or _guardar("INSERT INTO glosario_termino (termino, definicion, secciones, orden) "
                                  "VALUES (%s, %s, %s, %s)", datos)
    if errores:
        return _render(datos, errores, codigo=422)
    flash(f"Término «{datos['termino']}» agregado.", "success")
    return redirect(url_for("admin.glosario"))


@bp.post("/glosario/<int:termino_id>")
@requiere_rol("admin")
def editar_termino(termino_id):
    if not consultar_uno("SELECT id FROM glosario_termino WHERE id = %s", (termino_id,)):
        abort(404)
    datos, errores = validar(request.form)
    errores = errores or _guardar("UPDATE glosario_termino SET termino = %s, definicion = %s, secciones = %s, "
                                  "orden = %s WHERE id = %s", datos, termino_id)
    if errores:
        return _render(errores=errores, editando=termino_id, codigo=422)
    flash(f"Término «{datos['termino']}» guardado.", "success")
    return redirect(url_for("admin.glosario"))


@bp.post("/glosario/<int:termino_id>/activo")
@requiere_rol("admin")
def alternar_termino(termino_id):
    if not ejecutar("UPDATE glosario_termino SET activo = NOT activo WHERE id = %s", (termino_id,)):
        abort(404)
    return redirect(url_for("admin.glosario"))
