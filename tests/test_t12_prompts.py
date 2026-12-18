"""T12a – Prompts por capas (services/prompts.py) y semillas genéricas de la migración 008 (C23)."""
import pytest

from app import create_app
from app.db import consultar, consultar_uno, ejecutar
from app.services import prompts

import semillas_prompts

SECCIONES = "ABCDEFGHIJKLM"
CLAVES_V1 = ({"sistema_base", "marco_marista", "contexto_EMTP", "contexto_FG", "accion_ideas",
              "accion_revisar", "revision_alineacion"} | {f"seccion_{s}" for s in SECCIONES})


@pytest.fixture
def semillas(app, bd):
    """El fixture `bd` vacía las tablas: se vuelven a cargar los prompts (008 y versiones nuevas)."""
    semillas_prompts.cargar(app)
    return app


def _plantilla(app, clave, version, texto, activa=True):
    with app.app_context():
        if activa:
            ejecutar("UPDATE prompt_plantilla SET activa = FALSE WHERE clave = %s", (clave,))
        ejecutar("INSERT INTO prompt_plantilla (clave, version, texto, activa) "
                 "VALUES (%s, %s, %s, %s)", (clave, version, texto, activa))


def _armar(app, *args, **kwargs):
    with app.app_context():
        return prompts.armar(*args, **kwargs)


# --- Migración 008 --------------------------------------------------------------------

def test_migracion_siembra_prompts_chips_y_guia(bd_vacia):
    app = create_app(bd_vacia)
    with app.app_context():
        from app.migraciones import migrar
        migrar()
        activas = consultar("SELECT clave, version FROM prompt_plantilla WHERE activa")
        tipos = {f["tipo"]: f["n"] for f in consultar(
            "SELECT tipo, COUNT(*) AS n FROM catalogo_opcion GROUP BY tipo")}
        guia = consultar_uno("SELECT COUNT(*) AS n FROM guia_marista")["n"]
        creado_por = consultar_uno(
            "SELECT IS_NULLABLE AS n FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = "
            "DATABASE() AND TABLE_NAME = 'prompt_plantilla' AND COLUMN_NAME = 'creado_por'")["n"]
    assert CLAVES_V1 <= {f["clave"] for f in activas}  # 009 agrega las de extracción (T16)
    # La 014 (correcciones IA) deja activa una versión nueva de estas dos capas.
    assert {f["clave"]: f["version"] for f in activas if f["version"] != 1} == {
        "sistema_base": 2, "revision_alineacion": 2, "seccion_H": 3, "seccion_V": 2,
            "instrumento_base": 2}  # W02 (027): seccion_V v2. W03 (028): instrumento_base v2
    assert tipos == {"estrategia": 9, "enfasis": 3, "instrumento": 6, "rasgo_marista": 6}
    assert guia == 11
    assert creado_por == "YES"


def test_semillas_no_traen_contenido_del_colegio(semillas):
    """El autochequeo y los ejemplos de EPPA se cargan fuera del repo (T12b)."""
    with semillas.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM rubrica_item")["n"] == 0
        assert consultar_uno("SELECT COUNT(*) AS n FROM ejemplo_eppa")["n"] == 0


# --- Armado por capas -------------------------------------------------------------------

def test_ideas_arma_capas_en_orden(semillas):
    texto, versiones = _armar(semillas, "ideas", seccion="H", tipo="EMTP",
                              datos={"Meta actual": "Crear una app."})
    assert texto.startswith("=== INSTRUCCIONES ===")
    marcas = ["Eres el Copiloto EPPA Marista", "Marco marista", "Educación Media Técnico",
              "Sección H, Meta de aprendizaje", "pidió ideas", "=== DATOS ===",
              "Meta actual: Crear una app."]
    posiciones = [texto.find(m) for m in marcas]
    assert -1 not in posiciones, dict(zip(marcas, posiciones))
    assert posiciones == sorted(posiciones)
    assert versiones == {"sistema_base": 2, "marco_marista": 1, "contexto_EMTP": 1,
                         "seccion_H": 3, "accion_ideas": 1}


def test_revisar_usa_accion_revisar(semillas):
    texto, versiones = _armar(semillas, "revisar", seccion="J", tipo="EMTP", datos="x")
    assert "revises lo que escribió" in texto and "pidió ideas" not in texto
    assert "accion_revisar" in versiones and "seccion_J" in versiones


def test_fg_usa_contexto_fg(semillas):
    texto, versiones = _armar(semillas, "ideas", seccion="B", tipo="FG", datos="x")
    assert "Formación General" in texto and "contexto_FG" in versiones
    assert "contexto_EMTP" not in versiones


def test_usa_la_version_activa(semillas):
    _plantilla(semillas, "seccion_H", 4, "Sección H versión dos.")
    texto, versiones = _armar(semillas, "ideas", seccion="H", tipo="EMTP", datos="x")
    assert "Sección H versión dos." in texto and "Sección H, Meta" not in texto
    assert versiones["seccion_H"] == 4


def test_nota_de_alcance_va_en_datos(semillas):
    texto, _ = _armar(semillas, "revisar", seccion="F", tipo="EMTP", datos="x",
                      nota_alcance="Solo la parte de programación del OA1.")
    datos = texto.split("=== DATOS ===")[1]
    assert "Acuerdo de alcance de la asignatura: Solo la parte de programación del OA1." in datos


