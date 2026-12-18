"""Profesor tutor (U02): cada curso tiene un tutor, que planifica la Orientación de su nivel (U03)."""
from datetime import date

from .db import consultar


def etiqueta(curso):
    return f"{curso['nivel']}° {curso['letra']} {curso['anio']}"


def opciones(usuario_id=None):
    """Cursos para «Tutor de»: los del año actual y siguientes, más los que el usuario ya tutora.
    Cada uno trae el tutor actual (`tutor_id`, `tutor`)."""
    return consultar(
        "SELECT c.id, c.anio, c.nivel, c.letra, c.tutor_id, u.nombre AS tutor FROM curso c "
        "LEFT JOIN usuario u ON u.id = c.tutor_id "
        "WHERE c.anio >= %s OR c.tutor_id = %s ORDER BY c.anio, c.nivel, c.letra",
        (date.today().year, usuario_id or 0))


def de_usuario(usuario_id):
    return consultar("SELECT id, anio, nivel, letra FROM curso WHERE tutor_id = %s "
                     "ORDER BY anio, nivel, letra", (usuario_id,))


def del_anio(usuario_id, anio):
    """Cursos que el usuario tutora en ese año (U03)."""
    return consultar("SELECT id, nivel, letra FROM curso WHERE tutor_id = %s AND anio = %s "
                     "ORDER BY nivel, letra", (usuario_id, anio))


def nivel_coincide(nivel_asignatura, nivel_curso):
    """«3° medio» calza con nivel 3; «3° y 4° medio», con 3 y 4."""
    return f"{nivel_curso}°" in (nivel_asignatura or "")


def validar(valores, usuario_id=None):
    """Devuelve (ids de cursos, errores). Un curso con otro tutor es un error."""
    por_id = {c["id"]: c for c in opciones(usuario_id)}
    ids, errores = [], []
    for v in dict.fromkeys(valores):
        curso = por_id.get(int(v)) if (v or "").strip().isdigit() else None
        if curso is None:
            if "Elige cursos válidos para la tutoría." not in errores:
                errores.append("Elige cursos válidos para la tutoría.")
        elif curso["tutor_id"] and curso["tutor_id"] != usuario_id:
            errores.append(f"{etiqueta(curso)} ya tiene tutor: {curso['tutor']}.")
        else:
            ids.append(curso["id"])
    return ids, errores


def asignar(cur, usuario_id, curso_ids):
    """Deja al usuario como tutor solo de esos cursos, dentro de la transacción del llamador.
    No le quita el curso a otro tutor (lo evita la condición del UPDATE)."""
    cur.execute("UPDATE curso SET tutor_id = NULL WHERE tutor_id = %s", (usuario_id,))
    for curso_id in curso_ids:
        cur.execute("UPDATE curso SET tutor_id = %s WHERE id = %s AND tutor_id IS NULL",
                    (usuario_id, curso_id))
