"""Cerrar y reabrir una EPPA (T31, C20).

Solo el responsable cierra o reabre. Para cerrar, las secciones obligatorias deben estar
completas (los chequeos que bloquean, T29) y debe haber al menos una revisión de alineación (T30).
Cerrar sube version_edicion, así que una pestaña abierta deja de autoguardar y avisa que está cerrada.
"""
from ..db import ejecutar
from . import chequeos as chq
from . import secciones as sec

SIN_REVISION = "Falta la revisión de alineación: pídela en esta misma página."


def motivos(eppa):
    """Lo que impide cerrar la EPPA (lista vacía si se puede cerrar)."""
    lista = [f"{sec.POR_SLUG[c['seccion']].paso}: {c['mensaje']}" for c in chq.chequear(eppa) if c["bloquea"]]
    if eppa.get("revision_en") is None:
        lista.append(SIN_REVISION)
    return lista


def cerrar(eppa_id, usuario_id):
    """True si pasó de borrador a cerrada (False si ya estaba cerrada)."""
    return ejecutar("UPDATE eppa SET estado = 'cerrada', actualizado_por = %s, "
                    "version_edicion = version_edicion + 1 WHERE id = %s AND estado = 'borrador'",
                    (usuario_id, eppa_id)) == 1


def reabrir(eppa_id, usuario_id):
    """True si pasó de cerrada a borrador (False si ya estaba en borrador)."""
    return ejecutar("UPDATE eppa SET estado = 'borrador', actualizado_por = %s, "
                    "version_edicion = version_edicion + 1 WHERE id = %s AND estado = 'cerrada'",
                    (usuario_id, eppa_id)) == 1
