"""Verificación literal (T17): cada texto extraído por la IA debe estar en el PDF.

Se compara normalizado: sin distinguir mayúsculas (el Mineduc usa versalitas que el PDF
entrega como "aPRENDiZaJES"), sin espacios ni saltos de línea, sin guiones (incluido el
de corte de palabra al final de una línea) y sin comillas. Las tildes sí cuentan.
"""
import re
import unicodedata

_IGNORAR = re.compile(r"[\s\-­‐-―−\"'“”‘’«»]+")


def normalizar(texto):
    return _IGNORAR.sub("", unicodedata.normalize("NFKC", texto or "").casefold())


def _textos(datos):
    """(ruta, codigo, texto) de cada OA, AE, criterio e indicador del JSON extraído."""
    for i, o in enumerate(datos.get("objetivos", [])):
        ruta = f"objetivos[{i}]"
        yield ruta, o.get("codigo"), o.get("texto")
        for j, ae in enumerate(o.get("aprendizajes_esperados", [])):
            ruta_ae = f"{ruta}.aprendizajes_esperados[{j}]"
            yield ruta_ae, ae.get("codigo"), ae.get("texto")
            for k, c in enumerate(ae.get("criterios", [])):
                yield f"{ruta_ae}.criterios[{k}]", c.get("codigo") or ae.get("codigo"), c.get("texto")
        for k, ind in enumerate(o.get("indicadores", [])):
            yield f"{ruta}.indicadores[{k}]", o.get("codigo"), ind


def verificar(datos, fuente):
    """Lista de {ruta, codigo, texto} que no aparecen literalmente en `fuente`."""
    pajar = normalizar(fuente)
    faltan = []
    for ruta, codigo, texto in _textos(datos):
        aguja = normalizar((texto or "").rstrip(" .;:,"))
        if aguja and aguja not in pajar:
            faltan.append({"ruta": ruta, "codigo": codigo, "texto": texto})
    return faltan
