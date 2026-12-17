"""Detección de datos de estudiantes antes de enviar texto a la IA (T28, riesgo 1).

El texto de la EPPA sale del colegio: hacia Groq o hacia la cuenta de Claude, ChatGPT o Gemini del docente. Antes
de eso se buscan RUT y patrones de nombres de personas; si aparecen, el docente ve el aviso y
elige corregir o enviar igual. Es una ayuda, no un filtro perfecto: prefiere avisar de más.

`detectar(texto) -> [{"tipo": "rut" | "nombre", "texto": str}]` (sin repetidos, en orden).
`registrar_confirmacion(usuario_id, eppa_id, seccion)`: deja constancia de un «Enviar igual», sin el texto.

Las palabras comunes con mayúscula que no son nombres ("Tu Primer Sistema") están en
`palabras_no_nombres.txt`, junto a este archivo: se comparan sin mayúsculas ni tildes.
"""
import re
import unicodedata
from pathlib import Path

from ..db import ejecutar

_MAYUS = "A-ZÁÉÍÓÚÑ"
_MINUS = "a-záéíóúñü"
_PALABRA = rf"[{_MAYUS}][{_MINUS}]+"

_RUT = re.compile(r"(?<![\d.])(?:\d{1,2}\.\d{3}\.\d{3}|\d{7,8})-[\dkK](?![\w])")

# "la alumna Sofía", "el estudiante Pedro González", "su compañera Antonia Muñoz"
_CON_PISTA = re.compile(
    r"(?i:\b(?:alumn[oa]s?|estudiantes?|niñ[oa]s?|apoderad[oa]s?|compañer[oa]s?|joven)\s+"
    r"(?:(?:llamad[oa]|de\s+nombre)\s+)?)"
    rf"({_PALABRA}(?:\s+{_PALABRA})?)")

# Nombre y apellido en medio de una oración: "trabajará con Martina Rojas en parejas"
_NOMBRE_APELLIDO = re.compile(rf"(?<=[{_MINUS},;:] )({_PALABRA}) ({_PALABRA})")

# Palabras con mayúscula frecuentes en una EPPA que no son nombres de estudiantes.
_NO_SON_NOMBRES = {
    "Aprendizaje", "Aprendizajes", "Basado", "Basados", "Proyectos", "Proyecto", "Servicio", "Juegos",
    "Retos", "Problemas", "Google", "Classroom", "Drive", "Docs", "Forms", "Meet", "Visual", "Studio",
    "Code", "Microsoft", "Word", "Excel", "Power", "Point", "PowerPoint", "Teams", "Office", "Python",
    "Java", "JavaScript", "Scratch", "Arduino", "Linux", "Windows", "Ubuntu", "Packet", "Tracer", "Cisco",
    "Base", "Bases", "Datos", "Programación", "Sistemas", "Sistema", "Operativos", "Operativo", "Redes",
    "Diagramas", "Diagrama", "Flujo", "Marista", "Maristas", "Champagnat", "María", "Marcelino",
    "Hermanos", "Formación", "General", "Técnico", "Técnica", "Profesional", "Educación", "Mineduc",
    "Plan", "Anual", "Unidad", "Módulo", "Semana", "Santa", "Fiestas", "Patrias", "Dios", "Jesús",
    "Cristo", "Iglesia", "Chile", "Santiago", "Región", "Metropolitana", "Diseño", "Universal",
    "Pauta", "Cotejo", "Rúbrica", "Escala", "Apreciación", "Prueba", "Guía", "Taller", "Laboratorio",
    "Centro", "Recursos", "Biblioteca", "Kiosco", "Kiosquito", "Colegio", "Liceo", "Escuela",
}


ARCHIVO_PALABRAS = Path(__file__).with_name("palabras_no_nombres.txt")


def _clave(palabra):
    return "".join(c for c in unicodedata.normalize("NFD", palabra) if unicodedata.category(c) != "Mn").lower()


def _leer_palabras():
    palabras = set()
    for linea in ARCHIVO_PALABRAS.read_text(encoding="utf-8").splitlines():
        if not linea.lstrip().startswith("#"):
            palabras.update(_clave(p) for p in linea.split())
    return palabras


_COMUNES = _leer_palabras() | {_clave(p) for p in _NO_SON_NOMBRES}


def _es_comun(palabra):
    return _clave(palabra) in _COMUNES


def detectar(texto):
    hallazgos, vistos = [], set()

    def agregar(tipo, fragmento):
        if fragmento not in vistos:
            vistos.add(fragmento)
            hallazgos.append({"tipo": tipo, "texto": fragmento})

    for m in _RUT.finditer(texto or ""):
        agregar("rut", m.group(0))
    for m in _CON_PISTA.finditer(texto or ""):
        palabras = [p for p in m.group(1).split() if not _es_comun(p)]
        if palabras and palabras[0] == m.group(1).split()[0]:
            agregar("nombre", " ".join(palabras))
    for m in _NOMBRE_APELLIDO.finditer(texto or ""):
        if not _es_comun(m.group(1)) and not _es_comun(m.group(2)):
            agregar("nombre", f"{m.group(1)} {m.group(2)}")
    return hallazgos


def registrar_confirmacion(usuario_id, eppa_id, seccion):
    ejecutar("INSERT INTO pii_confirmacion (usuario_id, eppa_id, seccion) VALUES (%s, %s, %s)",
             (usuario_id, eppa_id, seccion))
