"""Comentarios por sección (T22c): codocentes y PIE comentan para que el responsable sepa qué
mejorar (solo él edita, T22b). Cualquier docente de la EPPA comenta, también si está cerrada;
el responsable marca un comentario como resuelto (o lo reabre) y cada autor borra los suyos.
"""
from ..db import consultar, consultar_uno, ejecutar

MAX_TEXTO = 2000


def texto_valido(texto):
    texto = (texto or "").strip()
    return texto if 0 < len(texto) <= MAX_TEXTO else None


def agregar(eppa_id, seccion_slug, autor_id, texto):
    ejecutar("INSERT INTO eppa_comentario (eppa_id, seccion, autor_id, texto) VALUES (%s, %s, %s, %s)",
             (eppa_id, seccion_slug, autor_id, texto))


def de_seccion(eppa_id, seccion_slug):
    return consultar(
        "SELECT c.id, c.autor_id, c.texto, c.resuelto, c.creado_en, u.nombre AS autor "
        "FROM eppa_comentario c JOIN usuario u ON u.id = c.autor_id "
        "WHERE c.eppa_id = %s AND c.seccion = %s ORDER BY c.resuelto, c.creado_en, c.id",
        (eppa_id, seccion_slug))


def pendientes_por_seccion(eppa_id):
    return {f["seccion"]: f["n"] for f in consultar(
        "SELECT seccion, COUNT(*) AS n FROM eppa_comentario WHERE eppa_id = %s AND NOT resuelto "
        "GROUP BY seccion", (eppa_id,))}


def pendientes_del_usuario(usuario_id):
    """{eppa_id: comentarios sin resolver} de las EPPA donde el usuario es docente ("Mis EPPA")."""
    return {f["eppa_id"]: f["n"] for f in consultar(
        "SELECT c.eppa_id, COUNT(*) AS n FROM eppa_comentario c "
        "JOIN eppa_docente d ON d.eppa_id = c.eppa_id AND d.usuario_id = %s "
        "WHERE NOT c.resuelto GROUP BY c.eppa_id", (usuario_id,))}


def obtener(comentario_id, eppa_id):
    """El comentario, solo si es de esta EPPA (si no, None → 404)."""
    return consultar_uno("SELECT id, seccion, autor_id, resuelto FROM eppa_comentario "
                         "WHERE id = %s AND eppa_id = %s", (comentario_id, eppa_id))


def alternar_resuelto(comentario_id):
    ejecutar("UPDATE eppa_comentario SET resuelto = NOT resuelto WHERE id = %s", (comentario_id,))


def borrar(comentario_id, autor_id):
    ejecutar("DELETE FROM eppa_comentario WHERE id = %s AND autor_id = %s", (comentario_id, autor_id))
