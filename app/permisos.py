"""Control de acceso por rol.

- `@requiere_rol("admin")`: exige sesión (302 a login) y alguno de los roles (403).
- Para recursos de otro usuario (EPPA, planes) se responde 404, no 403, para no revelar
  qué ids existen (ver los helpers de cada módulo).
"""
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def requiere_rol(*roles):
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(*args, **kwargs):
            if not current_user.tiene_rol(*roles):
                abort(403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador
