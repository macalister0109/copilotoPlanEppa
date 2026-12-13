"""T07 – Gestión de usuarios (S3, C2)."""
import io
import re
from html import unescape as html_unescape

import pytest
from conftest import login

from app.db import consultar, consultar_uno, ejecutar

ADMIN = "admin@colegio.cl"


@pytest.fixture
def admin(client, crear_usuario):
    crear_usuario(email=ADMIN, nombre="Admin", roles=["admin"])
    login(client, email=ADMIN)
    return client


def _usuario(app, email):
    with app.app_context():
        fila = consultar_uno("SELECT id, nombre, activo FROM usuario WHERE email = %s", (email,))
        if fila is None:
            return None
        roles = consultar(
            "SELECT r.codigo FROM usuario_rol ur JOIN rol r ON r.id = ur.rol_id "
            "WHERE ur.usuario_id = %s ORDER BY r.id", (fila["id"],))
        fila["roles"] = {r["codigo"] for r in roles}
        return fila


def _nuevo(client, **extra):
    datos = {"nombre": "Ana Pérez", "email": "ana@colegio.cl", "password": "Clave-segura-123",
             "roles": ["profesor"]}
    datos.update(extra)
    return client.post("/admin/usuarios", data=datos)


# --- Listado y creación ------------------------------------------------------

def test_listado_muestra_usuarios(admin, crear_usuario):
    crear_usuario(email="profe@colegio.cl", nombre="Profe Listado")
    r = admin.get("/admin/usuarios")
    assert r.status_code == 200
    assert "Profe Listado".encode() in r.data and b"profe@colegio.cl" in r.data


def test_crear_usuario_con_varios_roles(admin, app):
    r = _nuevo(admin, email=" Ana@Colegio.CL ", roles=["profesor", "admin"])
    assert r.status_code == 302
    u = _usuario(app, "ana@colegio.cl")
    assert u["nombre"] == "Ana Pérez" and u["activo"]
    assert set(u["roles"]) == {"profesor", "admin"}
    admin.post("/auth/logout")
    assert login(admin, email="ana@colegio.cl").status_code == 302


def test_solo_hay_dos_roles(admin, app):
    """Uso casi personal (S8): profesor y admin; admin hace lo que hacían UTP y jefe."""
    with app.app_context():
        assert {f["codigo"] for f in consultar("SELECT codigo FROM rol")} == {"profesor", "admin"}
    html = admin.get("/admin/usuarios").data
    assert b"jefe_especialidad" not in html and b'value="utp"' not in html


@pytest.mark.parametrize("extra,mensaje", [
    ({"nombre": "  "}, "nombre"),
    ({"email": "no-es-correo"}, "correo"),
    ({"password": "corta"}, "10 caracteres"),
    ({"roles": []}, "al menos un rol"),
    ({"roles": ["superusuario"]}, "Rol desconocido"),
    ({"roles": ["jefe_especialidad"]}, "Rol desconocido"),
    ({"roles": ["utp"]}, "Rol desconocido"),
])
def test_crear_valida_datos(admin, app, extra, mensaje):
    r = _nuevo(admin, **extra)
    assert r.status_code == 200
    assert mensaje.encode() in r.data
    with app.app_context():
        assert consultar_uno("SELECT COUNT(*) AS n FROM usuario")["n"] == 1  # solo el admin


def test_crear_rechaza_correo_repetido(admin, app, crear_usuario):
    crear_usuario(email="ana@colegio.cl")
    r = _nuevo(admin, email="ANA@colegio.cl")
    assert r.status_code == 200
    assert "ya existe".encode() in r.data


# --- Edición -------------------------------------------------------------------

def test_editar_nombre_y_roles(admin, app, crear_usuario):
    uid = crear_usuario(email="ana@colegio.cl", roles=["profesor"])
    assert admin.get(f"/admin/usuarios/{uid}").status_code == 200
    r = admin.post(f"/admin/usuarios/{uid}", data={
        "nombre": "Ana Editada", "email": "ana@colegio.cl", "roles": ["admin"], "activo": "1"})
    assert r.status_code == 302
    u = _usuario(app, "ana@colegio.cl")
    assert u["nombre"] == "Ana Editada" and set(u["roles"]) == {"admin"}


def test_desactivar_impide_entrar(admin, app, crear_usuario):
    uid = crear_usuario(email="ana@colegio.cl")
    admin.post(f"/admin/usuarios/{uid}", data={
        "nombre": "Ana", "email": "ana@colegio.cl", "roles": ["profesor"]})  # sin "activo"
    assert not _usuario(app, "ana@colegio.cl")["activo"]
    admin.post("/auth/logout")
    login(admin, email="ana@colegio.cl")
    assert admin.get("/").status_code == 302


def test_editar_restablece_contrasena(admin, crear_usuario):
    uid = crear_usuario(email="ana@colegio.cl")
    admin.post(f"/admin/usuarios/{uid}", data={
        "nombre": "Ana", "email": "ana@colegio.cl", "roles": ["profesor"], "activo": "1",
        "password": "Otra-clave-segura"})
    admin.post("/auth/logout")
    assert login(admin, email="ana@colegio.cl", password="Otra-clave-segura").status_code == 302


def test_editar_sin_contrasena_conserva_la_actual(admin, crear_usuario):
    uid = crear_usuario(email="ana@colegio.cl")
    admin.post(f"/admin/usuarios/{uid}", data={
        "nombre": "Ana", "email": "ana@colegio.cl", "roles": ["profesor"], "activo": "1", "password": ""})
    admin.post("/auth/logout")
    assert login(admin, email="ana@colegio.cl").status_code == 302


