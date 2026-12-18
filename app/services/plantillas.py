"""Plantillas Word que sube el admin (T34 la de la EPPA, W06a la del plan anual).

El archivo vive en UPLOAD_DIR/plantillas con un nombre por su hash, y `config` guarda la ruta relativa y el nombre
con que se subió. Así el material del colegio nunca está en el repo. Una plantilla que no pasa su validación no
reemplaza la vigente.
"""
import hashlib
import os
from datetime import datetime

from flask import current_app

from ..db import consultar_uno, transaccion


class Plantilla:
    def __init__(self, clave, clave_nombre, prefijo, validar, nombre_por_defecto):
        self.clave, self.clave_nombre, self.prefijo = clave, clave_nombre, prefijo
        self.validar, self.nombre_por_defecto = validar, nombre_por_defecto

    def instalar(self, contenido, nombre_original=None):
        """Valida (la validación lanza su excepción) y deja el Word como vigente. Devuelve su ruta relativa."""
        self.validar(contenido)
        nombre = f"plantillas/{self.prefijo}-{hashlib.sha256(contenido).hexdigest()[:16]}.docx"
        ruta = os.path.join(current_app.config["UPLOAD_DIR"], nombre)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "wb") as f:
            f.write(contenido)
        with transaccion() as cur:
            for clave, valor in ((self.clave, nombre),
                                 (self.clave_nombre, (nombre_original or self.nombre_por_defecto)[:255])):
                cur.execute("INSERT INTO config (clave, valor) VALUES (%s, %s) "
                            "ON DUPLICATE KEY UPDATE valor = VALUES(valor)", (clave, valor))
        return nombre

    def ruta(self):
        fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (self.clave,))
        if not fila:
            return None
        ruta = os.path.join(current_app.config["UPLOAD_DIR"], fila["valor"])
        return ruta if os.path.isfile(ruta) else None

    def hay(self):
        return self.ruta() is not None

    def datos(self):
        """{'nombre', 'ruta', 'subida_en'} de la vigente, o None si no hay."""
        ruta = self.ruta()
        if ruta is None:
            return None
        fila = consultar_uno("SELECT valor FROM config WHERE clave = %s", (self.clave_nombre,))
        return {"nombre": fila["valor"] if fila else os.path.basename(ruta), "ruta": ruta,
                "subida_en": datetime.fromtimestamp(os.path.getmtime(ruta))}

    def actual(self):
        """Los bytes del Word vigente, o None si no hay."""
        ruta = self.ruta()
        if ruta is None:
            return None
        with open(ruta, "rb") as f:
            return f.read()
