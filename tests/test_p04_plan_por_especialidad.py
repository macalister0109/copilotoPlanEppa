"""Profesores por especialidad · P04 – «Nuevo plan anual» con asignaturas y cursos de las especialidades (C4–C9)."""
import pytest
from conftest import login

from app.db import consultar, ejecutar


@pytest.fixture
def escuela(app, bd, crear_usuario):
    """Programación, Construcciones metálicas y FG, con una asignatura vigente y cursos 2026 de cada una."""
    admin = crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    ids = {"profe": crear_usuario(email="profe@colegio.cl", nombre="Profe")}
    with app.app_context():
        for clave, nombre, clase in (("prog", "Programación", "especialidad"),
                                     ("cm", "Construcciones metálicas", "especialidad"),
                                     ("fg", "Formación General", "formacion_general")):
            ids[clave] = ejecutar("INSERT INTO especialidad (nombre, clase) VALUES (%s, %s)", (nombre, clase))
        for clave, esp, nombre, tipo in (("pbd", "prog", "Programación y bases de datos", "EMTP"),
                                         ("corte", "cm", "Corte y soldadura", "EMTP"),
                                         ("len", "fg", "Lengua y literatura", "FG")):
            aid = ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                           "VALUES (%s, %s, %s, '3° medio')", (ids[esp], nombre, tipo))
            pid = ejecutar("INSERT INTO programa (titulo, tipo, especialidad_id, version, anio_vigencia_desde, "
                           "vigente, pdf_ruta, pdf_sha256, pdf_paginas, subido_por) "
                           "VALUES (%s, %s, %s, 'v', 2016, TRUE, %s, %s, 10, %s)",
                           (nombre, tipo, ids[esp], f"{clave}.pdf", clave.ljust(64, "0"), admin))
            ejecutar("INSERT INTO programa_tramo (programa_id, asignatura_modulo_id, etiqueta, pagina_desde, "
                     "pagina_hasta, estado) VALUES (%s, %s, 'M', 1, 2, 'aprobado')", (pid, aid))
            ids[clave] = aid
        ids["3F"] = ejecutar("INSERT INTO curso (anio, nivel, letra, especialidad_id) VALUES (2026, 3, 'F', %s)",
                             (ids["prog"],))
        ids["3G"] = ejecutar("INSERT INTO curso (anio, nivel, letra, especialidad_id) VALUES (2026, 3, 'G', %s)",
                             (ids["cm"],))
        ids["1A"] = ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (2026, 1, 'A')")
    return ids


def _asignar(app, usuario_id, *especialidades):
    with app.app_context():
        for e in especialidades:
            ejecutar("INSERT INTO usuario_especialidad VALUES (%s, %s)", (usuario_id, e))


def _pagina(client):
    return client.get("/planes/nuevo?anio=2026").get_data(as_text=True)


def _cursos(html):
    return {c for c in ("3° F", "3° G", "1° A") if c in html}


def test_profesor_de_programacion(app, client, escuela):
    _asignar(app, escuela["profe"], escuela["prog"])
    login(client)
    html = _pagina(client)
    assert "Programación y bases de datos" in html
    assert "Corte y soldadura" not in html and "Lengua y literatura" not in html
    assert _cursos(html) == {"3° F"}


def test_profesor_con_dos_especialidades(app, client, escuela):
    _asignar(app, escuela["profe"], escuela["prog"], escuela["cm"])
    login(client)
    html = _pagina(client)
    assert "Programación y bases de datos" in html and "Corte y soldadura" in html
    assert "Lengua y literatura" not in html
    assert _cursos(html) == {"3° F", "3° G"}


def test_profesor_de_formacion_general_ve_todos_los_cursos(app, client, escuela):
    _asignar(app, escuela["profe"], escuela["fg"])
    login(client)
    html = _pagina(client)
    assert "Lengua y literatura" in html
    assert "Programación y bases de datos" not in html and "Corte y soldadura" not in html
    assert _cursos(html) == {"3° F", "3° G", "1° A"}


def test_profesor_sin_especialidad_ve_un_aviso(client, escuela):
    login(client)
    html = _pagina(client)
    assert "Aún no tienes una especialidad asignada" in html
    assert "Programación y bases de datos" not in html and _cursos(html) == set()
    assert 'name="asignatura_modulo_id"' not in html


@pytest.mark.parametrize("asignatura, curso", [("corte", "3F"), ("pbd", "3G")])
def test_post_fuera_de_la_especialidad_se_rechaza(app, client, escuela, asignatura, curso):
    _asignar(app, escuela["profe"], escuela["prog"])
    login(client)
    r = client.post("/planes/nuevo", data={"anio": "2026", "asignatura_modulo_id": str(escuela[asignatura]),
                                           "cursos": [str(escuela[curso])]})
    assert r.status_code == 200
    with app.app_context():
        assert consultar("SELECT id FROM plan_anual") == []


def test_post_dentro_de_la_especialidad_crea_el_plan(app, client, escuela):
    _asignar(app, escuela["profe"], escuela["prog"])
    login(client)
    r = client.post("/planes/nuevo", data={"anio": "2026", "asignatura_modulo_id": str(escuela["pbd"]),
                                           "cursos": [str(escuela["3F"])]})
    assert r.status_code == 302


def test_plan_existente_sigue_visible_al_cambiar_de_especialidad(app, client, escuela):
    _asignar(app, escuela["profe"], escuela["prog"])
    login(client)
    client.post("/planes/nuevo", data={"anio": "2026", "asignatura_modulo_id": str(escuela["pbd"]),
                                       "cursos": [str(escuela["3F"])]})
    with app.app_context():
        plan_id = consultar("SELECT id FROM plan_anual")[0]["id"]
        ejecutar("DELETE FROM usuario_especialidad WHERE usuario_id = %s", (escuela["profe"],))
        ejecutar("INSERT INTO usuario_especialidad VALUES (%s, %s)", (escuela["profe"], escuela["cm"]))
    assert "Programación y bases de datos" in client.get("/planes").get_data(as_text=True)
    assert client.get(f"/planes/{plan_id}").status_code == 200
