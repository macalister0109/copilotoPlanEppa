"""W06a: el admin sube la plantilla del plan anual (validada por sus marcas de texto) y cargar-semillas la
instala desde `FORMATO PLAN ANUAL-<año>.docx` (no desde los llenos «3ro» y «4to» de la misma carpeta)."""
import io

import pytest
from conftest import login
from plantilla_eppa_falsa import docx as plantilla_eppa
from plantilla_plan_anual_falsa import docx as plantilla
from test_t35_accesibilidad import problemas

from app.db import consultar_uno
from app.services import exportar
from app.services import plan_anual_word as paw

URL = "/admin/plantilla-plan-anual"


@pytest.fixture
def admin(app, client, crear_usuario, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


def _subir(cliente, contenido, nombre="FORMATO PLAN ANUAL-2027.docx"):
    return cliente.post(URL, data={"archivo": (io.BytesIO(contenido), nombre)},
                        content_type="multipart/form-data", follow_redirects=True)


# --- Validación ----------------------------------------------------------------------------------

def test_plantilla_completa_es_valida():
    paw.validar_plantilla(plantilla())


@pytest.mark.parametrize("sin, falta", [
    ("titulo", "el título «PLAN ANUAL»"),
    ("datos", "el párrafo «Datos»"),
    ("cuadro", "el cuadro de texto con «NOMBRE PROFESOR:» y «ASIGNATURA:»"),
    ("distribucion", "el párrafo «DISTRIBUCIÓN de los OA»"),
    ("tabla", "la tabla con «NIVEL» y «PERÍODO 1»"),
    ("encabezado", "la tabla con «NIVEL» y «PERÍODO 1»"),
    ("competencias", "la fila «COMPETENCIAS» de la tabla"),
])
def test_falta_una_marca(sin, falta):
    with pytest.raises(paw.PlantillaInvalida) as e:
        paw.validar_plantilla(plantilla(sin=sin))
    assert falta in str(e.value)


def test_no_es_word_o_es_la_de_la_eppa():
    with pytest.raises(paw.PlantillaInvalida, match="no es un Word"):
        paw.validar_plantilla(b"hola")
    with pytest.raises(paw.PlantillaInvalida, match="título «PLAN ANUAL»"):
        paw.validar_plantilla(plantilla_eppa())


# --- Administración ------------------------------------------------------------------------------

def test_solo_admin(app, client, crear_usuario):
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client)
    assert client.get(URL).status_code == 403
    assert _subir(client, plantilla()).status_code == 403


def test_subir_ver_y_descargar(app, admin):
    assert f'href="{URL}"' in admin.get("/admin/").get_data(as_text=True)
    html = admin.get(URL).get_data(as_text=True)
    assert "Aún no hay una plantilla" in html and problemas(html) == []
    html = _subir(admin, plantilla()).get_data(as_text=True)
    assert "Plantilla del plan anual actualizada" in html and "FORMATO PLAN ANUAL-2027.docx" in html
    with app.app_context():
        assert paw.PLANTILLA.actual() == plantilla()
        assert exportar.plantilla_actual() is None  # no toca la de la EPPA
    r = admin.get(f"{URL}/descargar")
    assert r.status_code == 200 and r.data == plantilla()


def test_invalida_no_reemplaza_la_vigente(app, admin):
    _subir(admin, plantilla())
    with app.app_context():
        antes = consultar_uno("SELECT valor FROM config WHERE clave = %s", (paw.PLANTILLA.clave,))["valor"]
    html = _subir(admin, plantilla(sin="competencias"), nombre="mala.docx").get_data(as_text=True)
    assert "COMPETENCIAS" in html and "La plantilla vigente no cambió" in html
    html = _subir(admin, plantilla(), nombre="plan.pdf").get_data(as_text=True)
    assert "debe ser un Word (.docx)" in html
    with app.app_context():
        assert consultar_uno("SELECT valor FROM config WHERE clave = %s",
                             (paw.PLANTILLA.clave,))["valor"] == antes


# --- cargar-semillas ------------------------------------------------------------------------------

def test_cargar_semillas_instala_solo_el_formato_vacio(app, bd, tmp_path):
    carpeta = tmp_path / "semillas"
    carpeta.mkdir()
    app.config["UPLOAD_DIR"] = str(tmp_path / "subidas")
    (carpeta / "FORMATO PLAN ANUAL-2026 3ro.docx").write_bytes(b"lleno de tercero")
    (carpeta / "FORMATO PLAN ANUAL-2026 4to.docx").write_bytes(b"lleno de cuarto")
    (carpeta / "FORMATO PLAN ANUAL-2026.docx").write_bytes(plantilla())
    r = app.test_cli_runner().invoke(args=["cargar-semillas", str(carpeta)])
    assert r.exit_code == 0, r.output
    assert "Plantilla plan anual: FORMATO PLAN ANUAL-2026.docx" in r.output
    with app.app_context():
        assert paw.PLANTILLA.actual() == plantilla()
        assert paw.PLANTILLA.datos()["nombre"] == "FORMATO PLAN ANUAL-2026.docx"
