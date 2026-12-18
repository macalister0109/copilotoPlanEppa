"""EPPA del profesor: mis EPPA, crear desde un plan anual (T21) y editar sus secciones (T23).

Para quien no es docente de la EPPA se responde 404. Los codocentes se gestionan en T22.
"""
import io
import json
import re

from flask import (Blueprint, abort, flash, jsonify, redirect, render_template, request, send_file, session,
                   url_for)
from flask_login import current_user

from .. import glosario
from ..especialidades import filtro_vista
from ..permisos import requiere_rol
from ..services import especificaciones, exportar, exportar_epa, ia, privacidad, uso_ia, word_instrumento
from ..services import instrumentos as tipos_ins
from ..services.prompts import FaltaPlantilla
from . import acuerdo as acu
from . import ayuda_ia as ayuda
from . import cierre
from . import chequeos as chq
from . import comentarios as com
from . import docentes as doc
from . import eventos
from . import fases, filtros
from . import guardado, listas
from . import instrumentos as ins
from . import modelo as m
from . import oa as f_oa
from . import revision_ia as rev
from . import repartir
from . import secciones as sec

bp = Blueprint("eppa", __name__, url_prefix="/eppa")


@bp.get("")
@requiere_rol("profesor")
def listado():
    todas = m.listar(current_user.id)
    eppas, opciones_filtro, elegidos = filtros.aplicar(todas, request.args)  # R07
    return render_template("eppa/listado.html", eppas=eppas, total=len(todas), opciones_filtro=opciones_filtro,
                           filtro=elegidos, estados=filtros.ESTADOS, roles=m.ROLES,
                           pendientes=com.pendientes_del_usuario(current_user.id),
                           avance=fases.avance(current_user.id))


def _plan_o_404():
    plan_id = request.args.get("plan", type=int)
    plan = m.plan_del_profesor(plan_id, current_user.id) if plan_id else None
    if plan is None:
        abort(404)
    return plan


def _render_nueva(plan, datos=None, errores=()):
    datos = datos or {"numero": m.siguiente_numero(plan["id"]), "cursos": []}
    return render_template("eppa/nueva.html", plan=plan, form=datos, errores=errores,
                           cursos=m.cursos_del_plan(plan["id"]), periodos=m.PERIODOS,
                           oa_por_periodo=m.oa_por_periodo(plan["id"]))


@bp.get("/nueva")
@requiere_rol("profesor")
def nueva():
    if "plan" not in request.args:
        return render_template("eppa/elegir_plan.html",
                               planes=m.planes_del_profesor(current_user.id))
    return _render_nueva(_plan_o_404())


@bp.post("/nueva")
@requiere_rol("profesor")
def crear():
    plan = _plan_o_404()
    datos, errores = m.validar_nueva(request.form, plan)
    if errores:
        return _render_nueva(plan, datos, errores)
    eppa_id = m.crear(datos, plan, current_user.id)
    flash("EPPA creada. Sigue con los OA de la unidad (sección F).", "success")
    return redirect(url_for("eppa.ver", eppa_id=eppa_id))


def exigir_docente_de_eppa(eppa_id):
    """La EPPA si el usuario es uno de sus docentes; si no, 404 (no revela qué ids existen)."""
    eppa = m.obtener(eppa_id, current_user.id)
    if eppa is None:
        abort(404)
    return eppa


def exigir_responsable(eppa_id):
    """Como exigir_docente_de_eppa, pero además debe ser el responsable (403 si es codocente/PIE).

    Solo el responsable (el docente de la asignatura) edita su EPPA; los codocentes y PIE la
    leen y la revisan (decisión del 2026-12-13, ticket T22b)."""
    eppa = exigir_docente_de_eppa(eppa_id)
    if eppa["rol_eppa"] != "responsable":
        abort(403)
    return eppa


def _filtrar_colegas():
    """P06: el admin ve a todos los profesores, salvo que use «Ver como»."""
    return filtro_vista(current_user, session.get("ver_como")) is not None


@bp.get("/<int:eppa_id>/docentes")
@requiere_rol("profesor")
def docentes(eppa_id):
    eppa = exigir_responsable(eppa_id)
    q = (request.args.get("q") or "").strip()[:100]
    corta = bool(q) and len(q) < doc.MIN_BUSQUEDA
    return render_template("eppa/docentes.html", eppa=eppa, docentes=doc.listar(eppa_id), q=q,
                           corta=corta, resultados=doc.buscar(eppa_id, q, _filtrar_colegas()) if q and not corta else [],
                           roles=m.ROLES, agregables=doc.ROLES_AGREGABLES)


@bp.post("/<int:eppa_id>/docentes")
@requiere_rol("profesor")
def cambiar_docentes(eppa_id):
    eppa = exigir_responsable(eppa_id)
    if eppa["estado"] != "borrador":
        abort(409)
    accion = request.form.get("accion")
    usuario_id = request.form.get("usuario_id", type=int)
    if accion == "agregar":
        if not doc.agregar(eppa_id, usuario_id, request.form.get("rol"), _filtrar_colegas()):
            abort(400)
        flash("Docente agregado: ya puede leer y revisar esta EPPA.", "success")
    elif accion == "quitar":
        if not doc.quitar(eppa_id, usuario_id):
            abort(400)
        flash("Docente quitado de la EPPA.", "success")
    else:
        abort(400)
    return redirect(url_for("eppa.docentes", eppa_id=eppa_id))


def _seccion_o_404(slug):
    seccion = sec.POR_SLUG.get(slug)
    if seccion is None:
        abort(404)
    return seccion


@bp.get("/<int:eppa_id>")
@requiere_rol("profesor")
def ver(eppa_id):
    eppa = exigir_docente_de_eppa(eppa_id)
    seccion = sec.POR_LETRA.get(eppa["seccion_actual"], sec.SECCIONES[0])
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=seccion.slug))


