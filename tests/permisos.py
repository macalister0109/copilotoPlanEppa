"""Tabla única de rutas × roles. Cada ticket que agrega rutas las suma aquí (spec sección 5).

Formato: (método, ruta, roles_permitidos[, códigos_de_éxito]). `None` = pública (sin login).
TODOS = cualquier usuario autenticado. Si no se indican códigos de éxito, se espera 200.
"""
TODOS = ("profesor", "admin")

RUTAS = [
    ("GET", "/salud", None),
    ("GET", "/", TODOS),
    ("POST", "/auth/logout", TODOS, {302}),
    ("GET", "/admin/", ("admin",)),
    # T07 – usuarios (solo admin). Los POST sin datos re-muestran el formulario con errores.
    ("GET", "/admin/usuarios", ("admin",)),
    ("POST", "/admin/usuarios", ("admin",)),
    ("GET", "/admin/usuarios/importar", ("admin",)),
    ("POST", "/admin/usuarios/importar", ("admin",)),
    # Id inexistente: el admin recibe 404; los demás, 403 antes de buscar el registro.
    ("GET", "/admin/usuarios/999999", ("admin",), {404}),
    # P05 – «Ver como» del admin: guarda la vista en la sesión y vuelve a la página.
    ("POST", "/admin/vista", ("admin",), {302}),
    # T08 – catálogos (solo admin, S8)
    ("GET", "/admin/especialidades", ("admin",)),
    ("POST", "/admin/especialidades", ("admin",)),
    ("POST", "/admin/especialidades/999999", ("admin",), {404}),
    ("GET", "/admin/asignaturas", ("admin",)),
    ("POST", "/admin/asignaturas", ("admin",)),
    ("GET", "/admin/asignaturas/999999", ("admin",), {404}),
    ("GET", "/admin/cursos", ("admin",)),
    ("POST", "/admin/cursos", ("admin",)),
    ("POST", "/admin/cursos/999999/borrar", ("admin",), {404}),
]


def normalizar(rutas=None):
    """Devuelve tuplas (método, ruta, permitidos, códigos_ok)."""
    return [(r[0], r[1], r[2], r[3] if len(r) > 3 else {200}) for r in (rutas or RUTAS)]
