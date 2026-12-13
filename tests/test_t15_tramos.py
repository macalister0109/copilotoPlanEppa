"""T15 – Tramos de un programa: texto por página y creación de tramos (C6)."""
import io
import os

import pytest
from conftest import login
from pdfs import pdf_con_texto

from app.db import consultar, consultar_uno, ejecutar

PAGINAS = 30  # para probar el límite de 25 páginas por tramo


@pytest.fixture
def admin(app, client, crear_usuario, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


@pytest.fixture
def catalogo(app, bd):
    with app.app_context():
        esp = ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", ("Programación",))
        asig = ejecutar(
            "INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
            "VALUES (%s, %s, 'EMTP', '3° medio')", (esp, "Programación y bases de datos"))
    return {"esp": esp, "asig": asig}


@pytest.fixture
def programa(app, admin, catalogo):
    """Sube un PDF de 30 páginas con el texto 'Contenido de la pagina N' y devuelve su id."""
    contenido = pdf_con_texto([f"Contenido de la pagina {n}" for n in range(1, PAGINAS + 1)])
    r = admin.post("/programas/nuevo", content_type="multipart/form-data", data={
        "titulo": "Programa Programación", "tipo": "EMTP", "especialidad_id": str(catalogo["esp"]),
        "version": "Decreto 954/2015", "anio_vigencia_desde": "2016",
        "pdf": (io.BytesIO(contenido), "programa.pdf")})
    assert r.status_code == 302
    with app.app_context():
        return consultar_uno("SELECT id FROM programa")["id"]


def _tramo(admin, programa, catalogo, **cambios):
    datos = {"asignatura_modulo_id": str(catalogo["asig"]), "etiqueta": "Módulo 3: PBD",
             "pagina_desde": "5", "pagina_hasta": "12"}
    datos.update(cambios)
    return admin.post(f"/programas/{programa}/tramos", data=datos)


def _tramos(app):
    with app.app_context():
        return consultar("SELECT * FROM programa_tramo ORDER BY id")


# --- Acceso --------------------------------------------------------------------

def test_detalle_solo_admin(app, client, crear_usuario, programa):
    client.post("/auth/logout")
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client, email="profe@colegio.cl")
    assert client.get(f"/programas/{programa}").status_code == 403
    assert client.post(f"/programas/{programa}/tramos", data={}).status_code == 403


def test_programa_inexistente(admin, bd):
    assert admin.get("/programas/999999").status_code == 404
    assert admin.post("/programas/999999/tramos", data={}).status_code == 404


def test_listado_enlaza_al_detalle(admin, programa):
    assert f'href="/programas/{programa}"' in admin.get("/programas").data.decode()


# --- Texto por página -------------------------------------------------------------

def test_detalle_muestra_texto_de_la_pagina_pedida(admin, programa):
    html = admin.get(f"/programas/{programa}?pagina=7").data.decode()
    assert "Contenido de la pagina 7" in html
    assert "Contenido de la pagina 8" not in html
    assert "Página 7 de 30" in html
    assert f"/programas/{programa}?pagina=6" in html and f"/programas/{programa}?pagina=8" in html


def test_detalle_parte_en_la_pagina_1(admin, programa):
    assert "Contenido de la pagina 1<" in admin.get(f"/programas/{programa}").data.decode()


@pytest.mark.parametrize("pagina", ["0", "31", "abc"])
def test_pagina_fuera_de_rango_vuelve_a_la_1(admin, programa, pagina):
    html = admin.get(f"/programas/{programa}?pagina={pagina}").data.decode()
    assert "Página 1 de 30" in html


def test_pdf_ausente_en_disco_no_rompe(app, admin, programa):
    with app.app_context():
        ruta = consultar_uno("SELECT pdf_ruta FROM programa")["pdf_ruta"]
    os.remove(os.path.join(app.config["UPLOAD_DIR"], ruta))
    r = admin.get(f"/programas/{programa}")
    assert r.status_code == 200
    assert "No se encuentra el archivo PDF" in r.data.decode()


# --- Crear tramo ------------------------------------------------------------------

def test_crear_tramo(app, admin, programa, catalogo):
    r = _tramo(admin, programa, catalogo)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/programas/{programa}")
    [t] = _tramos(app)
    assert (t["programa_id"], t["asignatura_modulo_id"]) == (programa, catalogo["asig"])
    assert (t["pagina_desde"], t["pagina_hasta"]) == (5, 12)
    assert t["etiqueta"] == "Módulo 3: PBD" and t["estado"] == "pendiente"

    html = admin.get(f"/programas/{programa}").data.decode()
    assert "Módulo 3: PBD" in html and "págs. 5–12" in html
    assert "Programación y bases de datos" in html and "Pendiente" in html
    assert f"/programas/{programa}?pagina=5" in html  # ver el texto desde el inicio del tramo


def test_tramo_de_25_paginas_es_valido(app, admin, programa, catalogo):
    _tramo(admin, programa, catalogo, pagina_desde="1", pagina_hasta="25")
    assert len(_tramos(app)) == 1


def test_listado_cuenta_tramos(admin, programa, catalogo):
    _tramo(admin, programa, catalogo)
    assert "1 tramo (0 aprobados)" in admin.get("/programas").data.decode()


@pytest.mark.parametrize("cambios,mensaje", [
    ({"pagina_desde": "1", "pagina_hasta": "26"}, "máximo 25 páginas"),
    ({"pagina_desde": "12", "pagina_hasta": "5"}, "no puede ser anterior"),
    ({"pagina_desde": "25", "pagina_hasta": "31"}, "entre 1 y 30"),
    ({"pagina_desde": "0"}, "entre 1 y 30"),
    ({"pagina_hasta": "x"}, "entre 1 y 30"),
    ({"asignatura_modulo_id": "999999"}, "Elige la asignatura o módulo"),
    ({"etiqueta": "   "}, "Escribe una etiqueta"),
    ({"etiqueta": "x" * 151}, "hasta 150 caracteres"),
])
def test_validaciones_del_tramo(app, admin, programa, catalogo, cambios, mensaje):
    r = _tramo(admin, programa, catalogo, **cambios)
    assert r.status_code == 200
    assert mensaje in r.data.decode()
    assert _tramos(app) == []


def test_error_conserva_lo_escrito(admin, programa, catalogo):
    html = _tramo(admin, programa, catalogo, etiqueta="Unidad 2 guardada",
                  pagina_hasta="99").data.decode()
    assert "Unidad 2 guardada" in html


def test_asignatura_inactiva_no_se_ofrece(app, admin, programa, catalogo):
    with app.app_context():
        ejecutar("UPDATE asignatura_modulo SET activo = FALSE WHERE id = %s", (catalogo["asig"],))
    assert "Elige la asignatura o módulo" in _tramo(admin, programa, catalogo).data.decode()