def _render_seccion(eppa, seccion, valores=None, errores=(), status=200, oa_marcados=None,
                    filas_lista=None, conflicto="", respuesta_ia=None, accion_ia="", privacidad=(), ia_elegida="",
                    destino_ideas=None, ajuste=None, partes=None, repartir_seccion=False, llevar=None):
    """`llevar` (W09a): el campo de destino de unas ideas en copiar y pegar; lo pegado vuelve con los botones."""
    valores = eppa if valores is None else valores
    extra = {}
    if seccion.slug in listas.LISTAS:
        lista = listas.LISTAS[seccion.slug]
        if filas_lista is None:
            filas_lista = listas.filas(lista, eppa["id"])
            if not filas_lista or request.args.get("agregar"):
                filas_lista = [*filas_lista, {"id": None}]
        extra = {"filas": filas_lista, "op": listas.opciones(lista, eppa),
                 "horas_total": listas.horas_resumen(eppa["id"]) if seccion.slug == "j" else None,
                 "con_instrumento": ins.evaluaciones_con_instrumento(eppa["id"]) if seccion.slug == "k" else set()}
    if seccion.slug == "f":
        del_periodo, otros = f_oa.separar(f_oa.opciones(eppa), eppa["periodo"])
        marcados = f_oa.elegidos(eppa["id"]) if oa_marcados is None else oa_marcados
        extra = {"oa_periodo": del_periodo, "oa_otros": otros, "oa_marcados": marcados,
                 # Si ya eligió alguno de otro período, ese bloque se muestra abierto.
                 "oa_otros_abiertos": any(f["valor"] in marcados for g in otros for f in g["filas"])}
    if seccion.slug in sec.LETRAS_IA:
        # N02: «Ideas para: …». Sin JavaScript (o antes de mover el cursor) es el primer campo vacío.
        a_trabajar = ayuda.campo_a_trabajar(eppa, seccion, request.form.get("campo"))
        extra["ideas_para"] = a_trabajar.nombre if a_trabajar else "la sección completa"
        extra["campo_ia"] = (request.form.get("campo") or "")[:60]
        extra["campos_ia"] = {c.nombre: c.etiqueta for c in seccion.campos}
    # M04/M05: el selector parte con la IA por defecto de la acción, o con la que eligió recién.
    marcada = ia_elegida or ia.proveedor_de("alineacion" if seccion.slug == "revision" else "ideas")
    html = render_template(
        "eppa/seccion.html", eppa=eppa, seccion=seccion, secciones=sec.SECCIONES,
        completas=sec.completas(eppa), valores=valores, errores=errores,
        opciones=sec.opciones(seccion, eppa), lista=sec.lista_json,
        anterior=sec.anterior(seccion), siguiente=sec.siguiente(seccion),
        docentes=m.docentes(eppa["id"]) if seccion.slug == "a" else [], roles=m.ROLES,
        editable=eppa["estado"] == "borrador" and eppa["rol_eppa"] == "responsable",
        comentarios=com.de_seccion(eppa["id"], seccion.slug),
        con_ia=seccion.slug in sec.LETRAS_IA, respuesta_ia=respuesta_ia, accion_ia=accion_ia,
        destino_ideas=destino_ideas, ajuste=ajuste, partes=partes, repartir_seccion=repartir_seccion, llevar=llevar,
        con_repartir=seccion.slug in repartir.SECCIONES,
        privacidad=privacidad,
        ias_ofrecidas=ia.ofrecidas(), ia_marcada=marcada,
        fase_eppa=fases.para_eppa(eppa) if seccion.slug == "bc" else None, margen_fase=fases.MARGEN,
        aviso_v=_aviso_v(eppa) if seccion.slug == "v" else "",
        chequeos=chq.chequear(eppa) if seccion.slug == "revision" else [],
        revision=rev.ultima(eppa) if seccion.slug == "revision" else None,
        prompt_enviado=_prompt_enviado(eppa, "alineacion") if seccion.slug == "revision" else "",
        # C18: en modo manual el botón dice que arma un prompt (no hay revisión automática).
        revision_manual=seccion.slug == "revision" and not ia.es_automatico(marcada),
        motivos_cierre=cierre.motivos(eppa) if seccion.slug == "revision" and eppa["estado"] == "borrador" else [],
        pasos={s.slug: s.paso for s in sec.SECCIONES},
        pendientes=com.pendientes_por_seccion(eppa["id"]), max_comentario=com.MAX_TEXTO,
        responsable=m.nombre_responsable(eppa["id"]) if eppa["rol_eppa"] != "responsable" else "",
        guia=sec.guia_marista() if seccion.slug == "g" else [], conflicto=conflicto,
        glosario=glosario.de_seccion(seccion.slug), **extra,
    )
    return html, status


def _aviso_v(eppa):
    """W02: la duración de C y las horas de J, para que los eventos cubran toda la unidad."""
    acts = listas.filas(listas.LISTAS["j"], eppa["id"])
    return eventos.aviso_horas(eppa.get("duracion_horas"), [a["horas"] for a in acts], len(acts))


@bp.get("/<int:eppa_id>/<slug>")
@requiere_rol("profesor")
def seccion(eppa_id, slug):
    eppa = exigir_docente_de_eppa(eppa_id)
    return _render_seccion(eppa, _seccion_o_404(slug))


@bp.post("/<int:eppa_id>/acuerdo")
@requiere_rol("profesor")
def guardar_acuerdo(eppa_id):
    """Acuerdo de alcance y términos excluidos (correcciones IA, T01): solo el responsable, desde
    cualquier sección; vuelve a la sección de origen."""
    eppa = exigir_responsable(eppa_id)
    volver = request.form.get("volver")
    volver = volver if volver in sec.POR_SLUG else "a"
    acuerdo, terminos, errores = acu.leer(request.form)
    if errores:
        flash(" ".join(errores), "danger")
    elif eppa["estado"] != "borrador" or not acu.guardar(eppa_id, acuerdo, terminos):
        flash("La EPPA está cerrada: no se puede editar.", "danger")
    else:
        flash("Acuerdo guardado: el copiloto lo respetará desde la próxima consulta." if acuerdo
              else "Acuerdo borrado.", "success")
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=volver) + "#acuerdo")


@bp.post("/<int:eppa_id>/<slug>/comentarios")
@requiere_rol("profesor")
def comentar(eppa_id, slug):
    exigir_docente_de_eppa(eppa_id)  # todos los docentes comentan, aunque esté cerrada
    seccion = _seccion_o_404(slug)
    texto = com.texto_valido(request.form.get("texto"))
    if texto is None:
        flash(f"Escribe un comentario de hasta {com.MAX_TEXTO} caracteres.", "danger")
    else:
        com.agregar(eppa_id, seccion.slug, current_user.id, texto)
        flash("Comentario publicado.", "success")
    return _a_comentarios(eppa_id, seccion.slug)


def _comentario_o_404(eppa_id, comentario_id):
    comentario = com.obtener(comentario_id, eppa_id)
    if comentario is None:
        abort(404)
    return comentario


def _a_comentarios(eppa_id, slug):
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=slug) + "#comentarios")


