"""T18a – Revisión editable de lo extraído (C9)."""
import io
import json
import re

import pytest
from conftest import login
from pdfs import pdf_con_texto

from app.db import consultar_uno, ejecutar
from app.migraciones import CARPETA, _sentencias
from app.programas.revision import datos_desde_formulario, quitar_vacios

PAGINAS = ["Portada", "OA 1 Desarrollar programas y rutinas.",
           "AE 1.4 Ordena los pasos del algoritmo. 1.4.1 Identifica la secuencia."]
EMTP = {"modulo": "PBD", "objetivos": [{
    "codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas.",
    "aprendizajes_esperados": [
        {"codigo": "AE 1.4", "texto": "Ordena los pasos del algoritmo.",
         "criterios": [{"codigo": "1.4.1", "texto": "Identifica la secuencia."}]},
        {"codigo": "AE 9.9", "texto": "Texto inventado por la IA.", "criterios": []}]}],
    "sugerencias": ["Usar PSeInt."]}
FG = {"asignatura": "PC", "nivel": "3° medio", "unidad": "Unidad 1", "objetivos": [
    {"codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas.",
     "indicadores": ["Ordena los pasos del algoritmo."]}],
    "actividades_sugeridas": [{"titulo": "Robot de papel", "resumen": "Sin PC."}]}


@pytest.fixture
def preparar(app, client, crear_usuario, bd, tmp_path):
    """Programa (EMTP o FG) con un tramo págs. 2–3 ya extraído con `datos`."""
    app.config["UPLOAD_DIR"] = str(tmp_path)
    with app.app_context():
        for nombre in ("008_prompts_y_catalogos_ia.sql", "009_plantillas_extraccion.sql"):
            for s in _sentencias((CARPETA / nombre).read_text(encoding="utf-8")):
                if s.startswith("INSERT"):
                    ejecutar(s)
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")

    def _f(tipo="EMTP", datos=EMTP):
        with app.app_context():
            esp = ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", (f"E{tipo}",))
            asig = ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                            "VALUES (%s, 'Asig', %s, '3° medio')", (esp, tipo))
        client.post("/programas/nuevo", content_type="multipart/form-data", data={
            "titulo": f"Programa {tipo}", "tipo": tipo, "especialidad_id": str(esp),
            "version": "2015", "anio_vigencia_desde": "2016",
            "pdf": (io.BytesIO(pdf_con_texto(PAGINAS + [tipo])), "p.pdf")})
        with app.app_context():
            prog = consultar_uno("SELECT id FROM programa WHERE tipo = %s", (tipo,))["id"]
        client.post(f"/programas/{prog}/tramos", data={"asignatura_modulo_id": str(asig),
                    "etiqueta": "Tramo", "pagina_desde": "2", "pagina_hasta": "3"})
        with app.app_context():
            t = consultar_uno("SELECT id FROM programa_tramo WHERE programa_id = %s", (prog,))["id"]
        r = client.post(f"/programas/tramos/{t}/extraer", data={"respuesta": json.dumps(datos)})
        assert r.status_code == 302
        return t
    return _f


def _tramo(app, t):
    with app.app_context():
        fila = consultar_uno("SELECT * FROM programa_tramo WHERE id = %s", (t,))
    fila["datos"] = json.loads(fila["extraccion_json"]) if fila["extraccion_json"] else None
    fila["faltan"] = json.loads(fila["no_encontrados"]) if fila["no_encontrados"] else []
    return fila


