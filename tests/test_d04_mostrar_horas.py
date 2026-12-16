"""Horas con decimales · D04 – «12,5» (nunca «12.50») en Mis EPPA, los prompts de IA y las exportaciones."""
from test_h02_avance_fases import con_hf  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _filas

from app.eppa.ayuda_ia import datos  # (app.eppa.ayuda_ia es también una ruta)
from app.eppa import modelo as m
from app.eppa.secciones import SECCIONES
from app.services import exportar, exportar_epa


def _preparar(profe, eppa):  # noqa: F811
    profe.post(f"/eppa/{eppa}/bc", data={"titulo": "X", "duracion_horas": "12,5"})
    profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": "Juego", "meta": "", "horas": "4,5"}]))


def test_mis_eppa(app, profe, eppa, con_hf):  # noqa: F811
    _preparar(profe, eppa)
    html = profe.get("/eppa").data.decode()
    assert "Fase 1: 12,5 de 44,57 h · faltan 32,07 h" in html
    assert "12.5" not in html.replace('aria-valuenow="12.5"', "")


def test_prompt_y_exportaciones(app, profe, eppa, catalogo):  # noqa: F811
    _preparar(profe, eppa)
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        d = datos(e, next(s for s in SECCIONES if s.slug == "h"))
        texto = exportar.texto_a_m(e, exportar.armar_eppa_a_m(e))
        epa = {b["titulo"]: b["texto"] for b in exportar_epa.armar(e)}
    assert d["Duración (C)"] == "12,5 horas pedagógicas"
    assert "[4,5 h]" in d["Actividades (J)"]
    assert "12,5 horas pedagógicas" in texto and "4,5 h" in texto and "12.5" not in texto and "4.50" not in texto
    assert epa["Duración"] == "12,5 hrs."