@bp.post("/<int:eppa_id>/comentarios/<int:comentario_id>/resolver")
@requiere_rol("profesor")
def resolver_comentario(eppa_id, comentario_id):
    exigir_responsable(eppa_id)
    comentario = _comentario_o_404(eppa_id, comentario_id)
    com.alternar_resuelto(comentario_id)
    return _a_comentarios(eppa_id, comentario["seccion"])


@bp.post("/<int:eppa_id>/comentarios/<int:comentario_id>/borrar")
@requiere_rol("profesor")
def borrar_comentario(eppa_id, comentario_id):
    exigir_docente_de_eppa(eppa_id)
    comentario = _comentario_o_404(eppa_id, comentario_id)
    if comentario["autor_id"] != current_user.id:
        abort(403)
    com.borrar(comentario_id, current_user.id)
    flash("Comentario borrado.", "success")
    return _a_comentarios(eppa_id, comentario["seccion"])


@bp.post("/<int:eppa_id>/revision")
@requiere_rol("profesor")
def revisar_alineacion(eppa_id):
    """Revisión de alineación con IA (T30). Cualquier docente de la EPPA puede revisarla.
    Sin `respuesta`: arma el prompt (o llama al proveedor automático). Con `respuesta`: valida y
    guarda el JSON pegado desde Claude."""
    eppa = exigir_docente_de_eppa(eppa_id)
    seccion = sec.POR_SLUG["revision"]
    if "respuesta" in request.form:
        return _guardar_revision_pegada(eppa)
    if rev.nada_que_revisar(eppa):  # T04: no se llama a la IA por una EPPA vacía
        flash(rev.NADA_QUE_REVISAR, "info")
        return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug="revision"))
    elegida = ia.elegir("alineacion", request.form.get("ia"))
    if not _confirmado_pii(eppa, seccion):
        hallazgos = ayuda.datos_de_estudiantes(eppa, seccion)
        if hallazgos:
            return _render_seccion(eppa, seccion, privacidad=hallazgos, ia_elegida=elegida)
    try:
        respuesta = ia.pedir(rev.armar_pedido(eppa, current_user.id, proveedor=elegida), proveedor=elegida)
    except FaltaPlantilla as exc:
        return _render_seccion(eppa, seccion, errores=[str(exc)], ia_elegida=elegida)
    if not respuesta.manual:
        sugerencia = respuesta.sugerencia_id
        respuesta = rev.procesar_respuesta(eppa, respuesta)
        if respuesta.ok:
            flash(respuesta.texto, "success")
            if respuesta.aviso:
                flash(respuesta.aviso, "warning")
            # R01: la página muestra lo que recibió la IA (el prompt quedó en sugerencia_ia).
            return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug="revision", sugerencia=sugerencia))
    return _render_seccion(eppa, seccion, respuesta_ia=respuesta, ia_elegida=elegida)


def _confirmado_pii(eppa, seccion):
    """Si el docente eligió «Enviar igual» en el aviso de datos de estudiantes (T28/T06). Cada uso queda
    registrado sin el texto. `confirmar_privacidad` es el nombre antiguo de la marca."""
    if "1" not in (request.form.get("confirmado_pii"), request.form.get("confirmar_privacidad")):
        return False
    privacidad.registrar_confirmacion(current_user.id, eppa["id"], seccion.slug)
    return True


def _guardar_revision_pegada(eppa):
    try:
        pedido = rev.armar_pedido(eppa, current_user.id, proveedor=ia.elegir("alineacion", request.form.get("ia")))
    except FaltaPlantilla as exc:
        respuesta = ia.Respuesta(ok=False, proveedor="claude", errores=[str(exc)])
    else:
        respuesta = rev.procesar_respuesta(eppa, ia.recibir_respuesta(pedido, request.form.get("respuesta"),
                                                                     proveedor=request.form.get("ia")))
    if request.accept_mimetypes.best == "application/json":
        return jsonify(respuesta.a_json())
    if respuesta.ok:
        flash(respuesta.texto, "success")
    else:
        flash("No se pudo guardar la revisión: " + " ".join(respuesta.errores), "danger")
    return redirect(url_for("eppa.seccion", eppa_id=eppa["id"], slug="revision"))


@bp.get("/<int:eppa_id>/exportar")
@requiere_rol("profesor")
def exportar_eppa(eppa_id):
    eppa = exigir_docente_de_eppa(eppa_id)  # todos los docentes de la EPPA exportan
    cuadros = exportar.armar_eppa_a_m(eppa)
    return render_template("eppa/exportar.html", eppa=eppa, cuadros=cuadros, hay_plantilla=exportar.hay_plantilla(),
                           epa=exportar_epa.armar(eppa),
                           encabezado=exportar.encabezado(eppa), texto=exportar.texto_a_m(eppa, cuadros))


@bp.get("/<int:eppa_id>/exportar.docx")
@requiere_rol("profesor")
def exportar_word(eppa_id):
    eppa = exigir_docente_de_eppa(eppa_id)
    plantilla = exportar.plantilla_actual()
    if plantilla is None:
        flash("Aún no hay una plantilla de Word cargada: pide al administrador que la suba. "
              "Mientras, usa «Copiar EPPA».", "warning")
        return redirect(url_for("eppa.exportar_eppa", eppa_id=eppa_id))
    try:
        contenido = exportar.rellenar_docx(plantilla, exportar.armar_eppa_a_m(eppa))
    except exportar.PlantillaInvalida as e:
        flash(f"No se pudo armar el Word: {e} Mientras el administrador revisa la plantilla, "
              "usa «Copiar EPPA».", "danger")
        return redirect(url_for("eppa.exportar_eppa", eppa_id=eppa_id))
    return send_file(io.BytesIO(contenido), as_attachment=True, download_name=exportar.nombre_archivo(eppa),
                     mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@bp.post("/<int:eppa_id>/cerrar")
@requiere_rol("profesor")
def cerrar(eppa_id):
    eppa = exigir_responsable(eppa_id)
    if eppa["estado"] != "borrador":
        abort(409)
    motivos = cierre.motivos(eppa)
    if motivos:
        flash("No se puede cerrar la EPPA todavía. " + " · ".join(motivos), "danger")
    elif cierre.cerrar(eppa_id, current_user.id):
        flash("EPPA cerrada. Ya no se puede editar; si necesitas cambiarla, reábrela.", "success")
    else:
        abort(409)
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug="revision"))


