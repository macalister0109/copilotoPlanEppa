"""T32 – EPPA A–M en texto (C21): mismo armado para "Copiar EPPA" y, luego, para el Word (T33)."""
import html as html_lib

from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t29_chequeos import _completar

from app.db import ejecutar
from app.eppa import modelo as m
from app.services import exportar

LETRAS = list("ABCDEFGHIJKLM")


def _llenar(app, eppa, catalogo, crear_usuario):  # noqa: F811
    ids = _completar(app, eppa)
    ana = crear_usuario(email="ana@colegio.cl", nombre="Ana Pérez", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, ana))
        ejecutar("INSERT INTO eppa_curso (eppa_id, curso_id) VALUES (%s, %s)", (eppa, catalogo["cursos"]["3G"]))
        ejecutar("UPDATE eppa SET titulo = 'El Kiosquito', estrategias_sel = '[\"ABP\"]', "
                 "estrategia = 'El kiosco necesita un sistema.', meta = 'Construir un menú cíclico.', "
                 "tarea_autentica = 'Sistema de caja del kiosco', descripcion = 'Unidad de ciclos.', "
                 "contenido_declarativo = 'Ciclos Para, Mientras y Repetir', enfasis_sel = '[\"Autonomía\"]', "
                 "enfasis_detalle = 'Depuran sus propios errores.', rasgos_sel = '[\"Presencia\"]', "
                 "sello_marista = 'Acompañamiento en el laboratorio.', aprendizaje_de_todos = 'Tutoría entre pares.', "
                 "materiales = 'Laboratorio\nProyector', anexos = 'Guía 05' WHERE id = %s", (eppa,))
        ejecutar("UPDATE eppa_meta_parcial SET texto = 'Diferenciar ciclos' WHERE id = %s", (ids["meta"],))
        meta2 = ejecutar("INSERT INTO eppa_meta_parcial (eppa_id, orden, texto) VALUES (%s, 2, 'Usar acumuladores')",
                         (eppa,))
        ejecutar("UPDATE eppa_actividad SET descripcion = 'Rompiendo la rutina', horas = 6 WHERE id = %s",
                 (ids["act"],))
        act2 = ejecutar("INSERT INTO eppa_actividad (eppa_id, orden, meta_parcial_id, descripcion, horas) "
                        "VALUES (%s, 2, %s, 'Proyecto Kiosco', 2)", (eppa, meta2))
        ejecutar("INSERT INTO eppa_evaluacion (eppa_id, actividad_id, proposito, instrumento, que_evalua) "
                 "VALUES (%s, %s, 'sumativa', 'Rúbrica', 'El menú se repite')", (eppa, act2))
    return ana


def _cuadros(app, eppa, catalogo):  # noqa: F811
    with app.app_context():
        return exportar.armar_eppa_a_m(m.obtener(eppa, catalogo["profe"]))


def test_trece_cuadros_en_orden(app, eppa, catalogo):  # noqa: F811
    cuadros = _cuadros(app, eppa, catalogo)
    assert [c["letra"] for c in cuadros] == LETRAS
    assert [c["titulo"] for c in cuadros][:3] == ["Datos", "Título", "Duración"]
    assert cuadros[-1]["titulo"] == "Anexos pedagógicos"


def test_contenido_de_cada_cuadro(app, eppa, catalogo, crear_usuario):  # noqa: F811
    _llenar(app, eppa, catalogo, crear_usuario)
    c = {x["letra"]: x["parrafos"] for x in _cuadros(app, eppa, catalogo)}
    assert c["A"] == ["NOMBRE PROFESOR: Macarena, Ana Pérez", "ASIGNATURA: Programación y bases de datos",
                      "NIVEL: Tercero Medio", "CURSO: F, G"]
    assert c["B"] == ["El Kiosquito"]
    assert c["C"] == ["8 horas pedagógicas"]
    assert c["D"] == ["ABP", "El kiosco necesita un sistema."]
    assert c["E"] == ["Unidad de ciclos."]
    assert c["F"] == ["OA 1: Texto de OA 1 (Programa 2015)",
                      "Aprendizaje Esperado 1.1: Construye algoritmos y diagramas de flujo, en forma estructurada.",
                      "Contenidos declarativos: Ciclos Para, Mientras y Repetir"]
    assert c["G"] == ["Énfasis colegial: Autonomía", "Depuran sus propios errores.",
                      "Estilo marista: Presencia", "Acompañamiento en el laboratorio.",
                      "Aprendizaje de todos: Tutoría entre pares."]
    assert c["H"] == ["Construir un menú cíclico.", "Tarea auténtica: Sistema de caja del kiosco"]
    assert c["I"] == ["1. Diferenciar ciclos", "2. Usar acumuladores"]
    assert c["J"] == ["1. Rompiendo la rutina (meta parcial 1 · 6 h)", "2. Proyecto Kiosco (meta parcial 2 · 2 h)"]
    assert c["K"] == ["1. Formativa · Rúbrica · actividad 1", "2. Sumativa · Rúbrica · actividad 2: El menú se repite"]
    assert c["L"] == ["Laboratorio", "Proyector"]
    assert c["M"] == ["Guía 05"]


def test_texto_para_copiar(app, eppa, catalogo, crear_usuario):  # noqa: F811
    _llenar(app, eppa, catalogo, crear_usuario)
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        texto = exportar.texto_a_m(e, exportar.armar_eppa_a_m(e))
    assert texto.startswith("EPPA 03 · Programación y bases de datos · 2026 · Período 1\n")
    posiciones = [texto.index(f"\n{x} · ") for x in LETRAS]
    assert posiciones == sorted(posiciones)
    assert "B · Título\nEl Kiosquito\n" in texto
    assert "**" not in texto and "#" not in texto  # texto plano, sin markdown


def test_vacios_se_marcan(app, eppa, catalogo):  # noqa: F811
    with app.app_context():
        e = m.obtener(eppa, catalogo["profe"])
        texto = exportar.texto_a_m(e, exportar.armar_eppa_a_m(e))
    assert "B · Título\n(sin completar)\n" in texto


def test_pagina_exportar(app, profe, eppa, catalogo, crear_usuario):  # noqa: F811
    _llenar(app, eppa, catalogo, crear_usuario)
    r = profe.get(f"/eppa/{eppa}/exportar")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Copiar EPPA" in html and 'data-ia-copiar="texto-eppa"' in html
    assert 'id="texto-eppa"' in html and "readonly" in html
    assert "L · Materiales pedagógicos" in html and "Texto de OA 1 (Programa 2015)" in html
    texto = html_lib.unescape(html)
    assert "EPPA 03 · Programación y bases de datos · 2026 · Período 1" in texto


def test_codocente_exporta_y_ajeno_no(app, client, eppa, catalogo, crear_usuario):  # noqa: F811
    _llenar(app, eppa, catalogo, crear_usuario)
    login(client, email="ana@colegio.cl")
    assert client.get(f"/eppa/{eppa}/exportar").status_code == 200
    crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    client.post("/auth/logout")
    login(client, email="otra@colegio.cl")
    assert client.get(f"/eppa/{eppa}/exportar").status_code == 404


def test_enlace_desde_la_revision(profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert f'href="/eppa/{eppa}/exportar"' in html
