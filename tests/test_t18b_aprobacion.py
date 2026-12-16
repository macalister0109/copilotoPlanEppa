"""T18b – Aprobación transaccional del tramo y reapertura (C9)."""
import io
import json

import pytest
from conftest import login
from pdfs import pdf_con_texto

from app.db import consultar, consultar_uno, ejecutar
from app.migraciones import CARPETA, _sentencias

PAGINAS = ["Portada", "OA 1 Desarrollar programas y rutinas. OA A Comunicarse oralmente.",
           "AE 1.4 Ordena los pasos del algoritmo. 1.4.1 Identifica la secuencia. "
           "AE 2.2 Codifica un programa."]
LARGA = "Sugerencia " + "muy larga " * 30
EMTP = {"modulo": "PBD", "objetivos": [
    {"codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas.",
     "aprendizajes_esperados": [
         {"codigo": "AE 1.4", "texto": "Ordena los pasos del algoritmo.",
          "criterios": [{"codigo": "1.4.1", "texto": "Identifica la secuencia."}]},
         {"codigo": "AE 2.2", "texto": "Codifica un programa.", "criterios": []}]},
    {"codigo": "OA A", "tipo": "OA_generico", "texto": "Comunicarse oralmente.",
     "aprendizajes_esperados": []}],
    "sugerencias": ["Usar PSeInt.", LARGA]}
FG = {"asignatura": "PC", "nivel": "3° medio", "unidad": "Unidad 1", "objetivos": [
    {"codigo": "OA 1", "tipo": "OA", "texto": "Desarrollar programas y rutinas.",
     "indicadores": ["Ordena los pasos del algoritmo.", "Codifica un programa."]},
    {"codigo": "OA A", "tipo": "OA_habilidad", "texto": "Comunicarse oralmente.",
     "indicadores": []}],
    "actividades_sugeridas": [{"titulo": "Robot de papel", "resumen": "Sin PC."}]}
TABLAS = ("objetivo", "aprendizaje_esperado", "criterio_evaluacion", "indicador",
          "actividad_sugerida")


@pytest.fixture
def preparar(app, client, crear_usuario, bd, tmp_path):
    """Tramo págs. 2–3 ya extraído con `datos`. Devuelve {'id', 'programa_id', 'asig'}."""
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
        client.post(f"/programas/tramos/{t}/extraer", data={"respuesta": json.dumps(datos)})
        return {"id": t, "programa_id": prog, "asig": asig}
    return _f


def _contar(app):
    with app.app_context():
        return {t: consultar_uno(f"SELECT COUNT(*) AS n FROM {t}")["n"] for t in TABLAS}  # fijas


def _tramo(app, t):
    with app.app_context():
        return consultar_uno("SELECT * FROM programa_tramo WHERE id = %s", (t,))


def _aprobar(client, t, **extra):
    return client.post(f"/programas/tramos/{t}/aprobar", data=extra, follow_redirects=True)


# --- Aprobar -------------------------------------------------------------------------------

def test_aprobar_emtp_escribe_las_tablas_definitivas(app, client, preparar):
    p = preparar()
    html = _aprobar(client, p["id"]).data.decode()
    assert "Tramo aprobado" in html
    # 2 extraídos + los 11 OA genéricos que faltaban (G03)
    assert _contar(app) == {"objetivo": 13, "aprendizaje_esperado": 2, "criterio_evaluacion": 1,
                            "indicador": 0, "actividad_sugerida": 2}
    t = _tramo(app, p["id"])
    assert t["estado"] == "aprobado" and t["aprobado_en"] is not None
    with app.app_context():
        admin = consultar_uno("SELECT id FROM usuario WHERE email = 'admin@colegio.cl'")["id"]
        oas = consultar("SELECT codigo, tipo, texto, orden, asignatura_modulo_id, tramo_id "
                        "FROM objetivo ORDER BY orden")
        aes = consultar("SELECT a.codigo, a.orden, o.codigo AS oa FROM aprendizaje_esperado a "
                        "JOIN objetivo o ON o.id = a.objetivo_id ORDER BY a.orden")
        crit = consultar_uno("SELECT c.codigo, c.texto, a.codigo AS ae FROM criterio_evaluacion c "
                             "JOIN aprendizaje_esperado a ON a.id = c.aprendizaje_esperado_id")
        acts = consultar("SELECT titulo, resumen FROM actividad_sugerida ORDER BY id")
    assert t["aprobado_por"] == admin
    assert [(o["codigo"], o["tipo"], o["orden"]) for o in oas[:3]] == [
        ("OA 1", "OA", 0), ("OA A", "OA_generico", 1), ("OA B", "OA_generico", 2)]
    assert all(o["asignatura_modulo_id"] == p["asig"] and o["tramo_id"] == p["id"] for o in oas)
    assert [(a["codigo"], a["oa"], a["orden"]) for a in aes] == [("AE 1.4", "OA 1", 0),
                                                                  ("AE 2.2", "OA 1", 1)]
    assert crit == {"codigo": "1.4.1", "texto": "Identifica la secuencia.", "ae": "AE 1.4"}
    assert acts[0] == {"titulo": "Usar PSeInt.", "resumen": None}
    assert len(acts[1]["titulo"]) <= 200 and acts[1]["resumen"] == LARGA


def test_aprobar_fg(app, client, preparar):
    p = preparar("FG", FG)
    _aprobar(client, p["id"])
    assert _contar(app) == {"objetivo": 2, "aprendizaje_esperado": 0, "criterio_evaluacion": 0,
                            "indicador": 2, "actividad_sugerida": 1}
    with app.app_context():
        assert {o["unidad"] for o in consultar("SELECT unidad FROM objetivo")} == {"Unidad 1"}
        assert consultar_uno("SELECT titulo, resumen FROM actividad_sugerida") == \
            {"titulo": "Robot de papel", "resumen": "Sin PC."}


