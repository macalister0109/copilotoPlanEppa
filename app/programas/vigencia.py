"""Vigencia de programas (T19).

Regla: un solo programa vigente por asignatura/módulo. Los módulos de un programa son los
de sus tramos. Marcar uno como vigente desmarca, en la misma transacción, a todo otro
programa vigente que tenga tramos de alguno de esos módulos.

El selector de OA (planes anuales T20, sección F de la EPPA T24) usa
`objetivos_disponibles`: los objetivos de tramos aprobados del programa del plan o, si no
se indica, del programa vigente. Nunca mezcla versiones.
"""
from ..db import consultar, consultar_uno, transaccion


class NoSePuede(Exception):
    pass


def _modulos(cur, programa_id):
    cur.execute("SELECT DISTINCT asignatura_modulo_id AS id FROM programa_tramo "
                "WHERE programa_id = %s", (programa_id,))
    return [f["id"] for f in cur.fetchall()]


def marcar_vigente(programa_id):
    """Devuelve (títulos desmarcados, nombres de módulos que quedaron sin programa vigente)."""
    with transaccion() as cur:
        cur.execute("SELECT id FROM programa WHERE id = %s FOR UPDATE", (programa_id,))
        cur.execute("SELECT COUNT(*) AS n FROM programa_tramo "
                    "WHERE programa_id = %s AND estado = 'aprobado'", (programa_id,))
        if cur.fetchone()["n"] == 0:
            raise NoSePuede("Para marcarlo como vigente, el programa necesita al menos un tramo "
                            "aprobado: si no, los planes no tendrían OA que elegir.")
        cur.execute(
            "SELECT DISTINCT p.id, p.titulo FROM programa p "
            "JOIN programa_tramo t ON t.programa_id = p.id "
            "WHERE p.vigente AND p.id <> %s AND t.asignatura_modulo_id IN ("
            "  SELECT asignatura_modulo_id FROM programa_tramo WHERE programa_id = %s) "
            "FOR UPDATE", (programa_id, programa_id))
        otros = cur.fetchall()
        for o in otros:
            cur.execute("UPDATE programa SET vigente = FALSE WHERE id = %s", (o["id"],))
        cur.execute("UPDATE programa SET vigente = TRUE WHERE id = %s", (programa_id,))

        # Módulos de los desmarcados que ningún programa vigente cubre ahora.
        huerfanos = []
        for o in otros:
            for m in _modulos(cur, o["id"]):
                cur.execute(
                    "SELECT 1 AS si FROM programa p JOIN programa_tramo t ON t.programa_id = p.id "
                    "WHERE p.vigente AND t.asignatura_modulo_id = %s LIMIT 1", (m,))
                if not cur.fetchone():
                    cur.execute("SELECT nombre FROM asignatura_modulo WHERE id = %s", (m,))
                    huerfanos.append(cur.fetchone()["nombre"])
    return [o["titulo"] for o in otros], sorted(set(huerfanos))


def quitar_vigencia(programa_id):
    with transaccion() as cur:
        cur.execute("UPDATE programa SET vigente = FALSE WHERE id = %s", (programa_id,))


def programa_vigente(asignatura_modulo_id):
    fila = consultar_uno(
        "SELECT p.id FROM programa p JOIN programa_tramo t ON t.programa_id = p.id "
        "WHERE p.vigente AND t.asignatura_modulo_id = %s LIMIT 1", (asignatura_modulo_id,))
    return fila["id"] if fila else None


def objetivos_disponibles(asignatura_modulo_id, programa_id=None):
    """OA de tramos aprobados del programa indicado (el del plan) o del vigente."""
    if programa_id is None:
        programa_id = programa_vigente(asignatura_modulo_id)
        if programa_id is None:
            return []
    return consultar(
        "SELECT o.id, o.codigo, o.tipo, o.texto, o.unidad, t.programa_id FROM objetivo o "
        "JOIN programa_tramo t ON t.id = o.tramo_id "
        "WHERE t.programa_id = %s AND t.estado = 'aprobado' AND o.asignatura_modulo_id = %s "
        "ORDER BY t.pagina_desde, t.id, o.orden", (programa_id, asignatura_modulo_id))
