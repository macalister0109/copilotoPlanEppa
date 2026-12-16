"""Horas por fase · H03 – «Mis EPPA» muestra el avance por fase de cada plan anual del docente."""
from test_h02_avance_fases import _eppa, con_hf  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import semillas  # noqa: F401


def test_bloque_de_avance(app, profe, plan, catalogo, con_hf):  # noqa: F811
    from test_t35_accesibilidad import problemas
    _eppa(app, profe, plan, catalogo, 1, 1, 43)
    _eppa(app, profe, plan, catalogo, 2, 2, 30)
    _eppa(app, profe, plan, catalogo, 3, 3, None)
    html = profe.get("/eppa").get_data(as_text=True)
    for esperado in ("Avance por fase", "Programación y bases de datos", "Fase 1: 43 de 44,57 h", "✓ cubierta",
                     "Fase 2: 30 de 43,71 h", "faltan 13,71 h", "Fase 4: 0 h (sin horas definidas)",
                     "Fase 1 cubierta: puedes seguir con la fase 2 (faltan 13,71 h).", "1 EPPA sin duración"):
        assert esperado in html, esperado
    assert 'role="progressbar"' in html and 'aria-valuenow="43"' in html
    assert problemas(html) == []


def test_exceso_se_avisa(app, profe, plan, catalogo, con_hf):  # noqa: F811
    _eppa(app, profe, plan, catalogo, 1, 1, 50)
    html = profe.get("/eppa").get_data(as_text=True)
    assert "te pasaste 5,43 h" in html and "Fase 1: te pasaste 5,43 h." in html


def test_sin_planes_no_hay_bloque(client, crear_usuario):
    from conftest import login
    crear_usuario(email="nueva@colegio.cl", nombre="Nueva", roles=["profesor"])
    login(client, email="nueva@colegio.cl")
    assert "Avance por fase" not in client.get("/eppa").get_data(as_text=True)
