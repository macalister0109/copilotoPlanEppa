"""W02 – Que los eventos (V) representen toda la unidad: prompt v2, aviso de horas y chequeo (CA 5, 6, 7)."""
import json

import pytest
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t25_listas import _filas
from test_t27_botones_ia import _config
from test_t35_accesibilidad import problemas

from app.db import consultar, consultar_uno, ejecutar
from app.eppa import chequeos
from app.eppa import eventos
from app.services import prompts


def _actividades(profe, eppa, filas):  # noqa: F811
    profe.post(f"/eppa/{eppa}/j", data=_filas([{"id": "", "descripcion": d, "meta": "", "horas": h}
                                                for d, h in filas]))


def _v(app, eppa, **campos):  # noqa: F811
    with app.app_context():
        for k, v in campos.items():
            ejecutar(f"UPDATE eppa SET {k} = %s WHERE id = %s", (v, eppa))


def _eppa(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT * FROM eppa WHERE id = %s", (eppa,))


def _avisos_v(app, eppa):  # noqa: F811
    with app.app_context():
        return [c for c in chequeos.chequear(_eppa(app, eppa)) if c["seccion"] == "v"]


ACTS = [("Diagnostican el estado de un computador del laboratorio.", "2"),
        ("Instalan el sistema operativo siguiendo el manual técnico.", "4"),
        ("Configuran la conexión del equipo a la red del colegio.", "3")]


# --- Plantilla v2 (CA 5) ------------------------------------------------------------------------

def test_seccion_v_v2_activa_y_v1_guardada(app, semillas):  # noqa: F811
    with app.app_context():
        filas = consultar("SELECT version, activa, texto FROM prompt_plantilla WHERE clave = 'seccion_V' "
                          "ORDER BY version")
        texto, versiones = prompts.armar("ideas", seccion="V", tipo="EMTP", datos="x")
    assert [(f["version"], bool(f["activa"])) for f in filas] == [(1, False), (2, True)]
    assert filas[0]["texto"].startswith("Sección V, Eventos de aprendizaje")  # la v1 no cambia
    assert versiones["seccion_V"] == 2
    for pide in ("toda la unidad", "Actividad N", "duración total", "no de una sola clase"):
        assert pide in texto, pide


def test_version_del_armado():
    assert prompts.VERSION_ARMADO >= 5


def test_datos_de_v_traen_las_horas_de_j(app, profe, eppa, semillas):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, duracion_horas=10)
    _config(app, "ia_proveedor_ayuda", "claude")
    html = profe.post(f"/eppa/{eppa}/ia/v/ideas", data={"campo": "inicio"}).get_data(as_text=True)
    assert "Horas de las actividades (J): 9 h en 3 actividades" in html
    assert "Duración (C): 10 horas pedagógicas" in html


# --- Aviso de horas en V (CA 6) ------------------------------------------------------------------

def test_texto_del_aviso():
    assert eventos.aviso_horas(24, [2, 4, None], 3) == (
        "Esta EPPA dura 24 h (sección C) y tiene 3 actividades en J, que suman 6 h: "
        "los eventos deben cubrir toda la unidad, no una sola clase.")
    assert eventos.aviso_horas(None, [], 0) == (
        "Aún no hay duración (sección C) ni actividades (J): los eventos deben cubrir toda la unidad, "
        "no una sola clase.")
    assert eventos.aviso_horas(12.5, [], 0).startswith("Esta EPPA dura 12,5 h (sección C) y aún no tiene actividades")
    assert eventos.aviso_horas(None, [1], 1).startswith("Aún no hay duración (sección C). Tiene 1 actividad en J")


def test_aviso_en_la_seccion_v(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, duracion_horas=24)
    html = profe.get(f"/eppa/{eppa}/v").get_data(as_text=True)
    assert "Esta EPPA dura 24 h (sección C) y tiene 3 actividades en J, que suman 9 h" in html
    assert problemas(html) == []
    assert "Esta EPPA dura" not in profe.get(f"/eppa/{eppa}/g").get_data(as_text=True)


# --- Chequeo (CA 7) ----------------------------------------------------------------------------

def test_sin_v_no_hay_aviso(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    assert _avisos_v(app, eppa) == []


def test_actividades_que_no_aparecen_en_v(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, desarrollo="En la Actividad 1 diagnostican los equipos. Luego instalan el sistema operativo "
                             "con ayuda del manual.")
    avisos = _avisos_v(app, eppa)
    assert [a["mensaje"] for a in avisos] == [
        "Los eventos (V) no mencionan la actividad 3 de J: revisa que el desarrollo recorra toda la unidad."]
    assert not avisos[0]["bloquea"]


def test_varias_actividades_faltantes(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, cierre="Presentan el equipo funcionando a lo largo de las sesiones.")
    (aviso,) = _avisos_v(app, eppa)
    assert aviso["mensaje"].startswith("Los eventos (V) no mencionan las actividades 1, 2 y 3 de J")


def test_una_sola_clase(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, inicio="En esta clase diagnostican un computador. Instalan el sistema operativo "
                         "y configuran la conexión a la red.",
       cierre="Al final de la clase comentan lo aprendido.")
    mensajes = [a["mensaje"] for a in _avisos_v(app, eppa)]
    assert mensajes == ["Los eventos (V) parecen de una sola clase («esta clase»), pero la unidad tiene 3 actividades "
                        "en J: describe cómo se vive toda la unidad."]


def test_varias_sesiones_no_avisa(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, desarrollo="A lo largo de las sesiones: en esta clase diagnostican (Actividad 1), "
                             "luego Actividad 2 y Actividad 3.")
    assert _avisos_v(app, eppa) == []


def test_con_una_sola_actividad_no_avisa_de_clase(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS[:1])
    _v(app, eppa, inicio="En esta clase diagnostican el estado de un computador del laboratorio.")
    assert _avisos_v(app, eppa) == []


@pytest.mark.parametrize("v,actividad,cubre", [
    ("Instalan el sistema operativo.", "Instalan el sistema operativo siguiendo el manual técnico.", True),
    ("Los estudiantes trabajan en equipos.", "Los estudiantes trabajan en equipos de tres.", False),  # vacías
    ("Revisan la configuración del router.", "Configuran el router.", False),  # una sola palabra común
    ("actividad 12 y luego", "Cualquier cosa.", False),
])
def test_cubre(v, actividad, cubre):
    assert eventos.cubre(eventos.normalizar(v), actividad, 2 if "12" not in v else 1) is cubre


def test_no_bloquea_el_cierre(app, profe, eppa):  # noqa: F811
    _actividades(profe, eppa, ACTS)
    _v(app, eppa, inicio="En esta clase diagnostican.")
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "parecen de una sola clase" in html
    from app.eppa import cierre
    with app.app_context():
        assert not any("clase" in m for m in cierre.motivos(_eppa(app, eppa)))


def test_versiones_en_el_registro(app, profe, eppa, semillas):  # noqa: F811
    _config(app, "ia_proveedor_ayuda", "falso")
    profe.post(f"/eppa/{eppa}/ia/v/ideas", data={"campo": "inicio"})
    with app.app_context():
        fila = consultar_uno("SELECT prompt_versiones FROM sugerencia_ia ORDER BY id DESC LIMIT 1")
    assert json.loads(fila["prompt_versiones"])["seccion_V"] == 2
