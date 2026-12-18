"""Profesores por especialidad (P01): qué especialidades tiene cada usuario y qué filtro se le aplica.

El filtro decide qué asignaturas y cursos ve en «Nuevo plan anual» y a quién encuentra al buscar
codocentes. `None` significa «ve todo» (el admin, salvo que use «Ver como»).
"""
from typing import NamedTuple

from .db import consultar


class Filtro(NamedTuple):
    especialidades: frozenset
    todos_los_cursos: bool  # tiene una especialidad de Formación General


def especialidades_de(usuario_id):
    return consultar(
        "SELECT e.id, e.nombre, e.clase FROM usuario_especialidad ue "
        "JOIN especialidad e ON e.id = ue.especialidad_id WHERE ue.usuario_id = %s ORDER BY e.nombre",
        (usuario_id,))


def asignar(cur, usuario_id, especialidad_ids):
    """Reemplaza las especialidades del usuario, dentro de la transacción del llamador."""
    cur.execute("DELETE FROM usuario_especialidad WHERE usuario_id = %s", (usuario_id,))
    for eid in dict.fromkeys(especialidad_ids):
        cur.execute("INSERT INTO usuario_especialidad (usuario_id, especialidad_id) VALUES (%s, %s)",
                    (usuario_id, eid))


def _filtro(filas):
    return Filtro(frozenset(f["id"] for f in filas),
                  any(f["clase"] == "formacion_general" for f in filas))


def filtro_vista(usuario, ver_como=None):
    """Filtro del usuario. El admin ve todo, salvo que elija «Ver como» una especialidad existente."""
    if usuario.tiene_rol("admin"):
        if not ver_como:
            return None
        filas = consultar("SELECT id, clase FROM especialidad WHERE id = %s", (ver_como,))
        return _filtro(filas) if filas else None
    return _filtro(especialidades_de(usuario.id))