@bp.post("/<int:eppa_id>/reabrir")
@requiere_rol("profesor")
def reabrir(eppa_id):
    exigir_responsable(eppa_id)
    if not cierre.reabrir(eppa_id, current_user.id):
        abort(409)
    flash("EPPA reabierta: puedes volver a editarla. Recuerda cerrarla cuando termines.", "success")
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug="revision"))


@bp.post("/<int:eppa_id>/autoguardar")
@requiere_rol("profesor")
def autoguardar(eppa_id):
    """Guardado parcial desde static/js/autoguardado.js: responde JSON, nunca redirige."""
    eppa = exigir_responsable(eppa_id)
    seccion = _seccion_o_404(request.form.get("seccion", ""))
    r = guardado.procesar(eppa, seccion, request.form, current_user.id)
    if r.estado == "ok":
        respuesta = {"ok": True, "version": m.version(eppa_id)}
        if r.ids is not None:
            respuesta["ids"] = r.ids
        if r.aviso:
            respuesta["aviso"] = r.aviso
        return jsonify(respuesta)
    if r.estado == "errores":
        return jsonify({"ok": False, "errores": r.errores}), 422
    if r.estado == "cerrada":
        return jsonify({"ok": False, "cerrada": True, "mensaje": "La EPPA está cerrada: no se puede editar."}), 409
    return jsonify({"ok": False, "conflicto": True, **guardado.info_conflicto(eppa_id, current_user.id)}), 409


@bp.post("/<int:eppa_id>/<slug>")
@requiere_rol("profesor")
def guardar_seccion(eppa_id, slug):
    eppa = exigir_responsable(eppa_id)  # codocentes y PIE solo leen (T22b)
    seccion = _seccion_o_404(slug)
    r = guardado.procesar(eppa, seccion, request.form, current_user.id)
    if r.estado != "ok":
        return _no_guardado(eppa, seccion, r)
    if r.aviso:
        flash(r.aviso, "warning")
    if request.form.get("accion") == "agregar":
        flash("Guardado. Completa la fila nueva.", "success")
        return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=seccion.slug, agregar=1)
                        + "#fila-nueva")
    return _despues_de_guardar(eppa_id, seccion)


def _no_guardado(eppa, seccion, r):
    """Vuelve a mostrar la sección con lo escrito y el motivo (errores, cerrada o conflicto)."""
    if r.estado == "errores":
        return _render_seccion(eppa, seccion, errores=r.errores, **r.render)
    if r.estado == "cerrada":
        return _render_seccion(eppa, seccion, errores=["La EPPA está cerrada: no se puede editar."],
                               status=409)
    conflicto = guardado.info_conflicto(eppa["id"], current_user.id)
    return _render_seccion({**eppa, "version_edicion": conflicto["version"]}, seccion,
                           conflicto=conflicto["mensaje"], status=409, **r.render)


@bp.post("/<int:eppa_id>/ia/<slug>/<accion>")
@requiere_rol("profesor")
def ayuda_ia(eppa_id, slug, accion):
    """"Dame ideas" / "Revisa lo que escribí" (T27). Primero guarda lo escrito (los botones están
    dentro del formulario de la sección), luego pide a la IA y muestra la respuesta en un panel.
    Con `respuesta` en el formulario, registra lo que el docente pegó desde Claude."""
    eppa = exigir_responsable(eppa_id)
    seccion = _seccion_o_404(slug)
    if seccion.slug not in sec.LETRAS_IA or accion not in ayuda.ACCIONES:
        abort(404)
    completa = ayuda.reparte(seccion, accion, request.values.get("repartir"))  # «Enviar igual» lo trae en la URL
    if "respuesta" in request.form:
        if completa:
            return _repartir_pegada(eppa, seccion)
        if accion == "ideas" and request.form.get("llevar") == "1":
            return _ideas_pegadas(eppa, seccion)
        return _guardar_respuesta_pegada(eppa, seccion, accion)
    r = guardado.procesar(eppa, seccion, request.form, current_user.id)
    if r.estado != "ok":
        return _no_guardado(eppa, seccion, r)
    eppa = exigir_responsable(eppa_id)  # con lo recién guardado
    elegida = ia.elegir(accion, request.form.get("ia"))
    if not _confirmado_pii(eppa, seccion):
        hallazgos = ayuda.datos_de_estudiantes(eppa, seccion)
        if hallazgos:  # T28: no sale nada del colegio sin que el docente lo confirme
            return _render_seccion(eppa, seccion, privacidad=hallazgos, accion_ia=accion, ia_elegida=elegida,
                                   repartir_seccion=completa)
    try:
        respuesta = ia.pedir(ayuda.armar_pedido(eppa, seccion, accion, current_user.id,
                                                  campo=request.form.get("campo"), repartir_seccion=completa,
                                                  proveedor=elegida), proveedor=elegida)
    except FaltaPlantilla as exc:
        return _render_seccion(eppa, seccion, errores=[str(exc)], ia_elegida=elegida)
    if completa:
        return _mostrar_partes(eppa, seccion, elegida, respuesta)
    return _mostrar_respuesta(eppa, seccion, accion, elegida, respuesta, _conversacion_inicial(respuesta))


def _mostrar_partes(eppa, seccion, elegida, respuesta):
    """W01: la propuesta completa, repartida en sus campos o filas. Sin «Pide un ajuste» (es para el texto)."""
    partes = None
    if respuesta.ok and respuesta.datos is not None:
        partes = repartir.partes(seccion.slug, respuesta.datos, ayuda.opciones_de(eppa, seccion), eppa["id"])
    return _render_seccion(eppa, seccion, respuesta_ia=respuesta, accion_ia="ideas", ia_elegida=elegida,
                           partes=partes, repartir_seccion=True,
                           ajuste={"manual": True} if respuesta.manual else None)


def _repartir_pegada(eppa, seccion):
    """W01: lo pegado desde Claude, ChatGPT o Gemini se valida con el esquema y se muestra repartido (sin JavaScript
    también: el formulario de pegar no usa fetch en este caso)."""
    elegida = ia.elegir("ideas", request.form.get("ia"))
    try:
        pedido = ayuda.armar_pedido(eppa, seccion, "ideas", current_user.id, repartir_seccion=True, proveedor=elegida)
    except FaltaPlantilla as exc:
        return _render_seccion(eppa, seccion, errores=[str(exc)], ia_elegida=elegida)
    respuesta = ia.recibir_respuesta(pedido, request.form.get("respuesta"), proveedor=request.form.get("ia"))
    if not respuesta.ok:
        # Se vuelve a ofrecer el prompt y el cuadro de pegar, con lo que falló: nada se reparte.
        respuesta = ia.Respuesta(ok=False, proveedor=respuesta.proveedor, manual=True, prompt=pedido.para_copiar(),
                                 aviso="La respuesta pegada no tiene el formato pedido: " + "; ".join(respuesta.errores)
                                       + ". Pide a la IA que lo corrija y pégala de nuevo.")
    return _mostrar_partes(eppa, seccion, elegida, respuesta)


