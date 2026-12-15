"""Escala de notas de los instrumentos (I02): la calcula la app, nunca la IA.

Nota mínima 2,0, aprobación 4,0 al llegar al % de exigencia, máxima 7,0. Con P = puntaje máximo,
E = exigencia y pa = E × P:  p < pa → 2 + 2·p/pa;  p ≥ pa → 4 + 3·(p − pa)/(P − pa).
Se redondea a un decimal con la media décima hacia arriba (cálculo exacto con fracciones, sin errores
de coma flotante). Si cambia el reglamento, se cambian estas constantes.
"""
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

NOTA_MINIMA = Fraction(2)
NOTA_APROBACION = Fraction(4)
NOTA_MAXIMA = Fraction(7)
EXIGENCIA_POR_DEFECTO = 60


def _fraccion(x):
    return Fraction(str(x))


def _validar(maximo, exigencia):
    if _fraccion(maximo) <= 0:
        raise ValueError("El puntaje máximo debe ser mayor que 0.")
    if not 0 < _fraccion(exigencia) < 100:
        raise ValueError("La exigencia debe estar entre 1 y 99 %.")


def nota(puntaje, maximo, exigencia=EXIGENCIA_POR_DEFECTO):
    _validar(maximo, exigencia)
    p, total = _fraccion(puntaje), _fraccion(maximo)
    pa = _fraccion(exigencia) / 100 * total
    if p < pa:
        valor = NOTA_MINIMA + (NOTA_APROBACION - NOTA_MINIMA) * p / pa
    else:
        valor = NOTA_APROBACION + (NOTA_MAXIMA - NOTA_APROBACION) * (p - pa) / (total - pa)
    valor = min(max(valor, NOTA_MINIMA), NOTA_MAXIMA)
    exacto = Decimal(valor.numerator) / Decimal(valor.denominator)
    return float(exacto.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def tabla(maximo, exigencia=EXIGENCIA_POR_DEFECTO, paso=None):
    """[(puntaje, nota)] de 0 al máximo: por punto, o por medio punto si el máximo tiene medios."""
    _validar(maximo, exigencia)
    total = _fraccion(maximo)
    paso = _fraccion(paso) if paso else (Fraction(1) if total.denominator == 1 else Fraction(1, 2))
    filas, p = [], Fraction(0)
    while p <= total:
        filas.append((int(p) if p.denominator == 1 else float(p), nota(p, total, exigencia)))
        p += paso
    return filas
