"""T19 – Vigencia: un solo programa vigente por asignatura/módulo (C10)."""
import secrets

import pytest
from conftest import login

from app.db import consultar_uno, ejecutar
from app.programas.vigencia import objetivos_disponibles, programa_vigente


@pytest.fixture
def datos(app, bd, crear_usuario):
    """Catálogo mínimo y un creador de programas con tramos (directo en la BD)."""
    admin = crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    with app.app_context():
        esp = ejecutar("INSERT INTO especialidad (nombre) VALUES ('Programación')")
        asig = {n: ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                            "VALUES (%s, %s, 'EMTP', '3° medio')", (esp, n))
                for n in ("PBD", "SO", "Redes")}

    def programa(titulo, tramos, vigente=False):
        """`tramos`: [(asignatura, estado, [códigos de OA])]."""
        with app.app_context():
            sha = secrets.token_hex(32)
            pid = ejecutar(
                "INSERT INTO programa (titulo, tipo, especialidad_id, version, anio_vigencia_desde, "
                "vigente, pdf_ruta, pdf_sha256, pdf_paginas, subido_por) "
                "VALUES (%s, 'EMTP', %s, %s, 2016, %s, %s, %s, 10, %s)",
                (titulo, esp, titulo, vigente, f"{sha}.pdf", sha, admin))
            for n, (a, estado, codigos) in enumerate(tramos):
                t = ejecutar("INSERT INTO programa_tramo (programa_id, asignatura_modulo_id, etiqueta, "
                             "pagina_desde, pagina_hasta, estado) VALUES (%s, %s, %s, %s, %s, %s)",
                             (pid, asig[a], f"Tramo {n}", n + 1, n + 1, estado))
                for orden, codigo in enumerate(codigos):
                    ejecutar("INSERT INTO objetivo (tramo_id, asignatura_modulo_id, codigo, tipo, texto, orden) "
                             "VALUES (%s, %s, %s, 'OA', %s, %s)",
                             (t, asig[a], codigo, f"{titulo} {codigo}", orden))
        return pid
    return {"asig": asig, "programa": programa}


@pytest.fixture
def admin(client, datos):
    login(client, email="admin@colegio.cl")
    return client


def _vigente(app, pid):
    with app.app_context():
        return bool(consultar_uno("SELECT vigente FROM programa WHERE id = %s", (pid,))["vigente"])


def _marcar(client, pid, accion="marcar"):
    return client.post(f"/programas/{pid}/vigencia", data={"accion": accion},
                       follow_redirects=True).data.decode()


# --- Marcar y desmarcar ----------------------------------------------------------------------

def test_marcar_desmarca_otras_versiones_del_mismo_modulo(app, admin, datos):
    viejo = datos["programa"]("Programa 2015", [("PBD", "aprobado", ["OA 1"])], vigente=True)
    otro = datos["programa"]("Programa Redes", [("Redes", "aprobado", ["OA 9"])], vigente=True)
    nuevo = datos["programa"]("Programa 2024", [("PBD", "aprobado", ["OA 1"])])
    html = _marcar(admin, nuevo)
    assert "Programa vigente: Programa 2024" in html
    assert "Se quitó la vigencia a: Programa 2015" in html
    assert _vigente(app, nuevo) and not _vigente(app, viejo)
    assert _vigente(app, otro)  # otro módulo: no se toca


def test_avisa_modulos_que_quedan_sin_programa_vigente(app, admin, datos):
    datos["programa"]("Programa 2015", [("PBD", "aprobado", ["OA 1"]),
                                        ("SO", "aprobado", ["OA 2"])], vigente=True)
    nuevo = datos["programa"]("Programa 2024", [("PBD", "aprobado", ["OA 1"])])
    html = _marcar(admin, nuevo)
    assert "quedan sin programa vigente: SO" in html


def test_sin_tramos_aprobados_no_se_marca(app, admin, datos):
    pid = datos["programa"]("Sin aprobar", [("PBD", "extraido", [])])
    assert "al menos un tramo aprobado" in _marcar(admin, pid)
    assert not _vigente(app, pid)


def test_quitar_vigencia(app, admin, datos):
    pid = datos["programa"]("P", [("PBD", "aprobado", ["OA 1"])], vigente=True)
    assert "Se quitó la vigencia" in _marcar(admin, pid, "desmarcar")
    assert not _vigente(app, pid)


def test_accion_invalida(admin, datos):
    pid = datos["programa"]("P", [("PBD", "aprobado", ["OA 1"])])
    assert admin.post(f"/programas/{pid}/vigencia", data={"accion": "otra"}).status_code == 400


def test_acceso(app, client, datos, crear_usuario):
    pid = datos["programa"]("P", [("PBD", "aprobado", ["OA 1"])])
    login(client, email="admin@colegio.cl")
    assert client.post("/programas/999999/vigencia", data={"accion": "marcar"}).status_code == 404
    client.post("/auth/logout")
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client, email="profe@colegio.cl")
    assert client.post(f"/programas/{pid}/vigencia", data={"accion": "marcar"}).status_code == 403


def test_detalle_muestra_el_boton_segun_estado(app, admin, datos):
    pid = datos["programa"]("P", [("PBD", "aprobado", ["OA 1"])])
    html = admin.get(f"/programas/{pid}").data.decode()
    assert "Marcar como vigente" in html and "Quitar vigencia" not in html
    _marcar(admin, pid)
    html = admin.get(f"/programas/{pid}").data.decode()
    assert "Quitar vigencia" in html and "Vigente" in html


# --- Selector de OA (para T20 y T24) -------------------------------------------------------------

def test_programa_vigente(app, datos):
    pid = datos["programa"]("P", [("PBD", "aprobado", ["OA 1"])], vigente=True)
    with app.app_context():
        assert programa_vigente(datos["asig"]["PBD"]) == pid
        assert programa_vigente(datos["asig"]["SO"]) is None


def test_objetivos_disponibles_solo_del_vigente_y_aprobados(app, datos):
    datos["programa"]("Viejo", [("PBD", "aprobado", ["OA 1", "OA 2"])])
    vig = datos["programa"]("Nuevo", [("PBD", "aprobado", ["OA 1", "OA 3"]),
                                      ("PBD", "extraido", ["OA 7"]),
                                      ("SO", "aprobado", ["OA 5"])], vigente=True)
    with app.app_context():
        oas = objetivos_disponibles(datos["asig"]["PBD"])
    assert [o["codigo"] for o in oas] == ["OA 1", "OA 3"]
    assert all(o["texto"].startswith("Nuevo") and o["programa_id"] == vig for o in oas)


def test_objetivos_del_programa_del_plan_aunque_ya_no_sea_vigente(app, datos):
    viejo = datos["programa"]("Viejo", [("PBD", "aprobado", ["OA 1", "OA 2"])])
    datos["programa"]("Nuevo", [("PBD", "aprobado", ["OA 1"])], vigente=True)
    with app.app_context():
        oas = objetivos_disponibles(datos["asig"]["PBD"], programa_id=viejo)
    assert [o["texto"] for o in oas] == ["Viejo OA 1", "Viejo OA 2"]


def test_sin_programa_vigente_no_hay_objetivos(app, datos):
    datos["programa"]("Sin vigencia", [("PBD", "aprobado", ["OA 1"])])
    with app.app_context():
        assert objetivos_disponibles(datos["asig"]["PBD"]) == []