def _conversacion_inicial(respuesta):
    """R03: con una respuesta automática, la conversación parte con ella (para «Pide un ajuste»)."""
    if respuesta.manual or not respuesta.ok or not respuesta.texto:
        return None
    return [{"role": "assistant", "content": respuesta.texto}]


def _mostrar_respuesta(eppa, seccion, accion, elegida, respuesta, conversacion, **extra):
    campo = request.form.get("campo")
    destino = ayuda.destino_de_ideas(eppa, seccion, campo, respuesta) if accion == "ideas" else None
    # W09a: en copiar y pegar, si hay un campo de destino, lo pegado vuelve a esta página con los botones. Para la
    # sección completa (W09e) vuelve con campo vacío, para que el prompt al pegar sea el mismo.
    llevar = None
    if respuesta.manual and accion == "ideas" and ayuda.destinos(eppa, seccion, campo):
        a = ayuda.campo_a_trabajar(eppa, seccion, campo)
        llevar = a.clave if a else ""
    return _render_seccion(eppa, seccion, respuesta_ia=respuesta, accion_ia=accion, ia_elegida=elegida,
                           destino_ideas=destino, llevar=llevar,
                           ajuste=_datos_ajuste(eppa, seccion, accion, elegida, respuesta, conversacion, **extra))


def _ideas_pegadas(eppa, seccion):
    """W09a: las ideas pegadas desde Claude, ChatGPT o Gemini para un campo vuelven con los botones de R02
    («Reemplazar», «Agregar al final», «Deshacer»). El destino se vuelve a calcular aquí: no se confía en el
    navegador. Se envían sin fetch, como en W01."""
    campo = request.form.get("campo")
    elegida = ia.elegir("ideas", request.form.get("ia"))
    try:
        pedido = ayuda.armar_pedido(eppa, seccion, "ideas", current_user.id, campo=campo, proveedor=elegida)
    except FaltaPlantilla as exc:
        return _render_seccion(eppa, seccion, errores=[str(exc)], ia_elegida=elegida)
    respuesta = ia.recibir_respuesta(pedido, request.form.get("respuesta"), proveedor=request.form.get("ia"))
    if not respuesta.ok:  # se vuelve a ofrecer el prompt y el cuadro de pegar, con lo que falló
        respuesta = ia.Respuesta(ok=False, proveedor=respuesta.proveedor, manual=True, prompt=pedido.para_copiar(),
                                 aviso=" ".join(respuesta.errores))
    return _mostrar_respuesta(eppa, seccion, "ideas", elegida, respuesta, None)


def _datos_ajuste(eppa, seccion, accion, elegida, respuesta, conversacion, privacidad=(), pendiente=""):
    """Lo que necesita el cuadro «Pide un ajuste» del panel (R03). En copiar y pegar, solo el aviso de que el
    ajuste se pide en esa IA. None si no corresponde (máximo 0 o respuesta sin texto)."""
    if respuesta.manual:
        return {"manual": True}
    maximo = ia.max_ajustes()
    if not conversacion or maximo == 0:
        return None
    usados = len(ayuda.ajustes_de(conversacion))
    return {"url": url_for("eppa.ajuste_ia", eppa_id=eppa["id"], slug=seccion.slug, accion=accion),
            "conversacion": json.dumps(conversacion, ensure_ascii=False), "campo": request.form.get("campo") or "",
            "ia": elegida, "anteriores": ayuda.ajustes_de(conversacion), "quedan": max(maximo - usados, 0),
            "privacidad": privacidad, "pendiente": pendiente}


# En un ajuste no hay prompt que copiar: se quita esa alternativa de los avisos de límite (C18).
_SIN_COPIAR = re.compile(r"\s*(?:O c|C)opia el prompt[^.]*\.")


@bp.post("/<int:eppa_id>/ia/<slug>/<accion>/ajuste")
@requiere_rol("profesor")
def ajuste_ia(eppa_id, slug, accion):
    """«Pide un ajuste» (R03): continúa la conversación con Groq. No guarda la sección (el cuadro está fuera de su
    formulario); el historial viaja en el formulario y en la BD queda solo el registro de uso."""
    eppa = exigir_responsable(eppa_id)
    seccion = _seccion_o_404(slug)
    if seccion.slug not in sec.LETRAS_IA or accion not in ayuda.ACCIONES:
        abort(404)
    if eppa["estado"] != "borrador":
        abort(403)
    elegida = ia.elegir(accion, request.form.get("ia"))
    conversacion = ayuda.leer_conversacion(request.form.get("conversacion"))
    ajuste = (request.form.get("ajuste") or "").strip()
    if not ia.es_automatico(elegida) or conversacion is None or not ajuste or len(ajuste) > ayuda.MAX_AJUSTE:
        abort(400)
    anterior = ia.Respuesta(ok=True, proveedor=elegida, texto=conversacion[-1]["content"])
    usados = len(ayuda.ajustes_de(conversacion))
    if usados >= ia.max_ajustes():  # el formulario ya no lo ofrece; el servidor lo revisa igual
        return _mostrar_respuesta(eppa, seccion, accion, elegida, anterior, conversacion)
    if not _confirmado_pii(eppa, seccion):
        hallazgos = privacidad.detectar("\n".join([*ayuda.ajustes_de(conversacion), ajuste]))
        if hallazgos:  # T28: el ajuste tampoco sale sin que el docente lo confirme
            return _mostrar_respuesta(eppa, seccion, accion, elegida, anterior, conversacion,
                                      privacidad=hallazgos, pendiente=ajuste)
    try:
        pedido = ayuda.armar_pedido(eppa, seccion, accion, current_user.id, campo=request.form.get("campo"))
    except FaltaPlantilla as exc:
        return _render_seccion(eppa, seccion, errores=[str(exc)], ia_elegida=elegida)
    pedido.versiones["ajuste"] = usados + 1
    nueva = [*conversacion, {"role": "user", "content": ajuste}]
    respuesta = ia.pedir(pedido, proveedor=elegida, conversacion=nueva)
    if respuesta.manual or not respuesta.ok:
        # C18 o tope diario: se avisa y sigue la respuesta anterior (no hay prompt que copiar para un ajuste).
        motivo = respuesta.aviso or " ".join(respuesta.errores) or "No se pudo hacer el ajuste."
        anterior.aviso = _SIN_COPIAR.sub("", motivo).strip() + " Intenta el ajuste más tarde."
        return _mostrar_respuesta(eppa, seccion, accion, elegida, anterior, conversacion)
    return _mostrar_respuesta(eppa, seccion, accion, elegida, respuesta,
                              [*nueva, {"role": "assistant", "content": respuesta.texto}])


