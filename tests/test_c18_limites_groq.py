"""C18 – Límites de Groq claros, razonamiento corto y revisión visible.

1. Un 429 por minuto dice cuánto esperar (no manda a Claude como si se hubiera acabado la cuota);
   el tope diario se distingue; el detalle de Groq queda en el log del servidor.
2. «Dame ideas» y «Revisa lo que escribí» piden razonamiento corto a los modelos gpt-oss (menos tokens).
3. «Revisar de nuevo» lleva al panel del prompt (#ayuda-ia) y en modo manual dice que arma un prompt.
"""
import logging

from groq_falso import groq_guion, usar_groq  # noqa: F401
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401
from test_t30_revision_ia import _pegar, _respuesta, rubrica  # noqa: F401

from app.services import ia

TPM = ("Rate limit reached for model `openai/gpt-oss-20b` in organization `org_x` service tier `on_demand` "
       "on tokens per minute (TPM): Limit 8000, Used 6500, Requested 2300. Please try again in 6.15s.")
TPD = ("Rate limit reached for model `openai/gpt-oss-120b` in organization `org_x` service tier `on_demand` "
       "on tokens per day (TPD): Limit 200000, Used 199000, Requested 2300. Please try again in 7m12.5s.")


def _limite(app, groq_guion, mensaje, cabeceras=None, accion="ideas"):  # noqa: F811
    groq_guion.codigo = 429
    groq_guion.error = {"error": {"message": mensaje, "type": "tokens", "code": "rate_limit_exceeded"}}
    groq_guion.cabeceras = cabeceras or {}
    with app.app_context():
        return ia.pedir(ia.armar_pedido(accion, "x"))


def test_limite_por_minuto_dice_cuanto_esperar(app, groq_guion):  # noqa: F811
    r = _limite(app, groq_guion, TPM)
    assert r.manual and "límite por minuto" in r.aviso
    assert "Espera unos 7 segundos y vuelve a intentar" in r.aviso
    assert "O copia el prompt y pégalo en otra IA." in r.aviso
    assert "Se agotó" not in r.aviso


def test_limite_por_minuto_usa_retry_after_si_no_hay_tiempo_en_el_mensaje(app, groq_guion):  # noqa: F811
    r = _limite(app, groq_guion, "Rate limit reached on requests per minute (RPM).", {"Retry-After": "12"})
    assert "Espera unos 12 segundos" in r.aviso


def test_tope_diario(app, groq_guion):  # noqa: F811
    r = _limite(app, groq_guion, TPD, accion="revisar")
    assert "cuota diaria gratuita de Groq" in r.aviso and "unos 8 minutos" in r.aviso
    assert "Copia el prompt y pégalo en otra IA." in r.aviso


def test_429_sin_detalle_mantiene_el_mensaje_general(app, groq_guion):  # noqa: F811
    r = _limite(app, groq_guion, "algo raro")
    assert "Se agotó por ahora la cuota gratuita de Groq." in r.aviso


def test_el_detalle_de_groq_queda_en_el_log(app, groq_guion, caplog):  # noqa: F811
    with caplog.at_level(logging.WARNING):
        _limite(app, groq_guion, TPM)
    assert "429" in caplog.text and "tokens per minute (TPM)" in caplog.text


def _cuerpo(app, groq_guion, accion, modelo="openai/gpt-oss-120b"):  # noqa: F811
    app.config.update(GROQ_MODEL=modelo, GROQ_MODEL_IDEAS="")
    with app.app_context():
        ia.pedir(ia.armar_pedido(accion, "x"))
    return groq_guion.peticiones[-1]


def test_ideas_y_revisar_piden_razonamiento_corto(app, groq_guion):  # noqa: F811
    assert _cuerpo(app, groq_guion, "ideas")["reasoning_effort"] == "low"
    assert _cuerpo(app, groq_guion, "revisar")["reasoning_effort"] == "low"


def test_alineacion_y_otros_modelos_no_lo_piden(app, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    assert "reasoning_effort" not in _cuerpo(app, groq_guion, "alineacion")
    assert "reasoning_effort" not in _cuerpo(app, groq_guion, "ideas", modelo="llama-3.3-70b-versatile")


def test_razonamiento_configurable(app, groq_guion):  # noqa: F811
    app.config.update(GROQ_RAZONAMIENTO="medium")
    assert _cuerpo(app, groq_guion, "ideas")["reasoning_effort"] == "medium"
    app.config.update(GROQ_RAZONAMIENTO="")
    assert "reasoning_effort" not in _cuerpo(app, groq_guion, "ideas")


def test_revisar_lleva_al_panel_y_en_manual_dice_que_arma_un_prompt(profe, eppa, rubrica):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert f'action="/eppa/{eppa}/revision#ayuda-ia"' in html
    assert "Armar prompt de revisión" in html
    html = profe.post(f"/eppa/{eppa}/revision", data={}).get_data(as_text=True)
    assert 'id="ayuda-ia"' in html
    _pegar(profe, eppa, _respuesta(rubrica))
    assert "Armar prompt para revisar de nuevo" in profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)


def test_con_groq_el_boton_no_habla_de_prompt(app, profe, eppa, groq_guion):  # noqa: F811
    usar_groq(app, "revision")
    html = profe.get(f"/eppa/{eppa}/revision").get_data(as_text=True)
    assert "Revisar alineación" in html and "Armar prompt" not in html
