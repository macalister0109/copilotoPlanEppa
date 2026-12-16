"""Aviso de horas · A02 – Aviso de la fase bajo «Duración» en la sección B/C (accesible y con datos para el script)."""
import re

from conftest import login
from test_h02_avance_fases import _eppa, con_hf  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t35_accesibilidad import problemas

from app.db import consultar_uno, ejecutar


def _ultima(app):
    with app.app_context():
        return consultar_uno("SELECT id FROM eppa ORDER BY id DESC LIMIT 1")["id"]


def test_aviso_bajo_la_duracion(app, profe, plan, catalogo, con_hf, semillas):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 20)
    _eppa(app, profe, plan, catalogo, 1, 2, 10)
    html = profe.get(f"/eppa/{_ultima(app)}/bc").data.decode()
    assert "Fase 1: 44,57 h. Tus otras EPPA de esta fase suman 20 h: a esta le quedan hasta 24,57 h." in html
    assert "Con 10 h, quedarían 14,57 h por planificar en la fase." in html
    campo = re.search(r'<input[^>]*id="duracion_horas"[^>]*>', html).group(0)
    assert re.search(r'aria-describedby="duracion_horas-ayuda duracion_horas-fase"', campo)
    aviso = re.search(r'<div[^>]*id="duracion_horas-fase"[^>]*>', html).group(0)
    assert 'data-hf="44.57"' in aviso and 'data-otras="20"' in aviso and 'data-margen="2"' in aviso
    assert re.search(r'<[^>]*id="duracion_horas-linea"[^>]*aria-live="polite"', html)
    assert "js/eppa_fase.js" in html
    assert problemas(html) == []


def test_sin_hf_el_aviso_lo_dice_y_no_hay_datos(app, profe, plan, catalogo, semillas):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 10)
    html = profe.get(f"/eppa/{_ultima(app)}/bc").data.decode()
    assert "El admin aún no define las horas de la fase 1 de esta asignatura." in html
    assert "data-hf" not in html


def test_otras_secciones_no_muestran_el_aviso(app, profe, plan, catalogo, con_hf, semillas):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 10)
    html = profe.get(f"/eppa/{_ultima(app)}/h").data.decode()
    assert "duracion_horas-fase" not in html and "eppa_fase.js" not in html


def test_codocente_ve_el_mismo_aviso(app, client, profe, plan, catalogo, con_hf, semillas, crear_usuario):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 20)
    _eppa(app, profe, plan, catalogo, 1, 2, 10)
    e = _ultima(app)
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'pie')", (e, ana))
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    html = client.get(f"/eppa/{e}/bc").data.decode()
    assert "a esta le quedan hasta 24,57 h." in html
