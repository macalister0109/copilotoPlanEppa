"""Profesor tutor · U01 – Migración 024 y casilla «Orientación» en las asignaturas (C1, C2)."""
from test_t08_catalogos import _asig, _uno, admin, esp  # noqa: F401  (fixtures compartidas)

from app.db import consultar


def test_columnas_de_la_migracion(app, bd):
    with app.app_context():
        curso = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM curso")}
        asig = {c["Field"]: c for c in consultar("SHOW COLUMNS FROM asignatura_modulo")}
        fk = consultar("SELECT REFERENCED_TABLE_NAME AS t FROM information_schema.KEY_COLUMN_USAGE "
                       "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'curso' AND COLUMN_NAME = 'tutor_id'")
    assert curso["tutor_id"]["Null"] == "YES"
    assert [f["t"] for f in fk] == ["usuario"]
    assert asig["orientacion"]["Null"] == "NO" and asig["orientacion"]["Default"] == "0"


def test_crear_y_editar_orientacion(admin, app, esp):  # noqa: F811
    eid = esp("Formación General")
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(eid), nombre="Orientación", tipo="FG",
                                                orientacion="1"))
    fila = _uno(app, "SELECT id, orientacion FROM asignatura_modulo")
    assert fila["orientacion"] == 1
    html = " ".join(admin.get(f"/admin/asignaturas/{fila['id']}").get_data(as_text=True).split())
    assert 'name="orientacion" value="1" id="orientacion" checked' in html
    admin.post(f"/admin/asignaturas/{fila['id']}", data=_asig(especialidad_id=str(eid), nombre="Orientación",
                                                              tipo="FG", activo="1"))
    assert _uno(app, "SELECT orientacion FROM asignatura_modulo")["orientacion"] == 0


def test_por_defecto_no_es_orientacion(admin, app, esp):  # noqa: F811
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(esp())))
    assert _uno(app, "SELECT orientacion FROM asignatura_modulo")["orientacion"] == 0


def test_listado_marca_orientacion(admin, esp):  # noqa: F811
    admin.post("/admin/asignaturas", data=_asig(especialidad_id=str(esp()), nombre="Orientación", orientacion="1"))
    assert "Orientación (tutores)" in admin.get("/admin/asignaturas").get_data(as_text=True)
