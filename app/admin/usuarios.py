"""Vistas de gestión de usuarios (solo admin): /admin/usuarios…"""
from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..auth.modelo import ROLES
from ..permisos import requiere_rol
from . import bp
from . import modelo_usuarios as m

FORM_VACIO = {"nombre": "", "email": "", "usuario": "", "roles": ["profesor"], "activo": True,
              "especialidades": [], "tutor_de": []}


def _render_listado(form=None, errores=(), codigo=200):
    return render_template(
        "admin/usuarios.html", usuarios=m.listar_usuarios(), form=form or FORM_VACIO,
        errores=errores, roles=ROLES, especialidades=m.opciones_especialidad(),
        cursos_tutoria=m.tutorias.opciones(),
    ), codigo


@bp.get("/usuarios")
@requiere_rol("admin")
def usuarios():
    return _render_listado()


@bp.post("/usuarios")
@requiere_rol("admin")
def crear_usuario():
    datos, errores = m.validar_formulario(request.form)
    if errores:
        return _render_listado(form=datos, errores=errores)
    m.crear(datos)
    flash(f"Usuario creado: {datos['email']}", "success")
    return redirect(url_for("admin.usuarios"))


@bp.route("/usuarios/<int:usuario_id>", methods=["GET", "POST"])
@requiere_rol("admin")
def editar_usuario(usuario_id):
    usuario = m.obtener(usuario_id)
    if usuario is None:
        abort(404)
    errores = []
    form = usuario
    if request.method == "POST":
        form, errores = m.validar_formulario(request.form, usuario_id=usuario_id)
        if usuario_id == current_user.id and (not form["activo"] or "admin" not in form["roles"]):
            errores.append("No puedes desactivarte ni quitarte el rol de administrador.")
        if not errores:
            m.actualizar(usuario_id, form, clave_temporal=usuario_id != current_user.id)
            flash(f"Usuario actualizado: {form['email']}", "success")
            return redirect(url_for("admin.usuarios"))
    return render_template(
        "admin/usuario_editar.html", usuario=usuario, form=form, errores=errores,
        roles=ROLES, especialidades=m.opciones_especialidad(usuario_id),
        cursos_tutoria=m.tutorias.opciones(usuario_id),
    )


@bp.get("/usuarios/importar")
@requiere_rol("admin")
def importar_usuarios():
    return render_template("admin/usuarios_importar.html")


@bp.post("/usuarios/importar")
@requiere_rol("admin")
def importar_usuarios_post():
    archivo = request.files.get("archivo")
    if request.form.get("confirmar"):
        texto = request.form.get("contenido", "")
    elif archivo and archivo.filename:
        texto = m.decodificar(archivo.read())
    else:
        flash("Sube un archivo CSV.", "warning")
        return render_template("admin/usuarios_importar.html")

    try:
        filas = m.analizar_csv(texto)
    except m.ErrorCSV as e:
        flash(str(e), "danger")
        return render_template("admin/usuarios_importar.html")

    if request.form.get("confirmar"):
        creados = m.importar(filas)
        return render_template("admin/usuarios_importados.html", creados=creados,
                               omitidas=[f for f in filas if f["errores"]])
    return render_template("admin/usuarios_importar.html", filas=filas, contenido=texto,
                           validas=sum(1 for f in filas if not f["errores"]),
                           con_errores=sum(1 for f in filas if f["errores"]))
