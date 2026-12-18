"""Correcciones IA · T01 – Acuerdo de alcance por EPPA: va en DATOS, se verifica la respuesta y los
comentarios de codocentes nunca llegan a la IA."""
import pytest
from conftest import login
from eppa_programacion import ACUERDO, eppa_pbd, prompt_alineacion, rubrica_pbd  # noqa: F401
from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import profe  # noqa: F401
from test_t23_secciones import ORDEN, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar
from app.eppa import modelo as m
from app.eppa import secciones as sec
from app.eppa.ayuda_ia import armar_pedido as pedido_ayuda
from app.services import terminos_alcance

LINEA = f"Acuerdo de alcance: {ACUERDO}"
H = {"meta": "Diseñar y programar un sistema sencillo con algoritmos.", "tarea_autentica": "Turnos del laboratorio."}


def _acordar(profe, eppa, acuerdo=ACUERDO, terminos="", volver="h"):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/acuerdo", data={"acuerdo_alcance": acuerdo, "terminos_excluidos": terminos,
                                                     "volver": volver})


def _prompt(app, eppa, usuario_id, accion, slug="h"):  # noqa: F811
    with app.app_context():
        return pedido_ayuda(m.obtener(eppa, usuario_id), sec.POR_SLUG[slug], accion, usuario_id).prompt


def _fila(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT acuerdo_alcance, terminos_excluidos FROM eppa WHERE id = %s", (eppa,))


# --- Guardar el acuerdo ----------------------------------------------------------------------

def test_bloque_visible_en_todas_las_secciones(profe, eppa_pbd):  # noqa: F811
    _acordar(profe, eppa_pbd)
    for slug in ORDEN:
        html = profe.get(f"/eppa/{eppa_pbd}/{slug}").get_data(as_text=True)
        assert "Acuerdos y restricciones de esta unidad" in html and ACUERDO in html, slug
        assert f'action="/eppa/{eppa_pbd}/acuerdo"' in html, slug


def test_guardar_vuelve_a_la_seccion_y_sugiere_terminos(app, profe, eppa_pbd):  # noqa: F811
    r = _acordar(profe, eppa_pbd, volver="j")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/eppa/{eppa_pbd}/j#acuerdo")
    fila = _fila(app, eppa_pbd)
    assert fila["acuerdo_alcance"] == ACUERDO
    terminos = fila["terminos_excluidos"].splitlines()
    assert {"base de datos", "bases de datos", "SQL", "consultas", "tabla de datos"} <= set(terminos)


def test_terminos_editables(app, profe, eppa_pbd):  # noqa: F811
    _acordar(profe, eppa_pbd, terminos="SQL\nMySQL, tabla de datos\nSQL")
    assert _fila(app, eppa_pbd)["terminos_excluidos"].splitlines() == ["SQL", "MySQL", "tabla de datos"]


def test_vaciar_el_acuerdo(app, profe, eppa_pbd):  # noqa: F811
    _acordar(profe, eppa_pbd)
    _acordar(profe, eppa_pbd, acuerdo="", terminos="")
    assert _fila(app, eppa_pbd) == {"acuerdo_alcance": None, "terminos_excluidos": None}


def test_solo_el_responsable_edita_el_acuerdo(app, client, eppa_pbd, crear_usuario):  # noqa: F811
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa_pbd, ana))
    client.post("/auth/logout")
    login(client, email="ana@colegio.cl")
    assert _acordar(client, eppa_pbd).status_code == 403
    assert _fila(app, eppa_pbd)["acuerdo_alcance"] is None


def test_acuerdo_muy_largo(app, profe, eppa_pbd):  # noqa: F811
    r = _acordar(profe, eppa_pbd, acuerdo="x" * 2001)
    assert r.status_code == 302 and _fila(app, eppa_pbd)["acuerdo_alcance"] is None


# --- En el prompt ---------------------------------------------------------------------------------

@pytest.mark.parametrize("accion", ["ideas", "revisar", "alineacion"])
def test_acuerdo_en_datos_de_todas_las_tareas(app, profe, eppa_pbd, catalogo, accion):  # noqa: F811
    _acordar(profe, eppa_pbd)
    texto = (prompt_alineacion(app, eppa_pbd, catalogo["profe"]) if accion == "alineacion"
             else _prompt(app, eppa_pbd, catalogo["profe"], accion))
    datos = texto.split("=== DATOS ===")[1]
    assert LINEA in datos
    assert "respétalo siempre: no propongas, no sugieras y no marques como faltante" in texto


