"""Correcciones IA · T04 – Lo vacío no se puntúa con IA: ítems sin contenido en 0, eslabones con ambos
extremos completos y, si no queda nada, no se llama a la IA. En pantalla: «Puntaje sugerido»."""
import json

from eppa_programacion import AUTOCHEQUEO, VACIAS, eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno

# Las de la EPPA de ejemplo con contenido: B, C, F1 y H.
CON_CONTENIDO = {s for s, _, _ in AUTOCHEQUEO if s[0] not in VACIAS}


def _revision(app, eppa_id):  # noqa: F811
    with app.app_context():
        fila = consultar_uno("SELECT revision_json FROM eppa WHERE id = %s", (eppa_id,))
    return json.loads(fila["revision_json"]) if fila["revision_json"] else None


def _respuesta_ia(rubrica, secciones):
    return json.dumps({"resumen": "Va bien.", "eslabones": [
        {"eslabon": "OA → meta", "estado": "ok", "comentario": "La meta apunta al OA 1.", "pregunta": None}],
        "items": [{"item_id": rubrica[s], "puntaje": 1, "comentario": "Bien."} for s in secciones]},
        ensure_ascii=False)


def test_prompt_solo_con_items_y_eslabones_con_contenido(app, eppa_pbd, catalogo):  # noqa: F811
    texto = prompt_alineacion(app, eppa_pbd, catalogo["profe"])
    for seccion, descripcion, _ in AUTOCHEQUEO:
        assert (descripcion in texto) == (seccion in CON_CONTENIDO), seccion
    assert "OA → meta" in texto
    for eslabon in ("Meta → metas parciales", "Metas parciales → actividades", "Actividades → evaluaciones",
                    "Estrategia, sello marista"):
        assert eslabon not in texto, eslabon
    assert "(sin completar)" not in texto.split("=== DATOS ===")[1]


def test_vacias_quedan_en_cero_sin_pasar_por_la_ia(app, profe, eppa_pbd, rubrica_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    # La IA (mal) puntúa también una vacía: igual queda en 0.
    groq_guion.respuestas = [_respuesta_ia(rubrica_pbd, sorted(CON_CONTENIDO) + ["J"])]
    r = profe.post(f"/eppa/{eppa_pbd}/revision", data={"confirmar_privacidad": "1"})
    assert r.status_code == 302
    items = {i["seccion"]: i for i in _revision(app, eppa_pbd)["items"]}
    assert set(items) == {s for s, _, _ in AUTOCHEQUEO}
    for seccion in {s for s, _, _ in AUTOCHEQUEO} - CON_CONTENIDO:
        assert items[seccion]["puntaje"] == 0 and items[seccion]["comentario"] == "Sección sin completar", seccion
    for seccion in CON_CONTENIDO:
        assert items[seccion]["puntaje"] == 1, seccion


def test_eppa_vacia_no_llama_a_la_ia(app, profe, eppa, groq_guion, rubrica_pbd):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.codigo = 500  # si se llamara, fallaría
    r = profe.post(f"/eppa/{eppa}/revision", data={})
    assert len(groq_guion.peticiones) == 0
    assert r.status_code == 302
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "no hay contenido para revisar con el copiloto" in html.lower()
    assert "Falta completar" in html  # los chequeos automáticos
    assert _revision(app, eppa) is None  # no se guarda una revisión vacía (el paso no queda ✓)


def test_eppa_vacia_en_modo_manual_tampoco_ofrece_prompt(app, profe, eppa, rubrica_pbd):  # noqa: F811
    html = profe.post(f"/eppa/{eppa}/revision", data={}, follow_redirects=True).get_data(as_text=True)
    assert "Copiar prompt" not in html


def test_pantalla_dice_puntaje_sugerido(app, profe, eppa_pbd, rubrica_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    groq_guion.respuestas = [_respuesta_ia(rubrica_pbd, sorted(CON_CONTENIDO))]
    profe.post(f"/eppa/{eppa_pbd}/revision", data={"confirmar_privacidad": "1"})
    html = profe.get(f"/eppa/{eppa_pbd}/revision").get_data(as_text=True)
    assert "Puntaje sugerido" in html
    assert "Estimación del copiloto; la evaluación oficial la hace UTP" in html