def test_editar_correo_repetido(admin, crear_usuario):
    crear_usuario(email="otro@colegio.cl")
    uid = crear_usuario(email="ana@colegio.cl")
    r = admin.post(f"/admin/usuarios/{uid}", data={
        "nombre": "Ana", "email": "otro@colegio.cl", "roles": ["profesor"], "activo": "1"})
    assert r.status_code == 200 and "ya existe".encode() in r.data


def test_editar_usuario_inexistente_da_404(admin):
    assert admin.get("/admin/usuarios/999999").status_code == 404
    assert admin.post("/admin/usuarios/999999", data={}).status_code == 404


def test_admin_no_puede_desactivarse_ni_quitarse_admin(admin, app):
    uid = _usuario(app, ADMIN)["id"]
    r = admin.post(f"/admin/usuarios/{uid}", data={
        "nombre": "Admin", "email": ADMIN, "roles": ["profesor"]})
    assert r.status_code == 200
    u = _usuario(app, ADMIN)
    assert u["activo"] and "admin" in u["roles"]


# --- Importación CSV -------------------------------------------------------------

CSV_MIXTO = (
    "nombre,email,roles\n"
    "Bea Soto,bea@colegio.cl,profesor\n"            # fila 2: ok
    "Ciro Díaz,ciro@colegio.cl,profesor admin\n"    # fila 3: ok
    "Sin Correo,no-es-correo,profesor\n"            # fila 4: correo
    "Repetido,profe@colegio.cl,profesor\n"          # fila 5: ya existe
    "Rol Malo,malo@colegio.cl,director\n"           # fila 6: rol
    "Sin Rol,sinrol@colegio.cl,\n"                  # fila 7: sin roles
    "Bea Doble,BEA@colegio.cl,profesor\n"           # fila 8: repetido en archivo
)


def _subir(client, texto, encoding="utf-8"):
    archivo = (io.BytesIO(texto.encode(encoding)), "usuarios.csv")
    return client.post("/admin/usuarios/importar", data={"archivo": archivo},
                       content_type="multipart/form-data")


def _contar_usuarios(app):
    with app.app_context():
        return consultar_uno("SELECT COUNT(*) AS n FROM usuario")["n"]


def test_formulario_de_importacion(admin):
    r = admin.get("/admin/usuarios/importar")
    assert r.status_code == 200 and b'type="file"' in r.data


def test_vista_previa_reporta_errores_por_fila_y_no_crea(admin, app, crear_usuario):
    crear_usuario(email="profe@colegio.cl")
    antes = _contar_usuarios(app)
    r = _subir(admin, CSV_MIXTO)
    assert r.status_code == 200
    html = r.data.decode()
    assert "2 filas válidas" in html and "5 con errores" in html
    for fila, texto in [(4, "correo"), (5, "ya existe"), (6, "Rol desconocido"),
                        (7, "al menos un rol"), (8, "repetido")]:
        assert re.search(rf"Fila {fila}\b.*?{texto}", html, re.S), f"falta error de fila {fila}"
    assert _contar_usuarios(app) == antes


def test_confirmar_crea_solo_filas_validas_con_contrasena_temporal(admin, app, crear_usuario):
    crear_usuario(email="profe@colegio.cl")
    r = admin.post("/admin/usuarios/importar", data={"contenido": CSV_MIXTO, "confirmar": "1"})
    assert r.status_code == 200
    html = r.data.decode()
    assert _usuario(app, "bea@colegio.cl")["roles"] == {"profesor"}
    assert _usuario(app, "ciro@colegio.cl")["roles"] == {"profesor", "admin"}
    assert _usuario(app, "malo@colegio.cl") is None
    # La contraseña temporal se muestra una vez y sirve para entrar.
    clave = re.search(r'data-email="bea@colegio.cl"[^>]*data-clave="([^"]+)"', html).group(1)
    assert len(clave) >= 12
    admin.post("/auth/logout")
    assert login(admin, email="bea@colegio.cl", password=clave).status_code == 302


def test_csv_de_excel_con_punto_y_coma_y_windows_1252(admin, app):
    texto = "nombre;email;roles\r\nÑuño Muñoz;nuno@colegio.cl;profesor|admin\r\n"
    r = _subir(admin, texto, encoding="cp1252")
    assert r.status_code == 200 and "1 filas válidas" in r.data.decode()
    # La vista previa devuelve el contenido ya decodificado en un campo oculto.
    contenido = re.search(r'<textarea[^>]*name="contenido"[^>]*>(.*?)</textarea>',
                          r.data.decode(), re.S).group(1)
    admin.post("/admin/usuarios/importar", data={"contenido": html_unescape(contenido), "confirmar": "1"})
    u = _usuario(app, "nuno@colegio.cl")
    assert u["nombre"] == "Ñuño Muñoz" and set(u["roles"]) == {"profesor", "admin"}


def test_csv_utf8_con_bom(admin):
    r = _subir(admin, "﻿nombre,email,roles\nBea,bea@colegio.cl,profesor\n")
    assert "1 filas válidas" in r.data.decode()


def test_csv_sin_columnas_obligatorias(admin):
    r = _subir(admin, "nombre,correo\nBea,bea@colegio.cl\n")
    assert r.status_code == 200
    assert "Faltan columnas".encode() in r.data


def test_importar_sin_archivo(admin):
    r = admin.post("/admin/usuarios/importar", data={})
    assert r.status_code == 200
    assert "Sube un archivo CSV".encode() in r.data
