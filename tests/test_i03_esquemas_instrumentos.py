"""Instrumentos · I03 – Formato JSON de cada tipo, validación (con los espacios ____ del cloze) y puntaje máximo."""
import copy

import pytest

from app.services import instrumentos as ins

NIVELES = [{"nombre": "Logrado", "puntos": 4}, {"nombre": "Mayormente logrado", "puntos": 3},
           {"nombre": "Parcialmente logrado", "puntos": 2}, {"nombre": "Por lograr", "puntos": 1}]
RUBRICA = {"titulo": "Rúbrica del algoritmo", "instrucciones": "Marca un nivel por criterio.",
           "niveles": NIVELES,
           "criterios": [{"criterio": "Funcionalidad", "descriptores": ["a", "b", "c", "d"]},
                         {"criterio": "Equidad", "descriptores": ["a", "b", "c", "d"]}]}
PAUTA = {"titulo": "Pauta", "instrucciones": "Marca Sí o No.",
         "indicadores": [{"indicador": "Tiene un único inicio", "puntos": 1},
                         {"indicador": "Usa condicionales", "puntos": 2}]}
ESCALA = {"titulo": "Escala", "instrucciones": "Marca la frecuencia.",
          "niveles": [{"nombre": "Siempre", "puntos": 3}, {"nombre": "A veces", "puntos": 1},
                      {"nombre": "Nunca", "puntos": 0}],
          "indicadores": [{"indicador": "Propone ideas"}, {"indicador": "Escucha"}]}
PRUEBA = {"titulo": "Prueba", "instrucciones": "90 minutos.", "items": [
    {"tipo": "seleccion_multiple", "indicador": "Estructuras", "enunciado": "¿Qué estructura repite?",
     "opciones": ["Secuencia", "Condicional", "Bucle", "Variable"], "respuestas": ["Bucle"], "puntos": 2},
    {"tipo": "verdadero_falso", "indicador": "Estructuras", "enunciado": "Un rombo es una decisión.",
     "opciones": [], "respuestas": ["Verdadero"], "puntos": 1},
    {"tipo": "completacion", "indicador": "Conceptos", "enunciado": "Un algoritmo es un conjunto de ____ ____.",
     "opciones": [], "respuestas": ["pasos", "ordenados"], "puntos": 2.5},
    {"tipo": "desarrollo", "indicador": "Diseño", "enunciado": "Explica tu estrategia.",
     "opciones": [], "respuestas": ["Datos de entrada", "Regla de equidad"], "puntos": 4}]}
VALIDOS = {"rubrica": RUBRICA, "rubrica_presentacion": RUBRICA, "pauta_cotejo": PAUTA,
           "escala_apreciacion": ESCALA, "prueba": PRUEBA}


@pytest.mark.parametrize("tipo", ins.TIPOS)
def test_ejemplos_validos(tipo):
    assert ins.validar(tipo, VALIDOS[tipo]) == []


@pytest.mark.parametrize("tipo, maximo", [("rubrica", 8), ("rubrica_presentacion", 8), ("pauta_cotejo", 3),
                                          ("escala_apreciacion", 6), ("prueba", 9.5)])
def test_puntaje_maximo(tipo, maximo):
    assert ins.puntaje_maximo(tipo, VALIDOS[tipo]) == maximo


def _con(base, cambio):
    datos = copy.deepcopy(base)
    cambio(datos)
    return datos


def test_completacion_sin_espacios_no_se_guarda():
    def sin_espacios(d):
        d["items"][2]["enunciado"] = "Un algoritmo es un conjunto de pasos ordenados."
    errores = ins.validar("prueba", _con(PRUEBA, sin_espacios))
    assert any("Ítem 3" in e and "____" in e for e in errores), errores


def test_completacion_con_respuestas_que_no_calzan():
    def una_respuesta(d):
        d["items"][2]["respuestas"] = ["pasos"]
    errores = ins.validar("prueba", _con(PRUEBA, una_respuesta))
    assert any("2 espacios" in e and "1 respuesta" in e for e in errores), errores


def test_seleccion_multiple_con_respuesta_fuera_de_las_opciones():
    def fuera(d):
        d["items"][0]["respuestas"] = ["Función"]
    assert any("Ítem 1" in e for e in ins.validar("prueba", _con(PRUEBA, fuera)))


def test_verdadero_falso_solo_acepta_verdadero_o_falso():
    def raro(d):
        d["items"][1]["respuestas"] = ["Quizás"]
    assert any("Ítem 2" in e for e in ins.validar("prueba", _con(PRUEBA, raro)))


def test_rubrica_con_descriptores_que_no_calzan_con_los_niveles():
    def corto(d):
        d["criterios"][1]["descriptores"] = ["a", "b"]
    errores = ins.validar("rubrica", _con(RUBRICA, corto))
    assert any("Equidad" in e and "4 niveles" in e for e in errores), errores


def test_puntajes_en_medios_puntos():
    def raro(d):
        d["indicadores"][0]["puntos"] = 1.3
    assert any("medio punto" in e for e in ins.validar("pauta_cotejo", _con(PAUTA, raro)))


def test_esquema_incompleto():
    errores = ins.validar("pauta_cotejo", {"titulo": "x"})
    assert errores and any("indicadores" in e for e in errores)


@pytest.mark.parametrize("texto, tipo", [
    ("Rúbrica", "rubrica"), ("Rúbrica de presentación oral", "rubrica_presentacion"),
    ("Pauta de cotejo", "pauta_cotejo"), ("Lista de cotejo", "pauta_cotejo"),
    ("Escala de apreciación", "escala_apreciacion"), ("Prueba de desarrollo", "prueba"),
    ("Prueba estructurada", "prueba"), ("Pauta de observación directa", "pauta_cotejo"), ("Otro", "rubrica")])
def test_tipo_sugerido_desde_k(texto, tipo):
    assert ins.tipo_sugerido(texto) == tipo