def _campos(html):
    """Valores de los inputs/textarea del formulario, por nombre."""
    campos = dict(re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', html))
    campos.update(re.findall(r'<textarea[^>]*name="([^"]+)"[^>]*>([^<]*)</textarea>', html))
    campos.update(re.findall(
        r'<select[^>]*name="([^"]+)"[^>]*>(?:(?!</select>).)*?<option value="([^"]*)" selected', html, re.S))
    campos.pop("csrf_token", None)
    return campos


# --- Formulario ↔ datos ----------------------------------------------------------------------

def test_datos_desde_formulario_emtp():
    form = {"modulo": "PBD",
            "o-0-codigo": "OA 1", "o-0-tipo": "OA", "o-0-texto": "T1",
            "o-0-ae-0-codigo": "AE 1.1", "o-0-ae-0-texto": "A",
            "o-0-ae-0-c-1-codigo": "", "o-0-ae-0-c-1-texto": "C2",
            "o-0-ae-0-c-0-codigo": "1.1.1", "o-0-ae-0-c-0-texto": "C1",
            "o-2-codigo": "OA 3", "o-2-tipo": "OA_generico", "o-2-texto": "T3",
            "sug-0": "S"}
    assert datos_desde_formulario(form, "EMTP") == {"modulo": "PBD", "objetivos": [
        {"codigo": "OA 1", "tipo": "OA", "texto": "T1", "aprendizajes_esperados": [
            {"codigo": "AE 1.1", "texto": "A", "criterios": [
                {"codigo": "1.1.1", "texto": "C1"}, {"codigo": None, "texto": "C2"}]}]},
        {"codigo": "OA 3", "tipo": "OA_generico", "texto": "T3", "aprendizajes_esperados": []}],
        "sugerencias": ["S"]}


def test_datos_desde_formulario_fg():
    form = {"asignatura": "PC", "nivel": "3°", "unidad": "U1",
            "o-0-codigo": "OA g", "o-0-tipo": "OA_habilidad", "o-0-texto": "T",
            "o-0-ind-0": "I1", "act-0-titulo": "A", "act-0-resumen": ""}
    assert datos_desde_formulario(form, "FG") == {
        "asignatura": "PC", "nivel": "3°", "unidad": "U1",
        "objetivos": [{"codigo": "OA g", "tipo": "OA_habilidad", "texto": "T", "indicadores": ["I1"]}],
        "actividades_sugeridas": [{"titulo": "A", "resumen": None}]}


def test_quitar_vacios():
    datos = {"modulo": "X", "objetivos": [
        {"codigo": "OA 1", "tipo": "OA", "texto": "T", "aprendizajes_esperados": [
            {"codigo": "", "texto": " ", "criterios": [{"codigo": None, "texto": ""}]},
            {"codigo": "AE 1", "texto": "A", "criterios": [{"codigo": None, "texto": " "}]}]},
        {"codigo": "", "tipo": "OA", "texto": "", "aprendizajes_esperados": []}],
        "sugerencias": ["", "S"]}
    assert quitar_vacios(datos) == {"modulo": "X", "objetivos": [
        {"codigo": "OA 1", "tipo": "OA", "texto": "T", "aprendizajes_esperados": [
            {"codigo": "AE 1", "texto": "A", "criterios": []}]}], "sugerencias": ["S"]}


# --- Acceso y estados --------------------------------------------------------------------------

def test_solo_admin(app, client, crear_usuario, preparar):
    t = preparar()
    client.post("/auth/logout")
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client, email="profe@colegio.cl")
    assert client.get(f"/programas/tramos/{t}/revisar").status_code == 403
    assert client.post(f"/programas/tramos/{t}/revisar", data={}).status_code == 403


def test_inexistente(client, preparar):
    preparar()
    assert client.get("/programas/tramos/999999/revisar").status_code == 404


@pytest.mark.parametrize("estado,mensaje", [("pendiente", "Primero extrae"),
                                            ("error", "Primero extrae"),
                                            ("aprobado", "ya está aprobado")])
def test_solo_se_revisa_lo_extraido(app, client, preparar, estado, mensaje):
    t = preparar()
    with app.app_context():
        ejecutar("UPDATE programa_tramo SET estado = %s WHERE id = %s", (estado, t))
    r = client.get(f"/programas/tramos/{t}/revisar", follow_redirects=True)
    assert mensaje in r.data.decode()
    r = client.post(f"/programas/tramos/{t}/revisar", data={"accion": "guardar"},
                    follow_redirects=True)
    assert mensaje in r.data.decode()


def test_detalle_enlaza_a_revisar(app, client, preparar):
    t = preparar()
    prog = _tramo(app, t)["programa_id"]
    assert f"/programas/tramos/{t}/revisar" in client.get(f"/programas/{prog}").data.decode()


# --- Vista -----------------------------------------------------------------------------------

def test_muestra_lo_extraido_y_marca_lo_no_encontrado(client, preparar):
    html = client.get(f"/programas/tramos/{preparar()}/revisar").data.decode()
    campos = _campos(html)
    assert campos["o-0-codigo"] == "OA 1" and campos["o-0-tipo"] == "OA"
    assert campos["o-0-ae-0-c-0-texto"] == "Identifica la secuencia."
    assert campos["o-0-ae-1-texto"] == "Texto inventado por la IA."
    assert campos["sug-0"] == "Usar PSeInt."
    assert html.count("No encontrado literalmente en el PDF") == 1
    assert re.search(r'class="[^"]*no-encontrado[^"]*"[^>]*>\s*<[^>]*>\s*[^<]*AE', html) or \
        'data-ruta="objetivos[0].aprendizajes_esperados[1]"' in html


def test_fg_muestra_indicadores_y_actividades(client, preparar):
    campos = _campos(client.get(f"/programas/tramos/{preparar('FG', FG)}/revisar").data.decode())
    assert campos["o-0-ind-0"] == "Ordena los pasos del algoritmo."
    assert campos["act-0-titulo"] == "Robot de papel" and campos["unidad"] == "Unidad 1"
    assert not any("-ae-" in k for k in campos)


