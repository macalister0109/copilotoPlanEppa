"""Instrumentos · I02 – Escala de notas: 2,0 a 7,0, con 4,0 al llegar al % de exigencia."""
import pytest

from app.services import escala_notas as en


@pytest.mark.parametrize("puntaje, nota", [(0, 2.0), (6, 3.0), (12, 4.0), (16, 5.5), (20, 7.0)])
def test_ejemplo_de_la_spec(puntaje, nota):
    assert en.nota(puntaje, 20, 60) == nota


def test_redondeo_hacia_arriba_en_la_media_decima():
    # P = 40, E = 60 → pa = 24. 25 pts: 4 + 3 × 1/16 = 4,1875 → 4,2.  1 pt: 2 + 2/24 = 2,083 → 2,1
    assert en.nota(25, 40, 60) == 4.2 and en.nota(1, 40, 60) == 2.1
    # P = 16, E = 50 → pa = 8. 3 pts: 2 + 2 × 3/8 = 2,75 exacto → 2,8 (no 2,7 del redondeo bancario)
    assert en.nota(3, 16, 50) == 2.8


def test_exigencia_distinta():
    assert en.nota(10, 20, 50) == 4.0 and en.nota(14, 20, 70) == 4.0


def test_tabla_una_fila_por_punto():
    tabla = en.tabla(20, 60)
    assert len(tabla) == 21 and tabla[0] == (0, 2.0) and tabla[12] == (12, 4.0) and tabla[-1] == (20, 7.0)


def test_tabla_por_medio_punto_si_el_maximo_lo_tiene():
    tabla = en.tabla(10.5, 60)
    assert tabla[1] == (0.5, en.nota(0.5, 10.5, 60)) and tabla[-1] == (10.5, 7.0) and len(tabla) == 22


@pytest.mark.parametrize("maximo, exigencia", [(0, 60), (-3, 60), (20, 0), (20, 100), (20, 101)])
def test_valores_invalidos(maximo, exigencia):
    with pytest.raises(ValueError):
        en.tabla(maximo, exigencia)
