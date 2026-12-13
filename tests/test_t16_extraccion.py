"""T16 – Extracción con IA por tramo (copiar prompt y pegar el JSON) (C7, C17)."""
import io
import json

import pytest
from conftest import login
from pdfs import pdf_con_texto

from app.db import consultar_uno, ejecutar
from app.migraciones import CARPETA, _sentencias

EMTP_OK = {
    "modulo": "Programación y bases de datos",
    "objetivos": [
        {"codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas.",
         "aprendizajes_esperados": [
             {"codigo": "AE 1.4", "texto": "Ordena los pasos del algoritmo.",
              "criterios": [{"codigo": "1.4.1", "texto": "Identifica la secuencia."}]},
             {"codigo": "AE 2.2", "texto": "Codifica un programa.", "criterios": []}]},
        {"codigo": "OA A", "tipo": "OA_generico", "texto": "Comunicarse oralmente.",
         "aprendizajes_esperados": []},
    ],
    "sugerencias": ["Usar PSeInt."],
}
FG_OK = {
    "asignatura": "Pensamiento computacional", "nivel": "3° y 4° medio", "unidad": "Unidad 1",
    "objetivos": [
        {"codigo": "OA 1", "tipo": "OA", "texto": "Aplicar conceptos de programación.",
         "indicadores": ["Describe un algoritmo."]},
        {"codigo": "OA g", "tipo": "OA_habilidad", "texto": "Pensar con flexibilidad.",
         "indicadores": []},
        {"codigo": "Actitud 1", "tipo": "OA_actitud", "texto": "Trabajar con responsabilidad.",
         "indicadores": []},
    ],
    "actividades_sugeridas": [{"titulo": "Robot de papel", "resumen": "Algoritmos sin PC."}],
}


@pytest.fixture
def plantillas(app, bd):
    """`bd` vacía las tablas: se vuelven a ejecutar los INSERT de las migraciones 008 y 009."""
    with app.app_context():
        for nombre in ("008_prompts_y_catalogos_ia.sql", "009_plantillas_extraccion.sql"):
            for sentencia in _sentencias((CARPETA / nombre).read_text(encoding="utf-8")):
                if sentencia.startswith("INSERT"):
                    ejecutar(sentencia)


@pytest.fixture
def admin(app, client, crear_usuario, tmp_path, plantillas):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    crear_usuario(email="admin@colegio.cl", nombre="Admin", roles=["admin"])
    login(client, email="admin@colegio.cl")
    return client


@pytest.fixture
def tramo(app, admin):
    """Crea programa (tipo según `tipo`) de 5 páginas y un tramo de las págs. 2–3."""
    def _f(tipo="EMTP"):
        with app.app_context():
            esp = ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", (f"Esp {tipo}",))
            asig = ejecutar("INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel) "
                            "VALUES (%s, %s, %s, '3° medio')", (esp, f"Asig {tipo}", tipo))
        contenido = pdf_con_texto([f"Texto {tipo} pagina {n}" for n in range(1, 6)])
        r = admin.post("/programas/nuevo", content_type="multipart/form-data", data={
            "titulo": f"Programa {tipo}", "tipo": tipo, "especialidad_id": str(esp),
            "version": "2019", "anio_vigencia_desde": "2020",
            "pdf": (io.BytesIO(contenido), "p.pdf")})
        assert r.status_code == 302
        with app.app_context():
            prog = consultar_uno("SELECT id FROM programa WHERE tipo = %s", (tipo,))["id"]
        admin.post(f"/programas/{prog}/tramos", data={
            "asignatura_modulo_id": str(asig), "etiqueta": f"Tramo {tipo}",
            "pagina_desde": "2", "pagina_hasta": "3"})
        with app.app_context():
            return consultar_uno("SELECT id FROM programa_tramo WHERE programa_id = %s", (prog,))["id"]
    return _f


def _estado(app, tramo_id):
    with app.app_context():
        return consultar_uno("SELECT estado, extraccion_json, error, prompt_plantilla_id "
                             "FROM programa_tramo WHERE id = %s", (tramo_id,))


def _pegar(admin, tramo_id, texto, json_=False):
    headers = {"Accept": "application/json"} if json_ else {}
    return admin.post(f"/programas/tramos/{tramo_id}/extraer", data={"respuesta": texto},
                      headers=headers)


# --- Acceso ---------------------------------------------------------------------------

def test_solo_admin(app, client, crear_usuario, tramo):
    t = tramo()
    client.post("/auth/logout")
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client, email="profe@colegio.cl")
    assert client.get(f"/programas/tramos/{t}/extraer").status_code == 403
    assert client.post(f"/programas/tramos/{t}/extraer", data={}).status_code == 403


def test_tramo_inexistente(admin):
    assert admin.get("/programas/tramos/999999/extraer").status_code == 404


# --- Prompt -----------------------------------------------------------------------------

def test_prompt_emtp_con_texto_del_tramo_y_esquema(admin, tramo):
    html = admin.get(f"/programas/tramos/{tramo()}/extraer").data.decode()
    assert "Copiar prompt" in html and "https://claude.ai/new" in html
    assert "Texto EMTP pagina 2" in html and "Texto EMTP pagina 3" in html
    assert "Texto EMTP pagina 1" not in html and "Texto EMTP pagina 4" not in html
    assert "aprendizajes_esperados" in html and "indicadores" not in html
    assert "=== INSTRUCCIONES ===" in html and "=== DATOS ===" in html
    assert "--- Página 2 ---" in html  # el texto va marcado por página


