"""Eventos de aprendizaje (V) de toda la unidad (W02): aviso de horas y chequeo determinista.

- `aviso_horas(duracion, horas_actividades, n)`: el texto informativo bajo la guía de V, con las horas que ya existen
  (la duración de C y las horas de J), sin umbrales nuevos (decisión de Macarena).
- `avisos(eppa, acts)`: avisos de la revisión que no bloquean el cierre:
  1. actividades de J que no aparecen en V;
  2. V parece de una sola clase cuando J tiene varias actividades.
"""
import re
import unicodedata

from .. import horas

CAMPOS = ("experiencia", "inicio", "desarrollo", "cierre")

# Palabras de 5 o más letras que no sirven para decir que V habla de una actividad (sin tildes).
VACIAS = frozenset("""
    sobre entre desde hasta cuando donde porque tambien estos estas ellos ellas otros otras mismo misma luego
    despues antes mientras durante segun hacia todos todas cada parte forma manera traves realizan realizar
    estudiantes estudiante alumnos alumnas docente profesor profesora trabajo trabajan trabajar equipo equipos
    grupo grupos pareja parejas clase clases sesion sesiones unidad actividad actividades tarea tareas
""".split())
# Marcas de una sola clase y de varias sesiones (sin tildes, en minúsculas).
UNA_CLASE = ("esta clase", "la clase de hoy", "al final de la clase", "al inicio de la clase", "en esta sesion",
             "durante la clase", "en 90 minutos", "en 45 minutos")
VARIAS = ("sesiones", "clases", "semana", "semanas", "etapa", "etapas", "a lo largo de la unidad", "jornadas")
_PALABRA = re.compile(r"[a-z]+")


def normalizar(texto):
    """Minúsculas y sin tildes (la ñ queda como n): «Configuración» → «configuracion»."""
    sin = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in sin if not unicodedata.combining(c))


def _significativas(texto_normalizado):
    return {p for p in _PALABRA.findall(texto_normalizado) if len(p) >= 5 and p not in VACIAS}


def cubre(v_normalizado, descripcion, numero):
    """Si V habla de la actividad `numero`: la cita («Actividad 2») o comparte 2 palabras significativas con ella."""
    if re.search(rf"\bactividad(?:es)?\s+{numero}\b", v_normalizado):
        return True
    return len(_significativas(v_normalizado) & _significativas(normalizar(descripcion))) >= 2


def _lista(numeros):
    textos = [str(n) for n in numeros]
    return textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + " y " + textos[-1]


def avisos(eppa, acts):
    """[(mensaje)] de V para la revisión (no bloquean)."""
    v = normalizar("\n".join(eppa.get(c) or "" for c in CAMPOS))
    if not v.strip() or not acts:
        return []
    mensajes = []
    faltan = [n for n, a in enumerate(acts, 1) if not cubre(v, a["descripcion"] or "", n)]
    if len(faltan) == 1:
        mensajes.append(f"Los eventos (V) no mencionan la actividad {faltan[0]} de J: revisa que el desarrollo "
                        "recorra toda la unidad.")
    elif faltan:
        mensajes.append(f"Los eventos (V) no mencionan las actividades {_lista(faltan)} de J: revisa que el "
                        "desarrollo recorra toda la unidad.")
    una = next((m for m in UNA_CLASE if m in v), None)
    if len(acts) > 1 and una and not any(re.search(rf"\b{m}\b", v) for m in VARIAS):
        mensajes.append(f"Los eventos (V) parecen de una sola clase («{una}»), pero la unidad tiene {len(acts)} "
                        "actividades en J: describe cómo se vive toda la unidad.")
    return mensajes


def aviso_horas(duracion, horas_actividades, n):
    """El texto informativo bajo la guía de V."""
    final = "los eventos deben cubrir toda la unidad, no una sola clase."
    suma = sum((h for h in horas_actividades if h), 0)
    actividades = f"{n} actividad{'es' if n != 1 else ''} en J, que suma{'n' if n != 1 else ''} {horas.texto(suma)} h"
    if duracion and n:
        return f"Esta EPPA dura {horas.texto(duracion)} h (sección C) y tiene {actividades}: {final}"
    if duracion:
        return f"Esta EPPA dura {horas.texto(duracion)} h (sección C) y aún no tiene actividades en J: {final}"
    if n:
        return f"Aún no hay duración (sección C). Tiene {actividades}: {final}"
    return f"Aún no hay duración (sección C) ni actividades (J): {final}"


def resumen_horas(acts):
    """«9 h en 3 actividades», para los DATOS del prompt de V (vacío sin actividades)."""
    if not acts:
        return ""
    suma = sum((a["horas"] for a in acts if a["horas"]), 0)
    return f"{horas.texto(suma)} h en {len(acts)} actividad{'es' if len(acts) != 1 else ''}"
