"""Codocencia (T22): el responsable agrega o quita codocentes y docentes PIE, que leen y
revisan la EPPA pero no la editan (T22b).

Solo se pueden agregar usuarios activos con rol profesor (un docente PIE o de otra
especialidad también necesita ese rol). El responsable no se quita ni se cambia aquí.
"""
from ..db import consultar, consultar_uno, ejecutar

ROLES_AGREGABLES = {"codocente": "Codocente", "pie": "PIE"}
MIN_BUSQUEDA = 2


def _escapar_like(texto):
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def buscar(eppa_id, q):
    """Profesores activos que no son docentes de la EPPA, por nombre o correo (máx. 20)."""
    patron = "%" + _escapar_like(q) + "%"
    return consultar(
        "SELECT u.id, u.nombre, u.email FROM usuario u "
        "JOIN usuario_rol ur ON ur.usuario_id = u.id JOIN rol r ON r.id = ur.rol_id AND r.codigo = 'profesor' "
        "WHERE u.activo AND (u.nombre LIKE %s OR u.email LIKE %s) "
        "AND u.id NOT IN (SELECT usuario_id FROM eppa_docente WHERE eppa_id = %s) "
        "ORDER BY u.nombre LIMIT 20", (patron, patron, eppa_id))


def listar(eppa_id):
    return consultar("SELECT u.id, u.nombre, u.email, d.rol_eppa FROM eppa_docente d "
                     "JOIN usuario u ON u.id = d.usuario_id WHERE d.eppa_id = %s "
                     "ORDER BY d.rol_eppa = 'responsable' DESC, u.nombre", (eppa_id,))


def agregar(eppa_id, usuario_id, rol):
    """True si se agregó; False si el usuario o el rol no son válidos o ya es docente."""
    if rol not in ROLES_AGREGABLES or not usuario_id:
        return False
    if not buscar_profesor_disponible(eppa_id, usuario_id):
        return False
    ejecutar("INSERT IGNORE INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, %s)",
             (eppa_id, usuario_id, rol))
    return True


def buscar_profesor_disponible(eppa_id, usuario_id):
    return consultar_uno(
        "SELECT u.id FROM usuario u JOIN usuario_rol ur ON ur.usuario_id = u.id "
        "JOIN rol r ON r.id = ur.rol_id AND r.codigo = 'profesor' "
        "WHERE u.id = %s AND u.activo "
        "AND u.id NOT IN (SELECT usuario_id FROM eppa_docente WHERE eppa_id = %s)", (usuario_id, eppa_id))


def quitar(eppa_id, usuario_id):
    """True si se quitó (nunca al responsable)."""
    return ejecutar("DELETE FROM eppa_docente WHERE eppa_id = %s AND usuario_id = %s "
                    "AND rol_eppa <> 'responsable'", (eppa_id, usuario_id)) == 1