def test_detalle_ofrece_aprobar_y_luego_reabrir(app, client, preparar):
    p = preparar()
    url = f"/programas/{p['programa_id']}"
    assert f"/programas/tramos/{p['id']}/aprobar" in client.get(url).data.decode()
    _aprobar(client, p["id"])
    html = client.get(url).data.decode()
    assert f"/programas/tramos/{p['id']}/reabrir" in html
    assert f"/programas/tramos/{p['id']}/aprobar" not in html
    assert "1 tramo (1 aprobado)" in client.get("/programas").data.decode()


def test_no_encontrados_exigen_confirmacion(app, client, preparar):
    datos = json.loads(json.dumps(EMTP))
    datos["objetivos"][0]["texto"] = "Texto que no está en el PDF."
    p = preparar(datos=datos)
    html = _aprobar(client, p["id"]).data.decode()
    assert "confirma que revisaste" in html
    assert _tramo(app, p["id"])["estado"] == "extraido" and _contar(app)["objetivo"] == 0
    assert 'name="confirmar"' in client.get(f"/programas/{p['programa_id']}").data.decode()
    _aprobar(client, p["id"], confirmar="1")
    assert _tramo(app, p["id"])["estado"] == "aprobado"


@pytest.mark.parametrize("estado", ["pendiente", "error"])
def test_solo_se_aprueba_lo_extraido(app, client, preparar, estado):
    p = preparar()
    with app.app_context():
        ejecutar("UPDATE programa_tramo SET estado = %s WHERE id = %s", (estado, p["id"]))
    assert "Primero extrae" in _aprobar(client, p["id"]).data.decode()
    assert _contar(app)["objetivo"] == 0


def test_aprobar_dos_veces_no_duplica(app, client, preparar):
    p = preparar()
    _aprobar(client, p["id"])
    assert "ya está aprobado" in _aprobar(client, p["id"]).data.decode()
    assert _contar(app)["objetivo"] == 13


def test_json_guardado_invalido_no_se_aprueba(app, client, preparar):
    p = preparar()
    with app.app_context():
        ejecutar("UPDATE programa_tramo SET extraccion_json = %s WHERE id = %s",
                 (json.dumps({"modulo": "X", "objetivos": []}), p["id"]))
    assert "debe tener al menos 1 elemento" in _aprobar(client, p["id"]).data.decode()
    assert _tramo(app, p["id"])["estado"] == "extraido"


def test_aprobacion_es_transaccional(app, client, preparar, monkeypatch):
    from app.programas import aprobacion

    def falla(*args, **kwargs):
        raise RuntimeError("falla a mitad de camino")
    monkeypatch.setattr(aprobacion, "_insertar_criterio", falla)
    p = preparar()
    with pytest.raises(RuntimeError):
        client.post(f"/programas/tramos/{p['id']}/aprobar")
    assert _contar(app) == dict.fromkeys(TABLAS, 0)
    assert _tramo(app, p["id"])["estado"] == "extraido"


def test_acceso(app, client, crear_usuario, preparar):
    p = preparar()
    assert client.post("/programas/tramos/999999/aprobar").status_code == 404
    assert client.post("/programas/tramos/999999/reabrir").status_code == 404
    client.post("/auth/logout")
    crear_usuario(email="profe@colegio.cl", roles=["profesor"])
    login(client, email="profe@colegio.cl")
    assert client.post(f"/programas/tramos/{p['id']}/aprobar").status_code == 403
    assert client.post(f"/programas/tramos/{p['id']}/reabrir").status_code == 403


# --- Reabrir ---------------------------------------------------------------------------------

def test_reabrir_sin_uso_borra_lo_definitivo_y_conserva_el_json(app, client, preparar):
    p = preparar()
    _aprobar(client, p["id"])
    html = client.post(f"/programas/tramos/{p['id']}/reabrir", follow_redirects=True).data.decode()
    assert "Tramo reabierto" in html
    assert _contar(app) == dict.fromkeys(TABLAS, 0)
    t = _tramo(app, p["id"])
    assert t["estado"] == "extraido" and t["aprobado_por"] is None and t["aprobado_en"] is None
    assert json.loads(t["extraccion_json"]) == EMTP


def test_reabrir_en_uso_se_rechaza(app, client, preparar):
    p = preparar()
    _aprobar(client, p["id"])
    with app.app_context():
        admin = consultar_uno("SELECT id FROM usuario WHERE email = 'admin@colegio.cl'")["id"]
        plan = ejecutar("INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
                        "VALUES (%s, %s, %s, 2026)", (admin, p["asig"], p["programa_id"]))
        oa = consultar_uno("SELECT id FROM objetivo ORDER BY orden LIMIT 1")["id"]
        ejecutar("INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id) VALUES (%s, 1, %s)",
                 (plan, oa))
    html = client.post(f"/programas/tramos/{p['id']}/reabrir", follow_redirects=True).data.decode()
    assert "nueva versión del programa" in html
    assert _tramo(app, p["id"])["estado"] == "aprobado" and _contar(app)["objetivo"] == 13


def test_reabrir_solo_lo_aprobado(app, client, preparar):
    p = preparar()
    html = client.post(f"/programas/tramos/{p['id']}/reabrir", follow_redirects=True).data.decode()
    assert "no está aprobado" in html
