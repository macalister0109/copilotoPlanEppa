"""Instrumentos · I01 – Migración 020: tabla eppa_instrumento, acción de IA «instrumento» y sus prompts."""
import pytest
from test_t23_secciones import semillas  # noqa: F401  (fixtures compartidas)

from app.db import consultar
from app.services import ia, prompts

TIPOS = ("rubrica", "rubrica_presentacion", "pauta_cotejo", "escala_apreciacion", "prueba")


def test_tabla_eppa_instrumento(app, bd):
    with app.app_context():
        columnas = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM eppa_instrumento")}
        accion = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM sugerencia_ia")}["accion"]["Type"]
    assert {"eppa_id", "evaluacion_id", "tipo", "titulo", "contenido", "exigencia"} <= set(columnas)
    assert columnas["evaluacion_id"]["Key"] == "UNI" and columnas["exigencia"]["Default"] == "60"
    for tipo in TIPOS:
        assert f"'{tipo}'" in columnas["tipo"]["Type"]
    assert "'instrumento'" in accion


@pytest.mark.parametrize("tipo", TIPOS)
def test_prompt_por_tipo(app, semillas, tipo):  # noqa: F811
    with app.app_context():
        texto, versiones = prompts.armar("instrumento", tipo="EMTP", instrumento=tipo, datos="x")
    assert versiones["instrumento_base"] == 2 and versiones[f"instrumento_{tipo}"] == 1  # W03 (028): base v2
    assert "sistema_base" in versiones and "contexto_EMTP" in versiones


def test_accion_instrumento_por_defecto_manual(app, bd):
    with app.app_context():
        assert ia.ACCIONES["instrumento"] == "ia_proveedor_instrumento"
        assert ia.proveedor_de("instrumento") == "claude"  # copiar y pegar (antes «manual»)