# --- Agregar y borrar (sin guardar) ----------------------------------------------------------------

def _enviar(client, t, campos, accion):
    return client.post(f"/programas/tramos/{t}/revisar", data={**campos, "accion": accion})


def test_agregar_fila_no_guarda(app, client, preparar):
    t = preparar()
    campos = _campos(client.get(f"/programas/tramos/{t}/revisar").data.decode())
    campos["o-0-texto"] = "Editado sin guardar"
    html = _enviar(client, t, campos, "agregar:o-0-ae").data.decode()
    nuevos = _campos(html)
    assert "o-0-ae-2-texto" in nuevos and nuevos["o-0-ae-2-texto"] == ""
    assert nuevos["o-0-texto"] == "Editado sin guardar"     # lo escrito se conserva
    assert "Cambios sin guardar" in html
    assert _tramo(app, t)["datos"] == EMTP


@pytest.mark.parametrize("accion,campo", [
    ("agregar:o", "o-1-codigo"), ("agregar:o-0-ae-0-c", "o-0-ae-0-c-1-texto"),
    ("agregar:sug", "sug-1"),
])
def test_agregar_en_cada_nivel(client, preparar, accion, campo):
    t = preparar()
    campos = _campos(client.get(f"/programas/tramos/{t}/revisar").data.decode())
    assert campo in _campos(_enviar(client, t, campos, accion).data.decode())


def test_borrar_fila(app, client, preparar):
    t = preparar()
    campos = _campos(client.get(f"/programas/tramos/{t}/revisar").data.decode())
    nuevos = _campos(_enviar(client, t, campos, "borrar:o-0-ae-1").data.decode())
    assert "o-0-ae-1-texto" not in nuevos and nuevos["o-0-ae-0-texto"] == "Ordena los pasos del algoritmo."


def test_accion_invalida(client, preparar):
    t = preparar()
    r = client.post(f"/programas/tramos/{t}/revisar", data={"accion": "borrar:o-99-ae-0"})
    assert r.status_code == 400


# --- Guardar -----------------------------------------------------------------------------------

def test_guardar_actualiza_y_vuelve_a_verificar(app, client, preparar):
    t = preparar()
    assert len(_tramo(app, t)["faltan"]) == 1
    campos = _campos(client.get(f"/programas/tramos/{t}/revisar").data.decode())
    campos["o-0-ae-1-texto"] = "Ordena los pasos del algoritmo."   # corregido contra el PDF
    campos["o-0-ae-0-c-0-codigo"] = ""                              # sin código → null
    r = _enviar(client, t, campos, "guardar")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/programas/tramos/{t}/revisar")
    tramo = _tramo(app, t)
    assert tramo["datos"]["objetivos"][0]["aprendizajes_esperados"][1]["texto"] == \
        "Ordena los pasos del algoritmo."
    assert tramo["datos"]["objetivos"][0]["aprendizajes_esperados"][0]["criterios"][0]["codigo"] is None
    assert tramo["faltan"] == [] and tramo["estado"] == "extraido"
    assert "Cambios guardados" in client.get(r.headers["Location"]).data.decode()


def test_guardar_quita_filas_vacias(app, client, preparar):
    t = preparar()
    campos = _campos(client.get(f"/programas/tramos/{t}/revisar").data.decode())
    campos = _campos(_enviar(client, t, campos, "agregar:o-0-ae").data.decode())
    _enviar(client, t, campos, "guardar")
    assert len(_tramo(app, t)["datos"]["objetivos"][0]["aprendizajes_esperados"]) == 2


def test_guardar_invalido_no_guarda_y_muestra_errores(app, client, preparar):
    t = preparar()
    campos = _campos(client.get(f"/programas/tramos/{t}/revisar").data.decode())
    campos["o-0-texto"] = ""          # el OA tiene AE: no se borra solo, queda sin texto
    campos["o-0-tipo"] = "OA_habilidad"  # no válido en EMTP
    r = _enviar(client, t, campos, "guardar")
    html = r.data.decode()
    assert r.status_code == 200
    assert "objetivos[0].texto: no puede estar vacío" in html
    assert "objetivos[0].tipo: debe ser uno de OA, OA_generico" in html
    assert _tramo(app, t)["datos"] == EMTP


def test_guardar_todo_vacio(app, client, preparar):
    t = preparar()
    r = _enviar(client, t, {"modulo": "PBD"}, "guardar")
    assert "objetivos: debe tener al menos 1 elemento" in r.data.decode()
