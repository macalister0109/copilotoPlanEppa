"""Términos que excluye un acuerdo de alcance (correcciones IA, T01).

- `sugerir(acuerdo)`: si el acuerdo menciona un tema conocido, los términos que la IA no debería
  proponer. Es solo una sugerencia: el docente edita la lista junto al acuerdo.
- `buscar(texto, terminos)`: los términos que aparecen en una respuesta (palabra completa, sin
  distinguir mayúsculas ni tildes), en el orden de la lista.

Para sumar un tema, agrega una entrada a TEMAS: las claves se buscan en el acuerdo ya normalizado
(minúsculas y sin tildes).
"""
import re
import unicodedata

TEMAS = {
    "base de datos": ["base de datos", "bases de datos", "SQL", "consultas", "tabla de datos"],
    "bases de datos": ["base de datos", "bases de datos", "SQL", "consultas", "tabla de datos"],
}
MAX_TERMINOS = 30
MAX_LARGO = 60


def normalizar(texto):
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_tildes).strip().lower()


def sugerir(acuerdo):
    texto = normalizar(acuerdo)
    sugeridos = []
    for tema, terminos in TEMAS.items():
        if re.search(rf"(?<!\w){re.escape(tema)}(?!\w)", texto):
            sugeridos += [t for t in terminos if t not in sugeridos]
    return sugeridos


def leer_lista(texto):
    """Términos escritos por el docente: uno por línea o separados por comas, sin repetidos."""
    terminos = []
    for parte in re.split(r"[\n,;]", texto or ""):
        parte = re.sub(r"\s+", " ", parte).strip()
        if parte and normalizar(parte) not in {normalizar(t) for t in terminos}:
            terminos.append(parte[:MAX_LARGO])
    return terminos[:MAX_TERMINOS]


def buscar(texto, terminos):
    normal = normalizar(texto)
    return [t for t in terminos
            if normalizar(t) and re.search(rf"(?<!\w){re.escape(normalizar(t))}(?!\w)", normal)]
