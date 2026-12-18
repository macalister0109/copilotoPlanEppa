"""Acuerdo de alcance de la EPPA (correcciones IA, T01).

Lo escribe el docente responsable ("esta unidad no incluye bases de datos") y viaja en DATOS de todas
las tareas de IA. Los términos excluidos sirven para revisar la respuesta de la IA: si los menciona,
se reintenta una vez. Los comentarios de codocentes NO cambian lo que propone el copiloto: solo este
acuerdo, aprobado por el responsable.

No sube `version_edicion`: no es contenido del formato oficial y así no choca con el autoguardado.
"""
from ..db import consultar_uno, ejecutar
from ..services import terminos_alcance

MAX_ACUERDO = 2000


def leer(form):
    """(acuerdo, términos, errores) desde el formulario. Sin términos escritos, se sugieren."""
    acuerdo = (form.get("acuerdo_alcance") or "").strip()
    if len(acuerdo) > MAX_ACUERDO:
        return None, None, [f"El acuerdo es muy largo: máximo {MAX_ACUERDO} caracteres."]
    terminos = terminos_alcance.leer_lista(form.get("terminos_excluidos"))
    if acuerdo and not terminos:
        terminos = terminos_alcance.sugerir(acuerdo)
    return acuerdo or None, terminos if acuerdo else [], []


def guardar(eppa_id, acuerdo, terminos):
    """True si la EPPA está en borrador (y quedó con este acuerdo). MariaDB cuenta 0 filas cuando
    nada cambia, así que un 0 solo significa «cerrada» si la EPPA ya no está en borrador."""
    if ejecutar("UPDATE eppa SET acuerdo_alcance = %s, terminos_excluidos = %s "
                "WHERE id = %s AND estado = 'borrador'",
                (acuerdo, "\n".join(terminos) or None, eppa_id)) == 1:
        return True
    return consultar_uno("SELECT id FROM eppa WHERE id = %s AND estado = 'borrador'", (eppa_id,)) is not None


def terminos(eppa):
    """Lista de términos excluidos de la EPPA (vacía si no hay acuerdo)."""
    if not eppa.get("acuerdo_alcance"):
        return []
    return terminos_alcance.leer_lista(eppa.get("terminos_excluidos"))
