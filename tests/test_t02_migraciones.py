"""T02 – Migraciones y esquema inicial."""
from app.migraciones import migrar, versiones_aplicadas

TABLAS_ESPERADAS = {
    "schema_version", "rol", "especialidad", "usuario", "usuario_rol", "asignatura_modulo",
    "programa", "programa_tramo", "objetivo", "aprendizaje_esperado", "criterio_evaluacion",
    "indicador", "actividad_sugerida", "curso", "plan_anual", "plan_anual_curso", "plan_anual_oa",
    "eppa", "eppa_docente", "eppa_curso", "eppa_oa", "eppa_meta_parcial", "eppa_actividad",
    "eppa_evaluacion", "prompt_plantilla", "rubrica_item", "catalogo_opcion", "ejemplo_eppa",
    "sugerencia_ia", "uso_ia", "config",
}


def _tablas(conn):
    with conn.cursor() as cur:
        cur.execute("SHOW TABLES")
        return {list(f.values())[0] for f in cur.fetchall()}


def test_migrar_bd_vacia_crea_todas_las_tablas(app, bd_vacia):
    with app.app_context():
        aplicadas = migrar()
        assert "001_inicial" in aplicadas
        from app.db import conectar
        conn = conectar()
        try:
            assert TABLAS_ESPERADAS <= _tablas(conn)
        finally:
            conn.close()


def test_migrar_dos_veces_no_hace_nada(app, bd_vacia):
    with app.app_context():
        migrar()
        antes = versiones_aplicadas()
        assert migrar() == []
        assert versiones_aplicadas() == antes


def test_comando_cli_db_migrate(app, bd_vacia):
    resultado = app.test_cli_runner().invoke(args=["db-migrate"])
    assert resultado.exit_code == 0, resultado.output
    assert "001_inicial" in resultado.output


def test_tablas_en_utf8mb4(app, bd_vacia):
    with app.app_context():
        migrar()
        from app.db import conectar
        conn = conectar()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT TABLE_NAME, TABLE_COLLATION FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = DATABASE()"
                )
                malas = [f["TABLE_NAME"] for f in cur.fetchall()
                         if not f["TABLE_COLLATION"].startswith("utf8mb4")]
        finally:
            conn.close()
        assert malas == []
