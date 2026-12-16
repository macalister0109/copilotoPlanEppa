"""Horas pedagógicas con hasta 2 decimales (duración de la EPPA y horas de cada actividad).

`leer` acepta coma o punto («12,5» o «12.5»); `texto` muestra siempre con coma y sin ceros de más.
"""
import re
from decimal import Decimal

MAXIMO = 200
_FORMATO = re.compile(r"^\d{1,3}(?:[.,]\d{1,2})?$")


def leer(texto):
    """«12,5» → Decimal('12.5'). None si está vacío, no es un número, es 0, pasa de 200 o tiene más de 2 decimales."""
    texto = (texto or "").strip()
    if not _FORMATO.match(texto):
        return None
    valor = Decimal(texto.replace(",", "."))
    return valor if 0 < valor <= MAXIMO else None


def texto(valor):
    """Decimal('12.50') → «12,5»; 12 → «12»; None → «»."""
    if valor is None:
        return ""
    d = Decimal(str(valor)).quantize(Decimal("0.01")).normalize()
    return format(d, "f").replace(".", ",")
