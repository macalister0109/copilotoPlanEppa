"""Profesor tutor · U03 – El tutor planifica la Orientación del nivel de su curso (C5–C9)."""
import pytest
from conftest import CLAVE, login
from test_p04_plan_por_especialidad import _asignar, _pagina, escuela  # noqa: F401  (fixture compartida)

from app.db import consultar, consultar_uno, ejecutar


@pytest.fixture
def orientacion(app, escuela):  # noqa: F811
    """Orientación de 3° y de 4° medio (FG, vigentes) y un curso 4° H sin especialidad."""
    with app.app_context():
        admin = consultar_uno("SELECT id FROM usuario WHERE email = 'admin@colegio.cl'")["id"]
        for clave, nivel in (("or3", "3° medio"), ("or4", "4° medio")):
            aid = ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel, orientacion) "
                           "VALUES (%s, 'Orientación', 'FG', %s, TRUE)", (escuela["fg"], nivel))
            pid = ejecutar("INSERT INTO programa (titulo, tipo, especialidad_id, version, anio_vigencia_desde, "
                           "vigente, pdf_ruta, pdf_sha256, pdf_paginas, subido_por) "
                           "VALUES ('Orientación', 'FG', %s, 'v', 2016, TRUE, %s, %s, 10, %s)",
                           (escuela["fg"], f"{clave}.pdf", clave.ljust(64, "1"), admin))
            ejecutar("INSERT INTO programa_tramo (programa_id, asignatura_modulo_id, etiqueta, pagina_desde, "
                     "pagina_hasta, estado) VALUES (%s, %s, 'M', 1, 2, 'aprobado')", (pid, aid))
            escuela[clave] = aid
        escuela["4H"] = ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (2026, 4, 'H')")
    return escuela


def _tutor_de(app, usuario_id, curso_id):
    with app.app_context():
        ejecutar("UPDATE curso SET tutor_id = %s WHERE id = %s", (usuario_id, curso_id))


def _crear(client, asignatura, *cursos):
    return client.post("/planes/nuevo", data={"anio": "2026", "asignatura_modulo_id": str(asignatura),
                                              "cursos": [str(c) for c in cursos]})


def _planes(app):
    with app.app_context():
        return consultar("SELECT id FROM plan_anual")


def test_tutor_de_programacion_ve_la_orientacion_de_su_nivel(app, client, orientacion):
    _asignar(app, orientacion["profe"], orientacion["prog"])
    _tutor_de(app, orientacion["profe"], orientacion["3F"])
    login(client)
    html = _pagina(client)
    assert f'value="{orientacion["or3"]}"' in html and "Programación y bases de datos" in html
    assert f'value="{orientacion["or4"]}"' not in html and "Lengua y literatura" not in html


def test_tutor_ve_su_curso_aunque_sea_de_otra_especialidad(app, client, orientacion):
    _asignar(app, orientacion["profe"], orientacion["prog"])
    _tutor_de(app, orientacion["profe"], orientacion["4H"])
    login(client)
    html = _pagina(client)
    assert f'value="{orientacion["or4"]}"' in html and "4° H" in html


def test_profesor_fg_no_tutor_no_ve_orientacion(app, client, orientacion):
    _asignar(app, orientacion["profe"], orientacion["fg"])
    login(client)
    html = _pagina(client)
    assert "Lengua y literatura" in html
    assert f'value="{orientacion["or3"]}"' not in html and f'value="{orientacion["or4"]}"' not in html


def test_profesor_fg_tutor_ve_orientacion(app, client, orientacion):
    _asignar(app, orientacion["profe"], orientacion["fg"])
    _tutor_de(app, orientacion["profe"], orientacion["3F"])
    login(client)
    html = _pagina(client)
    assert f'value="{orientacion["or3"]}"' in html and f'value="{orientacion["or4"]}"' not in html


def test_tutor_sin_especialidad_ve_su_orientacion_sin_aviso(app, client, orientacion):
    _tutor_de(app, orientacion["profe"], orientacion["3F"])
    login(client)
    html = _pagina(client)
    assert "Aún no tienes una especialidad asignada" not in html
    assert f'value="{orientacion["or3"]}"' in html and "3° F" in html
    assert "Programación y bases de datos" not in html
    assert _crear(client, orientacion["or3"], orientacion["3F"]).status_code == 302


def test_plan_de_orientacion_solo_con_su_curso(app, client, orientacion):
    _asignar(app, orientacion["profe"], orientacion["prog"])
    _tutor_de(app, orientacion["profe"], orientacion["3F"])
    login(client)
    with app.app_context():
        otro_3 = ejecutar("INSERT INTO curso (anio, nivel, letra, especialidad_id) VALUES (2026, 3, 'P', %s)",
                          (orientacion["prog"],))
    r = _crear(client, orientacion["or3"], orientacion["3F"], otro_3)
    assert r.status_code == 200 and "Orientación solo se planifica para el curso del que eres tutor" in \
        r.get_data(as_text=True)
    assert _crear(client, orientacion["or4"], orientacion["3F"]).status_code == 200
    assert _planes(app) == []
    assert _crear(client, orientacion["or3"], orientacion["3F"]).status_code == 302


def test_tutoria_de_otro_anio_no_cuenta(app, client, orientacion):
    _asignar(app, orientacion["profe"], orientacion["prog"])
    with app.app_context():
        c2025 = ejecutar("INSERT INTO curso (anio, nivel, letra) VALUES (2025, 3, 'F')")
    _tutor_de(app, orientacion["profe"], c2025)
    login(client)
    assert f'value="{orientacion["or3"]}"' not in _pagina(client)


def test_admin_ve_toda_la_orientacion(app, client, orientacion):
    from app.auth.modelo import crear_usuario
    with app.app_context():
        crear_usuario(nombre="Mac", email="mac@colegio.cl", password=CLAVE, roles=["admin", "profesor"])
    login(client, email="mac@colegio.cl")
    html = _pagina(client)
    assert f'value="{orientacion["or3"]}"' in html and f'value="{orientacion["or4"]}"' in html
    client.post("/admin/vista", data={"especialidad_id": str(orientacion["fg"]), "volver": "/"})
    html = _pagina(client)
    assert "Lengua y literatura" in html and f'value="{orientacion["or3"]}"' not in html


def test_admin_tutora_con_ver_como_ve_su_orientacion(app, client, orientacion):
    """Caso real: la admin también es profesora de Programación y tutora de 3° F."""
    from app.auth.modelo import crear_usuario
    with app.app_context():
        mac = crear_usuario(nombre="Mac", email="mac@colegio.cl", password=CLAVE, roles=["admin", "profesor"])
    _tutor_de(app, mac, orientacion["3F"])
    login(client, email="mac@colegio.cl")
    client.post("/admin/vista", data={"especialidad_id": str(orientacion["prog"]), "volver": "/"})
    html = _pagina(client)
    assert "Programación y bases de datos" in html and "Corte y soldadura" not in html
    assert f'value="{orientacion["or3"]}"' in html and f'value="{orientacion["or4"]}"' not in html
    assert _crear(client, orientacion["or3"], orientacion["3F"]).status_code == 302
