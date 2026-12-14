"""Recarga las semillas de prompts y chips en la BD de test (el fixture `bd` vacía las tablas).

Ejecuta los INSERT de la migración 008 y, desde la 014, los INSERT/UPDATE que versionan los prompts
(prompt_plantilla), en el mismo orden que el runner de migraciones.
"""
from app.db import ejecutar
from app.migraciones import CARPETA, _sentencias

DESDE_PROMPTS = "014"


def cargar(app):
    with app.app_context():
        for s in _sentencias((CARPETA / "008_prompts_y_catalogos_ia.sql").read_text(encoding="utf-8")):
            if s.startswith("INSERT"):
                ejecutar(s)
        for archivo in sorted(CARPETA.glob("[0-9][0-9][0-9]_*.sql")):
            if archivo.stem[:3] < DESDE_PROMPTS:
                continue
            for s in _sentencias(archivo.read_text(encoding="utf-8")):
                if s.startswith(("INSERT", "UPDATE")) and "prompt_plantilla" in s:
                    ejecutar(s)