def _guardar_respuesta_pegada(eppa, seccion, accion):
    try:
        pedido = ayuda.armar_pedido(eppa, seccion, accion, current_user.id, campo=request.form.get("campo"))
    except FaltaPlantilla as exc:
        respuesta = ia.Respuesta(ok=False, proveedor="claude", errores=[str(exc)])
    else:
        respuesta = ia.recibir_respuesta(pedido, request.form.get("respuesta"), proveedor=request.form.get("ia"))
    if request.accept_mimetypes.best == "application/json":
        return jsonify(respuesta.a_json())
    if respuesta.ok:
        flash(f"Respuesta de {ia.nombre_ia(respuesta.proveedor)} guardada: " + respuesta.texto, "info")
    else:
        flash(" ".join(respuesta.errores), "danger")
    return redirect(url_for("eppa.seccion", eppa_id=eppa["id"], slug=seccion.slug))


def _despues_de_guardar(eppa_id, seccion):
    destino = sec.siguiente(seccion) if request.form.get("seguir") else seccion
    flash("Guardado.", "success")
    return redirect(url_for("eppa.seccion", eppa_id=eppa_id, slug=destino.slug))


# --- Instrumentos de evaluación de K (I04) --------------------------------------------------------

def _evaluacion_o_404(eppa_id, evaluacion_id):
    ev = ins.evaluacion(eppa_id, evaluacion_id)
    if ev is None:
        abort(404)
    return ev


def _exigir_edicion_instrumento(eppa_id, evaluacion_id):
    """Solo el responsable, con la EPPA en borrador (403 si no); la evaluación debe ser de la EPPA (404)."""
    eppa = exigir_responsable(eppa_id)
    ev = _evaluacion_o_404(eppa_id, evaluacion_id)
    if eppa["estado"] != "borrador":
        abort(403)
    return eppa, ev


def _tipo_del_formulario():
    tipo = request.values.get("tipo", "")
    if tipo not in tipos_ins.TIPOS:
        abort(400)
    return tipo


def _render_instrumento(eppa, ev, respuesta_ia=None, tipo=None, privacidad=(), errores=(), status=200,
                        edicion=None, exigencia=None, ia_elegida="", modificacion=None, peticion_pegar=None):
    """`edicion`: el contenido que se está editando (sin guardar), si viene del formulario.
    `modificacion` (W05): {error, privacidad, peticion} del cuadro «Pedir una modificación»; `peticion_pegar`: la
    petición que viaja con la respuesta pegada de una modificación."""
    instrumento = ins.obtener(ev["id"])
    tipo = tipo or (instrumento["tipo"] if instrumento else tipos_ins.tipo_sugerido(ev["instrumento"]))
    oas = ins.oas(eppa["id"])
    return render_template(
        "eppa/instrumento.html", eppa=eppa, ev=ev, instrumento=instrumento, tipo=tipo,
        tipos=tipos_ins.NOMBRES, tipos_item=tipos_ins.TIPOS_ITEM, propositos=listas.PROPOSITOS,
        editable=eppa["estado"] == "borrador" and eppa["rol_eppa"] == "responsable",
        respuesta_ia=respuesta_ia, privacidad=privacidad, errores=errores,
        ias_ofrecidas=ia.ofrecidas(), ia_marcada=ia_elegida or ia.proveedor_de("instrumento"),
        edicion=edicion if edicion is not None else (instrumento["contenido"] if instrumento else None),
        exigencia=exigencia if exigencia is not None else (instrumento["exigencia"] if instrumento else 60),
        abrir_edicion=edicion is not None, escala=ins.escala(instrumento) if instrumento else None,
        texto=ins.texto_plano(instrumento) if instrumento else "",
        prompt_enviado=_prompt_enviado(eppa, "instrumento"), oas=oas,
        especificaciones=_especificaciones(instrumento, oas),
        versiones=ins.versiones(instrumento["id"]) if instrumento else [],
        modificacion=modificacion or {}, peticion_pegar=peticion_pegar, max_peticion=ins.MAX_PETICION,
        max_modificaciones=ia.max_ajustes(),
        quedan_modificaciones=_quedan_modificaciones(instrumento) if instrumento else 0), status


def _especificaciones(instrumento, oas):
    """W03: la tabla de especificaciones del instrumento guardado (None si no hay)."""
    if not instrumento:
        return None
    return especificaciones.calcular(instrumento["tipo"], instrumento["contenido"], oas, especificaciones.umbral())


def _prompt_enviado(eppa, accion):
    """R01: el prompt de `?sugerencia=` si es del docente y de esta EPPA (si no, vacío)."""
    return uso_ia.prompt_de(request.args.get("sugerencia"), current_user.id, eppa["id"], accion) or ""


@bp.get("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento")
@requiere_rol("profesor")
def instrumento(eppa_id, evaluacion_id):
    eppa = exigir_docente_de_eppa(eppa_id)  # codocentes y PIE ven y copian
    return _render_instrumento(eppa, _evaluacion_o_404(eppa_id, evaluacion_id))


