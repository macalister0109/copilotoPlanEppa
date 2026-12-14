"""Citas de textos oficiales en las respuestas de la IA (correcciones IA, T05).

Una cita entre comillas que viene justo después de "OA", "AE" o "competencia" debe ser el texto
exacto de DATOS. Si no lo es, la IA parafraseó (o inventó): se quitan las comillas y se agrega
"(paráfrasis)", para que el docente no copie como oficial algo que no lo es.

`corregir_citas(texto, oficiales)` y `corregir_en(datos, oficiales)` (todos los textos de un JSON).
"""
import re
import unicodedata

_CITA = re.compile(
    r"\b(OA|AE|competencia)\b"            # quién se cita
    r"([^\"“”«»\n]{0,25}?)"               # su código y separadores: " 1", " 1.1: ", " C ("
    r"([\"“«])([^\"“”«»\n]{3,500}?)([\"”»])", re.I)
_PUNTOS_SUSPENSIVOS = re.compile(r"\s*(?:…|\.\.\.)\s*$")


def _normal(texto):
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_tildes).strip().lower()


def es_textual(cita, oficiales):
    """Si la cita (aunque venga recortada con «…») está tal cual en alguno de los textos oficiales."""
    cita = _normal(_PUNTOS_SUSPENSIVOS.sub("", cita)).strip(" .,;:")
    return bool(cita) and any(cita in _normal(o) for o in oficiales if o)


def corregir_citas(texto, oficiales):
    if not texto:
        return texto

    def reemplazo(m):
        quien, entre, _, cita, _ = m.groups()
        if es_textual(cita, oficiales):
            return m.group(0)
        return f"{quien}{entre}{cita} (paráfrasis)"

    return _CITA.sub(reemplazo, texto)


def corregir_en(datos, oficiales):
    if isinstance(datos, str):
        return corregir_citas(datos, oficiales)
    if isinstance(datos, list):
        return [corregir_en(d, oficiales) for d in datos]
    if isinstance(datos, dict):
        return {k: corregir_en(v, oficiales) for k, v in datos.items()}
    return datos
