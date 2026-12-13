"""T01 – Esqueleto del proyecto (C25)."""
import secrets

import pytest

from app import create_app


def test_create_app_en_modo_test(app):
    assert app.config["TESTING"] is True
    assert app.config["DB_NAME"].endswith("_test")


def test_salud_responde_ok_con_bd(client):
    r = client.get("/salud")
    assert r.status_code == 200
    assert r.get_json() == {"app": "ok", "bd": "ok"}


def test_salud_informa_bd_caida(bd_test):
    cfg = dict(bd_test, DB_PORT=1)  # puerto donde no hay nada
    r = create_app(cfg).test_client().get("/salud")
    assert r.status_code == 503
    assert r.get_json() == {"app": "ok", "bd": "error"}


def test_salud_no_filtra_detalles_del_error(bd_test):
    secreto = secrets.token_urlsafe(16)
    cfg = dict(bd_test, DB_PORT=1, DB_PASSWORD=secreto)
    r = create_app(cfg).test_client().get("/salud")
    assert secreto.encode() not in r.data
    assert b"Errno" not in r.data


def test_sin_secret_key_fuera_de_tests_falla(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({"TESTING": False, "SECRET_KEY": None})
