"""Formato EPA · E02 – Sección «V · Eventos» del asistente: Experiencia, Inicio, Desarrollo y Cierre.

Va después de J, sus campos son opcionales (no bloquea el cierre) y tiene «Dame ideas» y «Revisa lo que
escribí» con las actividades de J en los datos.
"""
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import _fila, eppa, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.eppa import secciones as sec
from app.eppa.ayuda_ia import armar_pedido
from app.eppa.modelo import obtener

EVENTOS = {"experiencia": "Asumen el desafío de Gesta.", "inicio": "Se presenta el desafío.",
           "desarrollo": "Trabajan en equipos.", "cierre": "Comparten sus estrategias."}


def test_va_despues_de_j(profe, eppa):  # noqa: F811
    assert sec.siguiente(sec.POR_SLUG["j"]).slug == "v"
    assert sec.siguiente(sec.POR_SLUG["v"]).slug == "k"
    html = profe.get(f"/eppa/{eppa}/v").get_data(as_text=True)
    for etiqueta in ("Experiencia", "Inicio", "Desarrollo", "Cierre"):
        assert etiqueta in html


def test_guarda_los_cuatro_campos(app, profe, eppa):  # noqa: F811
    r = profe.post(f"/eppa/{eppa}/v", data={**EVENTOS, "seguir": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa}/k")
    fila = _fila(app, eppa)
    assert {k: fila[k] for k in EVENTOS} == EVENTOS
    assert fila["seccion_actual"] == "V"


def test_es_opcional(app, eppa):  # noqa: F811
    with app.app_context():
        assert "v" in sec.completas(obtener(eppa, _responsable(eppa)))


def _responsable(eppa_id):  # noqa: F811
    return consultar_uno("SELECT responsable_id FROM eppa WHERE id = %s", (eppa_id,))["responsable_id"]


def test_tiene_botones_de_ia(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/v").get_data(as_text=True)
    assert f'formaction="/eppa/{eppa}/ia/v/ideas"' in html and f'formaction="/eppa/{eppa}/ia/v/revisar"' in html


def test_el_prompt_lleva_las_actividades_y_los_eventos(app, eppa):  # noqa: F811
    with app.app_context():
        ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, descripcion) VALUES (%s, 1, 'Diagrama de flujo')",
                 (eppa,))
        ejecutar("UPDATE eppa SET inicio = 'Se presenta el desafío.' WHERE id = %s", (eppa,))
        uid = _responsable(eppa)
        pedido = armar_pedido(obtener(eppa, uid), sec.POR_SLUG["v"], "ideas", uid)
    assert "Sección V, Eventos de aprendizaje" in pedido.prompt
    assert "Diagrama de flujo" in pedido.prompt and "Inicio (V): Se presenta el desafío." in pedido.prompt
