"""Glosario del modelo (R05, R06): términos con su definición y las secciones de la EPPA donde ayudan.

Las definiciones las carga el admin con los textos del modelo marista; nunca se inventan ni se generan con IA.
Un término inactivo o sin definición no se muestra al docente."""
from .db import consultar


def de_seccion(slug):
    """Términos activos y definidos relacionados con la sección `slug`, en su orden."""
    return consultar(
        "SELECT termino, TRIM(definicion) AS definicion FROM glosario_termino "
        "WHERE activo AND definicion IS NOT NULL AND TRIM(definicion) <> '' AND FIND_IN_SET(%s, secciones) "
        "ORDER BY orden, termino", (slug,))
