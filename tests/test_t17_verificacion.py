"""T17 – Verificación literal de lo extraído contra el texto del PDF (C8)."""
import io
import json

import pytest
from conftest import login
from pdfs import pdf_con_texto

from app.db import consultar_uno, ejecutar
from app.migraciones import CARPETA, _sentencias
from app.programas.verificacion import normalizar, verificar

# --- Normalización -----------------------------------------------------------------------


@pytest.mark.parametrize("pdf,extraido", [
    ("aPRENDiZaJES ESPERaDOS", "Aprendizajes esperados"),          # versalitas del Mineduc
    ("Desarrollar pro-\ngramas y rutinas", "Desarrollar programas y rutinas"),  # guion de corte
    ("Desarrollar  programas\n y   rutinas", "Desarrollar programas y rutinas"),
    ("según “requerimientos” del cliente", 'según "requerimientos" del cliente'),
    ("base de datos – relacional", "base de datos - relacional"),
])
def test_normalizar_iguala_variantes(pdf, extraido):
    assert normalizar(extraido) in normalizar(pdf)


def test_normalizar_respeta_tildes_y_palabras_distintas():
    assert normalizar("Construye algoritmos") not in normalizar("Construir algoritmos")


# --- verificar() ----------------------------------------------------------------------------

FUENTE = """--- Página 2 ---
OA 1 Desarrollar programas y rutinas de baja y mediana complejidad.
1.4 Ordena los pasos que constituyen el algoritmo secuencial.
1.4.1 Identifica la secuencia de pasos.
--- Página 3 ---
OA g Pensar con flexibilidad para reelaborar las propias ideas.
Describe un algoritmo con sus palabras."""


def test_verificar_emtp_lista_solo_lo_no_encontrado():
    datos = {"modulo": "PBD", "objetivos": [
        {"codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas de baja y mediana complejidad.",
         "aprendizajes_esperados": [
             {"codigo": "AE 1.4", "texto": "Ordena los pasos que constituyen el algoritmo secuencial.",
              "criterios": [{"codigo": "1.4.1", "texto": "Identifica la secuencia de pasos."},
                            {"codigo": "1.4.2", "texto": "Inventa un criterio que no existe."}]},
             {"codigo": "AE 2.2", "texto": "Codifica un programa en Python.", "criterios": []}]}]}
    faltan = verificar(datos, FUENTE)
    assert faltan == [
        {"ruta": "objetivos[0].aprendizajes_esperados[0].criterios[1]", "codigo": "1.4.2",
         "texto": "Inventa un criterio que no existe."},
        {"ruta": "objetivos[0].aprendizajes_esperados[1]", "codigo": "AE 2.2",
         "texto": "Codifica un programa en Python."},
    ]


def test_verificar_fg_con_indicadores():
    datos = {"objetivos": [
        {"codigo": "OA g", "tipo": "OA_habilidad",
         "texto": "Pensar con flexibilidad para reelaborar las propias ideas.",
         "indicadores": ["Describe un algoritmo con sus palabras.", "Indicador inventado."]}]}
    assert verificar(datos, FUENTE) == [
        {"ruta": "objetivos[0].indicadores[1]", "codigo": "OA g", "texto": "Indicador inventado."}]


def test_verificar_todo_encontrado():
    datos = {"objetivos": [{"codigo": "OA 1", "tipo": "OA",
                            "texto": "desarrollar PROGRAMAS y rutinas", "indicadores": []}]}
    assert verificar(datos, FUENTE) == []


# --- Integración con la extracción (T16) ----------------------------------------------------

@pytest.fixture
def tramo(app, client, crear_usuario, bd, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    with app.app_context():
        for nombre in ("008_prompts_y_catalogos_ia.sql", "009_plantillas_extraccion.sql"):
            for s in _sentencias((CARPETA / nombre).read_text(encoding="utf-8")):
                if s.startswith("INSERT"):
                    ejecutar(s)
        esp = ejecutar("INSERT INTO especialidad (nombre) VALUES ('Programación')")
        asig = ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                        "VALUES (%s, 'PBD', 'EMTP', '3° medio')", (esp,))
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    contenido = pdf_con_texto(["Portada", "OA 1 Desarrollar programas y rutinas.",
                               "AE 1.4 Ordena los pasos del algoritmo."])
    client.post("/programas/nuevo", content_type="multipart/form-data", data={
        "titulo": "Programa", "tipo": "EMTP", "especialidad_id": str(esp), "version": "2015",
        "anio_vigencia_desde": "2016", "pdf": (io.BytesIO(contenido), "p.pdf")})
    with app.app_context():
        prog = consultar_uno("SELECT id FROM programa")["id"]
    client.post(f"/programas/{prog}/tramos", data={"asignatura_modulo_id": str(asig),
                "etiqueta": "Módulo 1", "pagina_desde": "2", "pagina_hasta": "3"})
    with app.app_context():
        return consultar_uno("SELECT id, programa_id FROM programa_tramo")


def _datos(texto_ae):
    return {"modulo": "PBD", "objetivos": [{
        "codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas.",
        "aprendizajes_esperados": [{"codigo": "AE 1.4", "texto": texto_ae, "criterios": []}]}]}


def _no_encontrados(app, tramo_id):
    with app.app_context():
        valor = consultar_uno("SELECT no_encontrados FROM programa_tramo WHERE id = %s",
                              (tramo_id,))["no_encontrados"]
    return None if valor is None else json.loads(valor)


def test_guardar_registra_lo_no_encontrado(app, client, tramo):
    r = client.post(f"/programas/tramos/{tramo['id']}/extraer",
                    data={"respuesta": json.dumps(_datos("Ordena los pasos inventados."))},
                    headers={"Accept": "application/json"})
    datos = r.get_json()
    assert datos["ok"]
    assert "1 texto no se encontró literalmente en el PDF" in datos["texto"]
    faltan = _no_encontrados(app, tramo["id"])
    assert [f["codigo"] for f in faltan] == ["AE 1.4"]

    html = client.get(f"/programas/{tramo['programa_id']}").data.decode()
    assert "1 texto no encontrado literalmente" in html
    assert "AE 1.4" in html and "Ordena los pasos inventados." in html


def test_todo_encontrado(app, client, tramo):
    r = client.post(f"/programas/tramos/{tramo['id']}/extraer",
                    data={"respuesta": json.dumps(_datos("Ordena los pasos del algoritmo."))},
                    headers={"Accept": "application/json"})
    assert "Todos los textos están en el PDF" in r.get_json()["texto"]
    assert _no_encontrados(app, tramo["id"]) == []
    html = client.get(f"/programas/{tramo['programa_id']}").data.decode()
    assert "no encontrado literalmente" not in html


def test_error_limpia_la_verificacion(app, client, tramo):
    url = f"/programas/tramos/{tramo['id']}/extraer"
    client.post(url, data={"respuesta": json.dumps(_datos("Inventado."))})
    client.post(url, data={"respuesta": "sin json"})
    assert _no_encontrados(app, tramo["id"]) is None