@bp.post("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento/generar")
@requiere_rol("profesor")
def generar_instrumento(eppa_id, evaluacion_id):
    eppa, ev = _exigir_edicion_instrumento(eppa_id, evaluacion_id)
    tipo = _tipo_del_formulario()
    seccion = sec.POR_SLUG["k"]
    elegida = ia.elegir("instrumento", request.form.get("ia"))
    if not _confirmado_pii(eppa, seccion):
        hallazgos = ayuda.datos_de_estudiantes(eppa, seccion)
        if hallazgos:  # T28: no sale nada del colegio sin que el docente lo confirme
            return _render_instrumento(eppa, ev, tipo=tipo, privacidad=hallazgos, ia_elegida=elegida)
    try:
        pedido = ins.armar_pedido(eppa, ev, tipo, current_user.id, proveedor=elegida)
    except FaltaPlantilla as exc:
        return _render_instrumento(eppa, ev, tipo=tipo, errores=[str(exc)], ia_elegida=elegida)
    respuesta = ia.pedir(pedido, proveedor=elegida)
    if respuesta.manual:
        return _render_instrumento(eppa, ev, respuesta_ia=respuesta, tipo=tipo, ia_elegida=elegida)
    if respuesta.ok:
        ins.guardar(eppa_id, ev["id"], tipo, respuesta.datos, current_user.id, "ia", respuesta.sugerencia_id)
        flash("Instrumento creado. Revísalo y ajústalo antes de usarlo.", "success")
        if respuesta.aviso:
            flash(respuesta.aviso, "warning")
        return redirect(url_for("eppa.instrumento", eppa_id=eppa_id, evaluacion_id=ev["id"],
                                sugerencia=respuesta.sugerencia_id))
    # Groq respondió, pero ni al reintentar cumplió el formato: se ofrece llevar el prompt a otra IA.
    manual = ia.Respuesta(ok=False, proveedor=elegida, manual=True, prompt=pedido.para_copiar(),
                          destinos=ia.de_copiar(),
                          aviso="El copiloto no logró armar el instrumento con el formato esperado ("
                                + "; ".join(respuesta.errores[:2]) + "). Copia el prompt y pégalo en otra IA.")
    return _render_instrumento(eppa, ev, respuesta_ia=manual, tipo=tipo, ia_elegida=elegida)


@bp.post("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento/respuesta")
@requiere_rol("profesor")
def guardar_instrumento_pegado(eppa_id, evaluacion_id):
    eppa, ev = _exigir_edicion_instrumento(eppa_id, evaluacion_id)
    tipo = _tipo_del_formulario()
    destino = url_for("eppa.instrumento", eppa_id=eppa_id, evaluacion_id=ev["id"])
    proveedor = ia.elegir("instrumento", request.form.get("ia"))
    origen, respuesta = "pegada", None
    try:
        if request.form.get("peticion") is not None:  # W05: respuesta a «Pedir una modificación»
            origen = "modificacion"
            pedido, respuesta, tipo = _pedido_modificacion_pegada(eppa, ev, proveedor, tipo)
        else:
            pedido = ins.armar_pedido(eppa, ev, tipo, current_user.id, proveedor=proveedor)
    except FaltaPlantilla as exc:
        respuesta = ia.Respuesta(ok=False, proveedor="claude", errores=[str(exc)])
    if respuesta is None:
        respuesta = ia.recibir_respuesta(pedido, request.form.get("respuesta"), proveedor=request.form.get("ia"))
    if respuesta.ok:
        ins.guardar(eppa_id, ev["id"], tipo, respuesta.datos, current_user.id, origen, respuesta.sugerencia_id)
    if request.accept_mimetypes.best == "application/json":
        datos = {**respuesta.a_json(), "texto": "Instrumento guardado." if respuesta.ok else ""}
        return jsonify({**datos, "redirigir": destino} if respuesta.ok else datos)
    if respuesta.ok:
        flash("Instrumento guardado. Revísalo y ajústalo antes de usarlo.", "success")
    else:
        flash("No se pudo guardar el instrumento: " + " ".join(respuesta.errores), "danger")
    return redirect(destino)


def _peticion(texto):
    """La petición de «Pedir una modificación» (W05), o None si está vacía o es demasiado larga."""
    texto = (texto or "").strip()
    return texto if texto and len(texto) <= ins.MAX_PETICION else None


def _quedan_modificaciones(instrumento):
    return max(ia.max_ajustes() - ins.modificaciones_seguidas(instrumento["id"]), 0)


def _pedido_modificacion_pegada(eppa, ev, proveedor, tipo):
    """(pedido, None, tipo del instrumento) para validar y registrar lo pegado de una modificación, o
    (None, Respuesta con el error, tipo)."""
    instrumento = ins.obtener(ev["id"])
    peticion = _peticion(request.form.get("peticion"))
    if instrumento is None or peticion is None:
        return None, ia.Respuesta(ok=False, proveedor="claude", errores=["Falta la petición de la modificación."]), tipo
    if not _quedan_modificaciones(instrumento):
        return None, ia.Respuesta(ok=False, proveedor="claude", errores=[
            "Llegaste al máximo de modificaciones seguidas: vuelve a crear el instrumento o edítalo a mano."]), tipo
    pedido, _ = ins.armar_modificacion(eppa, ev, instrumento, peticion, current_user.id,
                                       ins.modificaciones_seguidas(instrumento["id"]) + 1, proveedor=proveedor)
    return pedido, None, instrumento["tipo"]


@bp.post("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento/modificar")
@requiere_rol("profesor")
def modificar_instrumento(eppa_id, evaluacion_id):
    """«Pedir una modificación» (W05): el prompt original, el JSON vigente y la petición. Con los controles de
    R03: privacidad, términos excluidos, citas, cupo, registro (ajuste = n) y máximo de `ia_max_ajustes`."""
    eppa, ev = _exigir_edicion_instrumento(eppa_id, evaluacion_id)
    instrumento = ins.obtener(ev["id"])
    if instrumento is None:
        abort(404)
    elegida = ia.elegir("instrumento", request.form.get("ia"))
    texto = (request.form.get("peticion") or "").strip()
    peticion = _peticion(texto)
    if peticion is None:
        return _render_instrumento(eppa, ev, ia_elegida=elegida, modificacion={
            "error": f"Escribe qué quieres cambiar (hasta {ins.MAX_PETICION} caracteres).",
            "peticion": texto[:ins.MAX_PETICION]})
    if not _quedan_modificaciones(instrumento):  # el formulario ya no se ofrece; el servidor lo revisa igual
        return _render_instrumento(eppa, ev, ia_elegida=elegida)
    seccion = sec.POR_SLUG["k"]
    if not _confirmado_pii(eppa, seccion):
        hallazgos = ayuda.datos_de_estudiantes(eppa, seccion) + privacidad.detectar(peticion)
        if hallazgos:  # T28: ni la EPPA ni la petición salen sin que el docente lo confirme
            return _render_instrumento(eppa, ev, ia_elegida=elegida,
                                       modificacion={"privacidad": hallazgos, "peticion": peticion})
    try:
        pedido, conversacion = ins.armar_modificacion(
            eppa, ev, instrumento, peticion, current_user.id,
            ins.modificaciones_seguidas(instrumento["id"]) + 1, proveedor=elegida)
    except FaltaPlantilla as exc:
        return _render_instrumento(eppa, ev, errores=[str(exc)], ia_elegida=elegida)
    respuesta = ia.pedir(pedido, proveedor=elegida, conversacion=conversacion)
    if respuesta.manual:  # copiar y pegar, o Groq no disponible: la petición viaja con lo pegado
        return _render_instrumento(eppa, ev, respuesta_ia=respuesta, ia_elegida=elegida, peticion_pegar=peticion)
    if respuesta.ok:
        ins.guardar(eppa_id, ev["id"], instrumento["tipo"], respuesta.datos, current_user.id, "modificacion",
                    respuesta.sugerencia_id)
        flash("Instrumento modificado y guardado como una versión nueva. Revísalo antes de usarlo.", "success")
        if respuesta.aviso:
            flash(respuesta.aviso, "warning")
        return redirect(url_for("eppa.instrumento", eppa_id=eppa_id, evaluacion_id=ev["id"],
                                sugerencia=respuesta.sugerencia_id))
    return _render_instrumento(eppa, ev, ia_elegida=elegida, modificacion={
        "error": "No se pudo hacer la modificación (" + "; ".join(respuesta.errores[:2]) + "). Prueba de nuevo, "
                 "con otras palabras, o edítalo a mano.", "peticion": peticion})


