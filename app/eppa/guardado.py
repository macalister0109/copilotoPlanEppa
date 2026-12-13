"""Guardado de una sección (T26): lo usan el formulario normal y el autoguardado.

El formulario trae `version_edicion`, la versión de la EPPA cuando se abrió la página. El
UPDATE solo se aplica si sigue siendo la actual; si otro docente (o el mismo, en otra pestaña)
guardó antes, el resultado es "conflicto" y no se sobrescribe nada. Para sobrescribir, el
cliente reenvía sus cambios con la versión nueva que recibe en la respuesta.
"""
from dataclasses import dataclass, field

from flask import abort

from ..db import consultar_uno
from . import listas
from . import oa as f_oa
from . import secciones as sec


@dataclass
class Resultado:
    estado: str                           # ok | errores | cerrada | conflicto
    errores: list = field(default_factory=list)
    render: dict = field(default_factory=dict)  # para volver a mostrar lo que el docente escribió
    aviso: str = ""                       # F: OA de otro período
    ids: dict = None                      # I/J/K: {índice del formulario: id o ""}


def _version(form):
    v = (form.get("version_edicion") or "").strip()
    return int(v) if v.isdigit() else None


def procesar(eppa, seccion, form, usuario_id):
    """Valida y guarda. abort(400) si el formulario fue manipulado; abort(404) si la sección
    no se edita con un formulario (A, revisión)."""
    if eppa["estado"] != "borrador":
        return Resultado("cerrada")
    version = _version(form)
    if seccion.slug == "f":
        return _f(eppa, seccion, form, usuario_id, version)
    if seccion.slug in listas.LISTAS:
        return _lista(eppa, seccion, form, usuario_id, version)
    if not seccion.campos:
        abort(404)
    try:
        valores, errores = sec.leer(seccion, form, sec.opciones(seccion, eppa))
    except sec.OpcionInvalida:
        abort(400)
    render = {"valores": {**eppa, **valores}}
    if errores:
        return Resultado("errores", errores, render)
    if not sec.guardar(seccion, eppa["id"], valores, usuario_id, version):
        return Resultado(motivo_rechazo(eppa["id"]), render=render)
    return Resultado("ok")


def _f(eppa, seccion, form, usuario_id, version):
    opciones_plan = f_oa.opciones(eppa)
    try:
        marcados = f_oa.leer(form, opciones_plan)
    except ValueError:
        abort(400)
    valores, errores = sec.leer(seccion, form, {})
    render = {"valores": {**eppa, **valores}, "oa_marcados": marcados}
    if errores:
        return Resultado("errores", errores, render)
    fuera = f_oa.guardar(eppa, marcados, opciones_plan, valores["contenido_declarativo"], usuario_id, version)
    if fuera is None:
        return Resultado(motivo_rechazo(eppa["id"]), render=render)
    aviso = (f"Elegiste {', '.join(fuera)} de otro período de tu plan: quedan marcados como fuera "
             f"de período (lo verás en la revisión).") if fuera else ""
    return Resultado("ok", aviso=aviso)


def _lista(eppa, seccion, form, usuario_id, version):
    lista = listas.LISTAS[seccion.slug]
    try:
        leidas, errores = listas.leer(lista, form, eppa, listas.opciones(lista, eppa))
    except listas.FormularioInvalido:
        abort(400)
    render = {"filas_lista": leidas or [{"id": None}]}
    if errores:
        return Resultado("errores", errores, render)
    if not listas.guardar(lista, eppa, leidas, usuario_id, version):
        return Resultado(motivo_rechazo(eppa["id"]), render=render)
    ids = {str(i): "" for i in listas.indices_del_formulario(form)}
    ids.update({str(f["indice"]): f["id"] for f in leidas})
    return Resultado("ok", ids=ids)


def motivo_rechazo(eppa_id):
    fila = consultar_uno("SELECT estado FROM eppa WHERE id = %s", (eppa_id,))
    return "cerrada" if fila["estado"] != "borrador" else "conflicto"


def info_conflicto(eppa_id, usuario_id):
    """{'version', 'por', 'mensaje'} con quién guardó la última versión y hace cuánto."""
    fila = consultar_uno(
        "SELECT e.version_edicion, e.actualizado_por, u.nombre, "
        "TIMESTAMPDIFF(MINUTE, e.actualizado_en, NOW()) AS minutos "
        "FROM eppa e LEFT JOIN usuario u ON u.id = e.actualizado_por WHERE e.id = %s", (eppa_id,))
    minutos = fila["minutos"] or 0
    hace = ("hace un momento" if minutos < 1 else f"hace {minutos} min" if minutos < 60
            else f"hace {minutos // 60} h")
    if fila["actualizado_por"] == usuario_id:
        quien = "Tú guardaste esta EPPA desde otra pestaña o dispositivo"
    else:
        quien = f"{fila['nombre'] or 'Otro docente'} guardó esta EPPA"
    mensaje = (f"{quien} {hace}, después de que abriste esta página. Tus cambios no se guardaron: "
               f"si guardas de nuevo, sobrescribes esa versión; si recargas, ves la otra versión y "
               f"pierdes tus cambios.")
    return {"version": fila["version_edicion"], "por": fila["nombre"], "mensaje": mensaje}
