"""OA genéricos de la EMTP (Decreto 452/2013, perfil de egreso).

Son los mismos 12 para todas las especialidades. Los programas solo traen su letra en la tabla de
cada módulo, así que el texto se toma de este catálogo y no de la extracción con IA.
"""
import re

from ..db import consultar, transaccion

CATALOGO = {
    "A": "Comunicarse oralmente y por escrito con claridad, utilizando registros de habla y de escritura "
         "pertinentes a la situación laboral y a la relación con los interlocutores.",
    "B": "Leer y utilizar distintos tipos de textos relacionados con el trabajo, tales como especificaciones "
         "técnicas, normativas diversas, legislación laboral, así como noticias y artículos que enriquezcan "
         "su experiencia laboral.",
    "C": "Realizar las tareas de manera prolija, cumpliendo plazos establecidos y estándares de calidad, y "
         "buscando alternativas y soluciones cuando se presentan problemas pertinentes a las funciones "
         "desempeñadas.",
    "D": "Trabajar eficazmente en equipo, coordinando acciones con otros in situ o a distancia, solicitando "
         "y prestando cooperación para el buen cumplimiento de sus tareas habituales o emergentes.",
    "E": "Tratar con respeto a subordinados, superiores, colegas, clientes, personas con discapacidades, sin "
         "hacer distinciones de género, de clase social, de etnias u otras.",
    "F": "Respetar y solicitar respeto de deberes y derechos laborales establecidos, así como de aquellas "
         "normas culturales internas de la organización que influyen positivamente en el sentido de "
         "pertenencia y en la motivación laboral.",
    "G": "Participar en diversas situaciones de aprendizaje, formales e informales, y calificarse para "
         "desarrollar mejor su trabajo actual o bien para asumir nuevas tareas o puestos de trabajo, en una "
         "perspectiva de formación permanente.",
    "H": "Manejar tecnologías de la información y comunicación para obtener y procesar información "
         "pertinente al trabajo, así como para comunicar resultados, instrucciones e ideas.",
    "I": "Utilizar eficientemente los insumos para los procesos productivos y disponer cuidadosamente los "
         "desechos, en una perspectiva de eficiencia energética y cuidado ambiental.",
    "J": "Emprender iniciativas útiles en los lugares de trabajo y/o proyectos propios, aplicando principios "
         "básicos de gestión financiera y administración para generarles viabilidad.",
    "K": "Prevenir situaciones de riesgo y enfermedades ocupacionales, evaluando las condiciones del entorno "
         "del trabajo y utilizando los elementos de protección personal según la normativa correspondiente.",
    "L": "Tomar decisiones financieras bien informadas y con proyección a mediano y largo plazo, respecto del "
         "ahorro, especialmente del ahorro previsional, de los seguros, y de los riesgos y oportunidades del "
         "endeudamiento crediticio así como de la inversión.",
}
TODAS = set(CATALOGO)
# Una letra A–L al final, sola o tras palabras sin números: «C», «OA C», «OAG C», «OA genérico C».
_LETRA = re.compile(r"^(?:[^\d]*\s)?([A-La-l])\s*$")

_GENERICOS = "SELECT id, codigo FROM objetivo WHERE tramo_id = %s AND tipo = 'OA_generico'"
# Se usa en un plan o EPPA, o tiene filas que dependen de él (no se puede borrar sin perderlas).
_USADO = "SELECT (" + " OR ".join(
    f"EXISTS (SELECT 1 FROM {t} WHERE objetivo_id = %(id)s)"  # nombres fijos, no vienen del usuario
    for t in ("plan_anual_oa", "eppa_oa", "aprendizaje_esperado", "indicador", "actividad_sugerida")) + ") AS si"


def letra(codigo):
    """'OA C', 'C' u 'oa c' → 'C'. None si el código no es un OA genérico A–L."""
    m = _LETRA.match(codigo or "")
    return m.group(1).upper() if m else None


def _por_letra(filas):
    return {letra(f["codigo"]): f["id"] for f in filas if letra(f["codigo"])}


def letras_actuales(tramo_id):
    return set(_por_letra(consultar(_GENERICOS, (tramo_id,))))


def propuesta(tramo_id):
    """Las letras que el formulario muestra marcadas: las del módulo, o las 12 si tiene solo el C o ninguna."""
    actuales = letras_actuales(tramo_id)
    return TODAS if actuales <= {"C"} else actuales


def guardar(tramo, marcadas):
    """Deja en el tramo los OA genéricos `marcadas`. No borra los que usan un plan anual o una EPPA."""
    marcadas = set(marcadas) & TODAS
    r = {"agregadas": [], "quitadas": [], "en_uso": []}
    with transaccion() as cur:
        # Bloquea el tramo para que dos envíos a la vez no dupliquen ni borren algo en uso.
        cur.execute("SELECT id FROM programa_tramo WHERE id = %s FOR UPDATE", (tramo["id"],))
        cur.execute(_GENERICOS, (tramo["id"],))
        actuales = _por_letra(cur.fetchall())
        for x in sorted(set(actuales) - marcadas):
            cur.execute(_USADO, {"id": actuales[x]})
            if cur.fetchone()["si"]:
                r["en_uso"].append(x)
            else:
                cur.execute("DELETE FROM objetivo WHERE id = %s", (actuales[x],))
                r["quitadas"].append(x)
        r["agregadas"] = _agregar(cur, tramo, marcadas - set(actuales))
    return r


def completar(cur, tramo):
    """Agrega, dentro de la transacción `cur`, los OA genéricos que le falten al tramo (al aprobarlo)."""
    cur.execute(_GENERICOS, (tramo["id"],))
    return _agregar(cur, tramo, TODAS - set(_por_letra(cur.fetchall())))


def _agregar(cur, tramo, letras):
    """Inserta `letras` con el texto del catálogo, después de los OA que ya tiene el tramo."""
    faltan = sorted(letras)
    if faltan:
        cur.execute("SELECT COALESCE(MAX(orden), -1) AS m FROM objetivo WHERE tramo_id = %s",
                    (tramo["id"],))
        orden = cur.fetchone()["m"] + 1
        for i, x in enumerate(faltan):
            cur.execute(
                "INSERT INTO objetivo (tramo_id, asignatura_modulo_id, codigo, tipo, texto, orden) "
                "VALUES (%s, %s, %s, 'OA_generico', %s, %s)",
                (tramo["id"], tramo["asignatura_modulo_id"], f"OA {x}", CATALOGO[x], orden + i))
    return faltan
