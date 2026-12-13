"""T14 – Subida de programas de estudio en PDF (C5)."""
import hashlib
import io

import pytest
from conftest import login
from pypdf import PdfWriter

from app.db import consultar_uno, ejecutar


def pdf_de(paginas=3, marca=""):
    """PDF en memoria con `paginas` hojas en blanco; `marca` cambia el contenido (y el hash)."""
    w = PdfWriter()
    for _ in range(paginas):
        w.add_blank_page(width=595, height=842)
    if marca:
        w.add_metadata({"/Title": marca})
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


@pytest.fixture
def carpeta(app, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    return tmp_path


@pytest.fixture
def esp_id(app, bd):
    with app.app_context():
        return ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", ("Programación",))


@pytest.fixture
def admin(client, crear_usuario, carpeta):
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _datos(esp_id, contenido, nombre="programa.pdf", **cambios):
    datos = {"titulo": "Programa Especialidad Programación", "tipo": "EMTP",
             "especialidad_id": str(esp_id), "version": "Decreto 954/2015",
             "anio_vigencia_desde": "2016", "pdf": (io.BytesIO(contenido), nombre)}
    datos.update(cambios)
    return datos


def _subir(client, datos):
    return client.post("/programas/nuevo", data=datos, content_type="multipart/form-data")


def _programas(app):
    with app.app_context():
        return consultar_uno("SELECT COUNT(*) AS n FROM programa")["n"]


# --- Acceso --------------------------------------------------------------------

def test_solo_admin(client, crear_usuario, carpeta):
    assert client.get("/programas/nuevo").status_code == 302  # sin sesión → login
    crear_usuario(roles=["profesor"])
    login(client)
    assert client.get("/programas").status_code == 403
    assert client.get("/programas/nuevo").status_code == 403


def test_formulario_nuevo(admin, esp_id):
    html = admin.get("/programas/nuevo").data.decode()
    assert 'enctype="multipart/form-data"' in html
    assert "Programación" in html  # especialidades en el selector


# --- Subida --------------------------------------------------------------------

def test_subida_guarda_pdf_por_hash_y_cuenta_paginas(app, admin, esp_id, carpeta):
    contenido = pdf_de(paginas=3)
    r = _subir(admin, _datos(esp_id, contenido))
    assert r.status_code == 302 and r.headers["Location"].endswith("/programas")

    sha = hashlib.sha256(contenido).hexdigest()
    with app.app_context():
        p = consultar_uno("SELECT p.*, u.email FROM programa p "
                          "JOIN usuario u ON u.id = p.subido_por")
    assert p["pdf_sha256"] == sha
    assert p["pdf_paginas"] == 3
    assert p["pdf_ruta"] == f"{sha}.pdf"
    assert p["tipo"] == "EMTP" and p["version"] == "Decreto 954/2015"
    assert p["anio_vigencia_desde"] == 2016 and not p["vigente"]
    assert p["email"] == "admin@colegio.cl"
    assert (carpeta / f"{sha}.pdf").read_bytes() == contenido


def test_listado_muestra_estado_y_vigencia(app, admin, esp_id):
    _subir(admin, _datos(esp_id, pdf_de(paginas=2)))
    html = admin.get("/programas").data.decode()
    assert "Programa Especialidad Programación" in html
    assert "2 páginas" in html
    assert "Sin tramos" in html
    assert "No vigente" in html


def test_duplicado_avisa_y_no_guarda(app, admin, esp_id, carpeta):
    contenido = pdf_de(paginas=2)
    _subir(admin, _datos(esp_id, contenido))
    r = _subir(admin, _datos(esp_id, contenido, titulo="Otro título"))
    html = r.data.decode()
    assert r.status_code == 200
    assert "ya fue subido" in html and "Programa Especialidad Programación" in html
    assert _programas(app) == 1
    assert len(list(carpeta.iterdir())) == 1


def test_pdfs_distintos_se_guardan_ambos(app, admin, esp_id):
    _subir(admin, _datos(esp_id, pdf_de(marca="uno")))
    _subir(admin, _datos(esp_id, pdf_de(marca="dos"), titulo="Programa FG", tipo="FG"))
    assert _programas(app) == 2


# --- Validaciones ----------------------------------------------------------------

def test_archivo_que_no_es_pdf(app, admin, esp_id, carpeta):
    r = _subir(admin, _datos(esp_id, b"hola, no soy un PDF", nombre="falso.pdf"))
    assert r.status_code == 200
    assert "no es un PDF válido" in r.data.decode()
    assert _programas(app) == 0
    assert list(carpeta.iterdir()) == []


def test_pdf_corrupto(app, admin, esp_id, carpeta):
    r = _subir(admin, _datos(esp_id, b"%PDF-1.7\nbasura sin estructura", nombre="roto.pdf"))
    assert "no es un PDF válido" in r.data.decode()
    assert _programas(app) == 0


def test_sin_archivo(app, admin, esp_id):
    datos = _datos(esp_id, b"")
    del datos["pdf"]
    r = _subir(admin, datos)
    assert "Elige el archivo PDF" in r.data.decode()
    assert _programas(app) == 0


@pytest.mark.parametrize("campo,valor,mensaje", [
    ("titulo", "  ", "Escribe el título"),
    ("tipo", "OTRO", "Elige el tipo"),
    ("especialidad_id", "999999", "Elige la especialidad"),
    ("version", "", "Escribe la versión"),
    ("anio_vigencia_desde", "dos mil", "año de vigencia"),
    ("anio_vigencia_desde", "1850", "año de vigencia"),
])
def test_campos_obligatorios(app, admin, esp_id, campo, valor, mensaje):
    r = _subir(admin, _datos(esp_id, pdf_de(), **{campo: valor}))
    assert r.status_code == 200
    assert mensaje in r.data.decode()
    assert _programas(app) == 0


def test_conserva_lo_escrito_si_hay_error(admin, esp_id):
    r = _subir(admin, _datos(esp_id, pdf_de(), version="", titulo="Mi título guardado"))
    assert "Mi título guardado" in r.data.decode()


def test_archivo_demasiado_grande(app, admin, esp_id):
    app.config["MAX_CONTENT_LENGTH"] = 1024
    r = _subir(admin, _datos(esp_id, pdf_de() + b"0" * 4096))
    assert r.status_code == 413
    assert "demasiado grande" in r.data.decode()
    assert _programas(app) == 0
