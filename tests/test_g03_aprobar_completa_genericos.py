"""OA genéricos · G03 – Al aprobar un tramo EMTP quedan los 12 OA genéricos, sin duplicar los extraídos."""
from test_t18b_aprobacion import EMTP, FG, _aprobar, preparar  # noqa: F401  (fixtures compartidas)

from app.db import consultar
from app.programas.genericos import CATALOGO


def _oas(app, t):
    with app.app_context():
        return consultar("SELECT codigo, tipo, texto, orden FROM objetivo WHERE tramo_id = %s "
                         "ORDER BY orden, id", (t,))


def test_aprobar_emtp_completa_los_12(app, client, preparar):  # noqa: F811
    p = preparar()
    _aprobar(client, p["id"])
    oas = _oas(app, p["id"])
    assert [o["codigo"] for o in oas] == ["OA 1", "OA A"] + [f"OA {x}" for x in "BCDEFGHIJKL"]
    assert oas[1]["texto"] == "Comunicarse oralmente."  # el extraído se mantiene
    assert oas[2]["texto"] == CATALOGO["B"] and oas[2]["tipo"] == "OA_generico"
    assert [o["orden"] for o in oas] == list(range(13))


def test_aprobar_fg_no_agrega_genericos(app, client, preparar):  # noqa: F811
    p = preparar("FG", FG)
    _aprobar(client, p["id"])
    assert [o["codigo"] for o in _oas(app, p["id"])] == ["OA 1", "OA A"]