def test_prompt_fg_usa_su_plantilla(admin, tramo):
    html = admin.get(f"/programas/tramos/{tramo('FG')}/extraer").data.decode()
    assert "indicadores" in html and "actividades_sugeridas" in html
    assert "aprendizajes_esperados" not in html


def test_detalle_enlaza_a_extraer(admin, app, tramo):
    t = tramo()
    with app.app_context():
        prog = consultar_uno("SELECT programa_id FROM programa_tramo WHERE id = %s", (t,))["programa_id"]
    assert f"/programas/tramos/{t}/extraer" in admin.get(f"/programas/{prog}").data.decode()


# --- Pegar la respuesta ---------------------------------------------------------------------

def test_json_valido_queda_extraido(app, admin, tramo):
    t = tramo()
    r = _pegar(admin, t, "Aquí está:\n```json\n" + json.dumps(EMTP_OK) + "\n```")
    assert r.status_code == 302
    e = _estado(app, t)
    assert e["estado"] == "extraido" and e["error"] is None
    assert json.loads(e["extraccion_json"]) == EMTP_OK
    with app.app_context():
        plantilla = consultar_uno("SELECT clave FROM prompt_plantilla WHERE id = %s",
                                  (e["prompt_plantilla_id"],))
    assert plantilla["clave"] == "extraccion_EMTP"


def test_json_valido_por_fetch_devuelve_resumen(app, admin, tramo):
    r = _pegar(admin, tramo(), json.dumps(EMTP_OK), json_=True)
    datos = r.get_json()
    assert r.status_code == 200 and datos["ok"] and datos["errores"] == []
    assert "2 OA" in datos["texto"] and "2 aprendizajes esperados" in datos["texto"]


def test_fg_valido(app, admin, tramo):
    t = tramo("FG")
    datos = _pegar(admin, t, json.dumps(FG_OK), json_=True).get_json()
    assert datos["ok"] and "3 OA" in datos["texto"] and "1 indicador" in datos["texto"]
    assert _estado(app, t)["estado"] == "extraido"


def test_json_invalido_queda_en_error_con_detalle(app, admin, tramo):
    t = tramo()
    malo = {"modulo": "X", "objetivos": [{"codigo": "OA 1", "tipo": "OA",
                                         "aprendizajes_esperados": []}]}
    datos = _pegar(admin, t, json.dumps(malo), json_=True).get_json()
    assert not datos["ok"] and "objetivos[0].texto: falta este campo" in datos["errores"]
    e = _estado(app, t)
    assert e["estado"] == "error" and "objetivos[0].texto: falta este campo" in e["error"]
    assert e["extraccion_json"] is None


def test_esquema_fg_no_acepta_formato_emtp(app, admin, tramo):
    t = tramo("FG")
    datos = _pegar(admin, t, json.dumps(EMTP_OK), json_=True).get_json()
    assert not datos["ok"]
    assert any("tipo: debe ser uno de" in e for e in datos["errores"])  # OA_generico no es FG


def test_sin_json(app, admin, tramo):
    t = tramo()
    datos = _pegar(admin, t, "Lo siento, no puedo leer eso.", json_=True).get_json()
    assert not datos["ok"] and "No encontré un JSON" in datos["errores"][0]
    assert _estado(app, t)["estado"] == "error"


def test_vacio_no_cambia_el_estado(app, admin, tramo):
    t = tramo()
    datos = _pegar(admin, t, "  ", json_=True).get_json()
    assert not datos["ok"]
    assert _estado(app, t)["estado"] == "pendiente"


def test_reintentar_despues_de_error_limpia_el_error(app, admin, tramo):
    t = tramo()
    _pegar(admin, t, "nada")
    _pegar(admin, t, json.dumps(EMTP_OK))
    e = _estado(app, t)
    assert e["estado"] == "extraido" and e["error"] is None


def test_detalle_muestra_el_error(app, admin, tramo):
    t = tramo()
    _pegar(admin, t, "nada")
    with app.app_context():
        prog = consultar_uno("SELECT programa_id FROM programa_tramo WHERE id = %s", (t,))["programa_id"]
    assert "No encontré un JSON" in admin.get(f"/programas/{prog}").data.decode()


def test_tramo_aprobado_no_se_toca(app, admin, tramo):
    t = tramo()
    with app.app_context():
        ejecutar("UPDATE programa_tramo SET estado = 'aprobado' WHERE id = %s", (t,))
    datos = _pegar(admin, t, json.dumps(EMTP_OK), json_=True).get_json()
    assert not datos["ok"] and "ya está aprobado" in datos["errores"][0]
    assert _estado(app, t)["estado"] == "aprobado"
    assert "ya está aprobado" in admin.get(f"/programas/tramos/{t}/extraer",
                                           follow_redirects=True).data.decode()


# --- Proveedor automático -----------------------------------------------------------------------

def test_con_proveedor_automatico_guarda_sin_pegar(app, admin, tramo):
    t = tramo()
    with app.app_context():
        ejecutar("INSERT INTO config (clave, valor) VALUES ('ia_proveedor_extraccion', 'falso')")
    html = admin.get(f"/programas/tramos/{t}/extraer").data.decode()
    assert "Copiar prompt" not in html
    # El adaptador falso devuelve un eco del prompt, que no es el JSON esperado.
    assert _estado(app, t)["estado"] == "error"
