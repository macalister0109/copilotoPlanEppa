"""Formato EPA · E01 – Migración 019: columnas de los eventos de aprendizaje y prompt `seccion_V`."""
from test_t23_secciones import semillas  # noqa: F401  (fixtures compartidas)

from app.admin import prompts as admin_prompts
from app.db import consultar
from app.services import prompts


def test_eppa_tiene_las_columnas_de_los_eventos(app, bd):
    with app.app_context():
        columnas = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM eppa")}
    for nombre in ("experiencia", "inicio", "desarrollo", "cierre"):
        assert nombre in columnas and columnas[nombre]["Null"] == "YES", nombre


def test_prompt_de_la_seccion_v(app, semillas):  # noqa: F811
    with app.app_context():
        texto, versiones = prompts.armar("ideas", seccion="V", tipo="EMTP", datos="x")
    assert versiones["seccion_V"] >= 1  # W02 activó la v2 (migración 027)
    for momento in ("Experiencia", "Inicio", "Desarrollo", "Cierre"):
        assert momento in texto


def test_admin_puede_editar_el_prompt_de_v():
    assert "seccion_V" in admin_prompts.NOMBRES