def test_datos_en_diccionario_y_vacios(semillas):
    texto, _ = _armar(semillas, "ideas", seccion="B", tipo="EMTP",
                      datos={"Título": "Resuelve el laberinto", "Duración": None, "OA": ""})
    datos = texto.split("=== DATOS ===")[1]
    assert "Título: Resuelve el laberinto" in datos
    assert "Duración: (sin completar)" in datos and "OA: (sin completar)" in datos


# --- Autochequeo y ejemplos ----------------------------------------------------------------

def test_criterios_del_autochequeo_de_la_seccion(semillas):
    with semillas.app_context():
        for seccion, desc in [("H1", "Redacta la meta con tarea auténtica."),
                              ("K1", "Indica el propósito."), ("K2", "Instrumentos coherentes."),
                              ("I", "Metas parciales progresivas.")]:
            ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max) "
                     "VALUES (1, %s, %s, 1)", (seccion, desc))
        ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max, activa) "
                 "VALUES (1, 'K1', 'Ítem inactivo.', 1, FALSE)")
    texto, _ = _armar(semillas, "revisar", seccion="K", tipo="EMTP", datos="x")
    assert "Criterios del autochequeo para esta sección:" in texto
    assert "- Indica el propósito." in texto and "- Instrumentos coherentes." in texto
    assert "Redacta la meta" not in texto and "Ítem inactivo." not in texto
    texto_h, _ = _armar(semillas, "revisar", seccion="H", tipo="EMTP", datos="x")
    assert "- Redacta la meta con tarea auténtica." in texto_h


def test_sin_autochequeo_cargado_no_agrega_bloque(semillas):
    texto, _ = _armar(semillas, "ideas", seccion="H", tipo="EMTP", datos="x")
    assert "Criterios del autochequeo" not in texto


def test_ejemplos_maximo_dos_del_tipo_y_seccion(semillas):
    with semillas.app_context():
        for tipo, seccion, texto, activo in [
            ("EMTP", "H", "Ejemplo H uno.", True), ("EMTP", "H", "Ejemplo H dos.", True),
            ("EMTP", "H", "Ejemplo H tres.", True), ("EMTP", "H", "Ejemplo inactivo.", False),
            ("FG", "H", "Ejemplo FG.", True), ("EMTP", "J", "Ejemplo J.", True),
        ]:
            ejecutar("INSERT INTO ejemplo_eppa (tipo, seccion, texto, fuente, activo) "
                     "VALUES (%s, %s, %s, 'EPPA 03 PBD 2026', %s)", (tipo, seccion, texto, activo))
    texto, _ = _armar(semillas, "ideas", seccion="H", tipo="EMTP", datos="x")
    instrucciones = texto.split("=== DATOS ===")[0]
    assert instrucciones.count("Ejemplo H") == 2
    assert "Ejemplo inactivo." not in texto and "Ejemplo FG." not in texto
    assert "Ejemplo J." not in texto
    assert "(EPPA 03 PBD 2026)" in instrucciones
    assert "imita el estilo, no copies el contenido" in instrucciones


# --- Revisión de alineación ------------------------------------------------------------------

def test_alineacion_sin_seccion_ni_autochequeo_duplicado(semillas):
    with semillas.app_context():
        ejecutar("INSERT INTO rubrica_item (version, seccion, descripcion, puntaje_max) "
                 "VALUES (1, 'H1', 'Meta completa.', 5), (1, 'K2', 'Instrumentos coherentes.', 1)")
    texto, versiones = _armar(semillas, "alineacion", tipo="EMTP", datos="EPPA completa")
    assert "revisión de alineación" in texto
    # El autochequeo lo agrega revision_ia con su item_id (T03 de las correcciones IA): aquí no se repite.
    assert "Meta completa." not in texto and "Instrumentos coherentes." not in texto
    assert not any(k.startswith("seccion_") for k in versiones)
    assert versiones["revision_alineacion"] == 2


# --- Errores ------------------------------------------------------------------------------

def test_falta_plantilla_activa(semillas):
    with semillas.app_context():
        ejecutar("UPDATE prompt_plantilla SET activa = FALSE WHERE clave = 'seccion_H'")
        with pytest.raises(prompts.FaltaPlantilla, match="seccion_H"):
            prompts.armar("ideas", seccion="H", tipo="EMTP", datos="x")


@pytest.mark.parametrize("kwargs", [
    {"accion": "inventada", "seccion": "H"},
    {"accion": "ideas", "seccion": "Z"},
    {"accion": "ideas", "seccion": None},
    {"accion": "ideas", "seccion": "H", "tipo": "OTRO"},
])
def test_parametros_invalidos(semillas, kwargs):
    kwargs.setdefault("tipo", "EMTP")
    with semillas.app_context(), pytest.raises(ValueError):
        prompts.armar(kwargs.pop("accion"), datos="x", **kwargs)


def test_se_integra_con_el_servicio_de_ia(semillas):
    from app.services import ia
    with semillas.app_context():
        texto, versiones = prompts.armar("ideas", seccion="H", tipo="EMTP", datos="x")
        pedido = ia.armar_pedido("ideas", texto, versiones=versiones)
    assert pedido.versiones["seccion_H"] == 3
