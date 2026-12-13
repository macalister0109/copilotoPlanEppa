"""Chequeo de salud para Docker y monitoreo. No expone detalles de errores."""
from flask import Blueprint, current_app, jsonify

from .db import conectar

bp = Blueprint("salud", __name__)


@bp.get("/salud")
def salud():
    try:
        conn = conectar()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        finally:
            conn.close()
    except Exception:
        current_app.logger.exception("Chequeo de salud: la BD no responde")
        return jsonify(app="ok", bd="error"), 503
    return jsonify(app="ok", bd="ok"), 200
