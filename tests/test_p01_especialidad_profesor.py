"""Profesores por especialidad · P01 – Migración 023 y consultas base (usuario_especialidad, clase, filtro)."""
import pytest

from app import create_app
from app.db import consultar, consultar_uno, ejecutar, transaccion
from app.especialidades import Filtro, asignar, especialidades_de, filtro_vista


def test_migracion_023(bd_vacia):
    app = create_app(bd_vacia)
    with app.app_context():
        from app.migraciones import migrar
        migrar()
        clases = {f["nombre"]: f["clase"] for f in consultar("SELECT nombre, clase FROM especialidad")}
        columnas = {c["Field"] for c in consultar("SHOW COLUMNS FROM usuario_especialidad")}
    assert clases["Formación General"] == "formacion_general"
    assert clases["PIE"] == "pie"
    assert clases["Programación"] == "especialidad"
    assert columnas == {"usuario_id", "especialidad_id"}


@pytest.fixture
def datos(app, bd, crear_usuario):
    with app.app_context():
        ids = {
            "prog": ejecutar("INSERT INTO especialidad (nombre) VALUES ('Programación')"),
            "cm": ejecutar("INSERT INTO especialidad (nombre) VALUES ('Construcciones metálicas')"),
            "fg": ejecutar("INSERT INTO especialidad (nombre, clase) VALUES ('Formación General', 'formacion_general')"),
            "pie": ejecutar("INSERT INTO especialidad (nombre, clase) VALUES ('PIE', 'pie')"),
        }
    ids["profe"] = crear_usuario(email="profe@colegio.cl")
    ids["admin"] = crear_usuario(email="admin@colegio.cl", roles=["admin", "profesor"])
    return ids


def _usuario(app, uid):
    from app.auth.modelo import obtener_usuario
    with app.app_context():
        return obtener_usuario(uid)


def test_asignar_reemplaza_las_especialidades(app, datos):
    with app.app_context():
        with transaccion() as cur:
            asignar(cur, datos["profe"], [datos["prog"], datos["cm"]])
        assert {e["id"] for e in especialidades_de(datos["profe"])} == {datos["prog"], datos["cm"]}
        with transaccion() as cur:
            asignar(cur, datos["profe"], [datos["fg"]])
        assert [e["nombre"] for e in especialidades_de(datos["profe"])] == ["Formación General"]
        with transaccion() as cur:
            asignar(cur, datos["profe"], [])
        assert especialidades_de(datos["profe"]) == []


def test_filtro_del_profesor(app, datos):
    with app.app_context():
        with transaccion() as cur:
            asignar(cur, datos["profe"], [datos["prog"]])
        f = filtro_vista(_usuario(app, datos["profe"]))
    assert f == Filtro(especialidades=frozenset({datos["prog"]}), todos_los_cursos=False)


def test_filtro_del_profesor_de_formacion_general(app, datos):
    with app.app_context():
        with transaccion() as cur:
            asignar(cur, datos["profe"], [datos["fg"], datos["cm"]])
        f = filtro_vista(_usuario(app, datos["profe"]))
    assert f.especialidades == {datos["fg"], datos["cm"]} and f.todos_los_cursos


def test_filtro_del_profesor_sin_especialidad(app, datos):
    with app.app_context():
        f = filtro_vista(_usuario(app, datos["profe"]))
    assert f.especialidades == frozenset() and not f.todos_los_cursos


def test_admin_ve_todo_aunque_tenga_especialidades(app, datos):
    with app.app_context():
        with transaccion() as cur:
            asignar(cur, datos["admin"], [datos["prog"]])
        assert filtro_vista(_usuario(app, datos["admin"])) is None


def test_admin_ver_como(app, datos):
    with app.app_context():
        u = _usuario(app, datos["admin"])
        assert filtro_vista(u, ver_como=datos["cm"]) == Filtro(frozenset({datos["cm"]}), False)
        assert filtro_vista(u, ver_como=datos["fg"]).todos_los_cursos
        assert filtro_vista(u, ver_como=999999) is None  # inexistente: ve todo


def test_ver_como_no_afecta_a_un_profesor(app, datos):
    with app.app_context():
        f = filtro_vista(_usuario(app, datos["profe"]), ver_como=datos["cm"])
    assert f.especialidades == frozenset()


def test_clase_solo_acepta_los_valores_definidos(app, datos):
    with app.app_context():
        fila = consultar_uno("SHOW COLUMNS FROM especialidad LIKE 'clase'")
    assert fila["Type"] == "enum('especialidad','formacion_general','pie')"
    assert fila["Default"] == "especialidad"