@bp.get("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento/version/<int:numero>")
@requiere_rol("profesor")
def version_instrumento(eppa_id, evaluacion_id, numero):
    """W05: una versión guardada, de solo lectura. El responsable puede volver a ella."""
    eppa = exigir_docente_de_eppa(eppa_id)
    ev = _evaluacion_o_404(eppa_id, evaluacion_id)
    instrumento = ins.obtener(ev["id"])
    v = ins.version(instrumento["id"], numero) if instrumento else None
    if v is None:
        abort(404)
    return render_template("eppa/instrumento_version.html", eppa=eppa, ev=ev, instrumento=instrumento, v=v,
                           tipos=tipos_ins.NOMBRES, tipos_item=tipos_ins.TIPOS_ITEM,
                           editable=eppa["estado"] == "borrador" and eppa["rol_eppa"] == "responsable")


@bp.post("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento/version/<int:numero>/restaurar")
@requiere_rol("profesor")
def restaurar_instrumento(eppa_id, evaluacion_id, numero):
    eppa, ev = _exigir_edicion_instrumento(eppa_id, evaluacion_id)
    nueva = ins.restaurar(ev["id"], numero, current_user.id)
    if nueva is None:
        abort(404)
    flash(f"Volviste a la versión {numero}: quedó guardada como versión {nueva}.", "success")
    return redirect(url_for("eppa.instrumento", eppa_id=eppa_id, evaluacion_id=ev["id"]))


@bp.post("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento")
@requiere_rol("profesor")
def editar_instrumento(eppa_id, evaluacion_id):
    """Guarda la edición (I05). «Agregar» y «Quitar» solo cambian lo que se ve: se guarda con «Guardar»."""
    eppa, ev = _exigir_edicion_instrumento(eppa_id, evaluacion_id)
    instrumento = ins.obtener(ev["id"])
    if instrumento is None:
        abort(404)
    tipo = instrumento["tipo"]
    contenido, errores = ins.desde_formulario(tipo, request.form)
    exigencia_texto = request.form.get("exigencia", "")
    accion = request.form.get("accion", "guardar")
    if accion == "agregar":
        ins.agregar_fila(tipo, contenido)
        return _render_instrumento(eppa, ev, edicion=contenido, exigencia=exigencia_texto)
    if accion.startswith("borrar:") and accion[7:].isdigit():
        ins.quitar_fila(tipo, contenido, int(accion[7:]))
        return _render_instrumento(eppa, ev, edicion=contenido, exigencia=exigencia_texto)
    exigencia = ins.leer_exigencia(exigencia_texto)
    if exigencia is None:
        errores.append("La exigencia debe ser un número entre 1 y 99 (%).")
    if not errores:
        errores = tipos_ins.validar(tipo, contenido, ins.codigos(eppa_id))
    if errores:
        return _render_instrumento(eppa, ev, errores=errores, status=422, edicion=contenido,
                                   exigencia=exigencia_texto)
    nueva = ins.actualizar(ev["id"], contenido, exigencia, current_user.id)
    flash(f"Instrumento guardado como versión {nueva}." if nueva else "No había cambios que guardar.",
          "success" if nueva else "info")
    return redirect(url_for("eppa.instrumento", eppa_id=eppa_id, evaluacion_id=ev["id"]))


@bp.get("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento/imprimir")
@requiere_rol("profesor")
def imprimir_instrumento(eppa_id, evaluacion_id):
    """Vista para imprimir o guardar como PDF (I06): hoja del estudiante, y pauta y escala para el docente."""
    eppa = exigir_docente_de_eppa(eppa_id)
    ev = _evaluacion_o_404(eppa_id, evaluacion_id)
    instrumento = ins.obtener(ev["id"])
    if instrumento is None:
        abort(404)
    return render_template("eppa/instrumento_imprimir.html", eppa=eppa, ev=ev, instrumento=instrumento,
                           tipos_item=tipos_ins.TIPOS_ITEM, escala=ins.escala(instrumento),
                           especificaciones=_especificaciones(instrumento, ins.oas(eppa_id)))


@bp.get("/<int:eppa_id>/k/<int:evaluacion_id>/instrumento.docx")
@requiere_rol("profesor")
def descargar_instrumento(eppa_id, evaluacion_id):
    """W04: el instrumento en Word. Lo descarga quien lo ve (responsable, codocentes y PIE)."""
    eppa = exigir_docente_de_eppa(eppa_id)
    ev = _evaluacion_o_404(eppa_id, evaluacion_id)
    instrumento = ins.obtener(ev["id"])
    if instrumento is None:
        abort(404)
    oas = ins.oas(eppa_id)
    contenido = word_instrumento.armar(eppa, instrumento, oas, _especificaciones(instrumento, oas),
                                       ins.escala(instrumento))
    # send_file pone filename= en ASCII y filename*=UTF-8'' con las tildes y la ñ.
    return send_file(io.BytesIO(contenido), as_attachment=True, mimetype=word_instrumento.MIME,
                     download_name=word_instrumento.nombre_archivo(instrumento["titulo"]))