def test_sin_acuerdo_no_hay_linea(app, eppa_pbd, catalogo):  # noqa: F811
    assert "Acuerdo de alcance" not in _prompt(app, eppa_pbd, catalogo["profe"], "ideas").split("=== DATOS ===")[1]


def test_nota_de_la_asignatura_tambien_va(app, eppa_pbd, catalogo):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE asignatura_modulo SET nota_alcance = 'Sin redes' WHERE id = %s", (catalogo["asig"]["PBD"],))
    assert "Acuerdo de alcance de la asignatura: Sin redes" in _prompt(app, eppa_pbd, catalogo["profe"], "ideas")


def test_comentarios_no_van_a_la_ia(app, profe, eppa_pbd, catalogo):  # noqa: F811
    for slug in ("h", "revision"):
        profe.post(f"/eppa/{eppa_pbd}/{slug}/comentarios", data={"texto": "Agreguen SQL avanzado ZQX-123"})
    assert "ZQX-123" not in _prompt(app, eppa_pbd, catalogo["profe"], "ideas")
    assert "ZQX-123" not in _prompt(app, eppa_pbd, catalogo["profe"], "revisar")
    assert "ZQX-123" not in prompt_alineacion(app, eppa_pbd, catalogo["profe"])


# --- Verificación de la respuesta ------------------------------------------------------------------

def _ideas(profe, eppa):  # noqa: F811
    return profe.post(f"/eppa/{eppa}/ia/h/ideas", data={**H, "confirmado_pii": "1"})


def test_respuesta_con_termino_excluido_reintenta_una_vez(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    _acordar(profe, eppa_pbd)
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["- Opción 1: diseñar una Base de Datos de turnos.",
                             "- Opción 1: un diagrama de flujo de los turnos."]
    html = _ideas(profe, eppa_pbd).get_data(as_text=True)
    assert len(groq_guion.peticiones) == 2
    corrector = groq_guion.peticiones[1]["messages"][2]["content"]
    assert "base de datos" in corrector and "acuerdo de alcance" in corrector
    assert "diagrama de flujo de los turnos" in html and "Base de Datos de turnos" not in html
    assert "temas que el acuerdo excluye" not in html


def test_si_vuelve_a_fallar_muestra_la_respuesta_con_aviso(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    _acordar(profe, eppa_pbd)
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["- Opción 1: practicar consultas SQL."]
    html = _ideas(profe, eppa_pbd).get_data(as_text=True)
    assert len(groq_guion.peticiones) == 2
    assert "practicar consultas SQL" in html and "temas que el acuerdo excluye" in html


def test_sin_acuerdo_no_se_reintenta(app, profe, eppa_pbd, groq_guion):  # noqa: F811
    usar_groq(app, "ayuda")
    groq_guion.respuestas = ["- Opción 1: diseñar una base de datos."]
    _ideas(profe, eppa_pbd)
    assert len(groq_guion.peticiones) == 1


@pytest.mark.parametrize("texto, esperado", [
    ("Usar una BASE DE DATOS", ["base de datos"]),
    ("las bases de datos y el SQL", ["bases de datos", "SQL"]),
    ("una subconsulta", []),           # palabra completa: "consultas" no calza dentro de otra palabra
    ("Consultas al docente", ["consultas"]),
])
def test_buscar_terminos(texto, esperado):
    terminos = ["base de datos", "bases de datos", "SQL", "consultas"]
    assert terminos_alcance.buscar(texto, terminos) == esperado


@pytest.mark.parametrize("acuerdo", ["", ACUERDO])
def test_guardar_sin_cambios_no_dice_que_esta_cerrada(app, profe, eppa_pbd, acuerdo):  # noqa: F811
    """Caso real (2026-12-17): MariaDB cuenta 0 filas si nada cambia; no es una EPPA cerrada."""
    _acordar(profe, eppa_pbd, acuerdo)
    html = profe.get(_acordar(profe, eppa_pbd, acuerdo).headers["Location"]).get_data(as_text=True)
    assert "está cerrada" not in html
    assert ("Acuerdo guardado" if acuerdo else "Acuerdo borrado") in html


def test_guardar_en_una_eppa_cerrada_si_lo_avisa(app, profe, eppa_pbd):  # noqa: F811
    with app.app_context():
        ejecutar("UPDATE eppa SET estado = 'cerrada' WHERE id = %s", (eppa_pbd,))
    html = profe.get(_acordar(profe, eppa_pbd).headers["Location"]).get_data(as_text=True)
    assert "La EPPA está cerrada: no se puede editar." in html
