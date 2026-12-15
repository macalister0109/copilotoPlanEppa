"""Instrumentos · I06 – Copiar el instrumento con su escala y vista para imprimir (o guardar como PDF)."""
from conftest import login
from test_i03_esquemas_instrumentos import PAUTA, PRUEBA, RUBRICA
from test_i04_generar_instrumento import _pegar, _url, evaluacion  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import ejecutar
from app.eppa import instrumentos as ins


def _texto(app, evaluacion):  # noqa: F811
    with app.app_context():
        return ins.texto_plano(ins.obtener(evaluacion))


def test_texto_para_copiar_de_una_rubrica(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "rubrica", RUBRICA)
    texto = _texto(app, evaluacion)
    for esperado in ("Rúbrica del algoritmo", "Instrucciones: Marca un nivel por criterio.", "Criterio: Funcionalidad",
                     "- Logrado (4 pts): a", "Escala de notas (puntaje máximo 8 pts, exigencia 60 %)", "5 pts: 4,2"):
        assert esperado in texto, esperado
    assert "·" not in texto


def test_texto_de_una_prueba_con_pauta(app, profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "prueba", PRUEBA)
    texto = _texto(app, evaluacion)
    for esperado in ("1. ¿Qué estructura repite? (2 pts)", "a) Secuencia", "3. Un algoritmo es un conjunto de ____ ____. "
                     "(2,5 pts)", "Pauta de corrección", "3. pasos / ordenados"):
        assert esperado in texto, esperado


def test_pagina_con_boton_copiar(profe, eppa, evaluacion):  # noqa: F811
    _pegar(profe, eppa, evaluacion, "pauta_cotejo", PAUTA)
    html = profe.get(_url(eppa, evaluacion)).get_data(as_text=True)
    assert 'id="instrumento-texto"' in html and 'data-ia-copiar="instrumento-texto"' in html
    assert f'href="{_url(eppa, evaluacion, "/imprimir")}"' in html


def test_vista_para_imprimir(app, client, profe, eppa, evaluacion, crear_usuario):  # noqa: F811
    from test_t35_accesibilidad import problemas
    _pegar(profe, eppa, evaluacion, "prueba", PRUEBA)
    client.post("/auth/logout")
    otra = crear_usuario(email="otra@colegio.cl", nombre="Otra", roles=["profesor"])
    with app.app_context():
        ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, 'codocente')",
                 (eppa, otra))
    login(client, email="otra@colegio.cl")
    r = client.get(_url(eppa, evaluacion, "/imprimir"))
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for esperado in ("Nombre:", "Prueba", "¿Qué estructura repite?", "Pauta de corrección", "Escala de notas",
                     "Imprimir o guardar como PDF"):
        assert esperado in html, esperado
    # La hoja del estudiante va antes de la pauta (que queda en otra página al imprimir).
    assert html.index("¿Qué estructura repite?") < html.index("Pauta de corrección")
    assert problemas(html) == []


def test_imprimir_sin_instrumento_es_404(profe, eppa, evaluacion):  # noqa: F811
    assert profe.get(_url(eppa, evaluacion, "/imprimir")).status_code == 404
