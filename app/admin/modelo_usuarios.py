"""Usuarios para la administración: validación, altas, edición e importación CSV.

La validación devuelve (datos_limpios, errores) para que la vista re-muestre el formulario.
"""
import csv
import io
import re
import secrets
import unicodedata

from werkzeug.security import generate_password_hash

from ..auth.modelo import ROLES, crear_usuario, insertar_roles, normalizar_email, normalizar_usuario
from ..db import consultar, consultar_uno, transaccion
from .. import tutorias
from ..especialidades import asignar as asignar_especialidades

MIN_PASSWORD = 10
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USUARIO = re.compile(r"^[a-z0-9._-]{3,40}$")
_ALFABETO_CLAVE = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O, 1/l/I


# --- Consultas -----------------------------------------------------------------

def _roles_por_usuario():
    filas = consultar(
        "SELECT ur.usuario_id, r.codigo FROM usuario_rol ur JOIN rol r ON r.id = ur.rol_id "
        "ORDER BY r.id"
    )
    por_usuario = {}
    for f in filas:
        por_usuario.setdefault(f["usuario_id"], []).append(f["codigo"])
    return por_usuario


def _especialidades_por_usuario():
    filas = consultar(
        "SELECT ue.usuario_id, e.nombre FROM usuario_especialidad ue "
        "JOIN especialidad e ON e.id = ue.especialidad_id ORDER BY e.nombre"
    )
    por_usuario = {}
    for f in filas:
        por_usuario.setdefault(f["usuario_id"], []).append(f["nombre"])
    return por_usuario


def listar_usuarios():
    usuarios = consultar("SELECT id, nombre, email, usuario, activo FROM usuario ORDER BY nombre")
    roles = _roles_por_usuario()
    especialidades = _especialidades_por_usuario()
    tutorias_por_usuario = {}
    for c in consultar("SELECT id, anio, nivel, letra, tutor_id FROM curso WHERE tutor_id IS NOT NULL "
                       "ORDER BY anio, nivel, letra"):
        tutorias_por_usuario.setdefault(c["tutor_id"], []).append(tutorias.etiqueta(c))
    for u in usuarios:
        u["roles"] = roles.get(u["id"], [])
        u["especialidades"] = especialidades.get(u["id"], [])
        u["tutor_de"] = tutorias_por_usuario.get(u["id"], [])
    return usuarios


def opciones_especialidad(usuario_id=None):
    """Especialidades para las casillas: las activas y las inactivas que el usuario ya tiene."""
    return consultar(
        "SELECT id, nombre, activo FROM especialidad WHERE activo OR id IN "
        "(SELECT especialidad_id FROM usuario_especialidad WHERE usuario_id = %s) "
        "ORDER BY nombre", (usuario_id or 0,))


def obtener(usuario_id):
    fila = consultar_uno(
        "SELECT id, nombre, email, usuario, activo FROM usuario WHERE id = %s", (usuario_id,)
    )
    if fila is None:
        return None
    filas = consultar(
        "SELECT r.codigo FROM usuario_rol ur JOIN rol r ON r.id = ur.rol_id "
        "WHERE ur.usuario_id = %s",
        (usuario_id,),
    )
    fila["roles"] = [r["codigo"] for r in filas]
    fila["especialidades"] = [f["especialidad_id"] for f in consultar(
        "SELECT especialidad_id FROM usuario_especialidad WHERE usuario_id = %s", (usuario_id,))]
    fila["tutor_de"] = [c["id"] for c in tutorias.de_usuario(usuario_id)]
    return fila


def _email_en_uso(email, excepto_id=None):
    fila = consultar_uno("SELECT id FROM usuario WHERE email = %s", (email,))
    return fila is not None and fila["id"] != excepto_id


def _usuario_en_uso(usuario, excepto_id=None):
    fila = consultar_uno("SELECT id FROM usuario WHERE usuario = %s", (usuario,))
    return fila is not None and fila["id"] != excepto_id


# --- Validación ----------------------------------------------------------------

def _validar_roles(roles):
    """Devuelve (roles sin repetir, errores)."""
    roles = [r for r in dict.fromkeys(roles) if r]
    errores = []
    if not roles:
        errores.append("Elige al menos un rol.")
    desconocidos = [r for r in roles if r not in ROLES]
    if desconocidos:
        errores.append(f"Rol desconocido: {', '.join(desconocidos)}.")
    return roles, errores


def validar_formulario(form, usuario_id=None):
    """Valida el formulario de alta (usuario_id=None) o de edición."""
    errores = []
    nombre = (form.get("nombre") or "").strip()
    email = normalizar_email(form.get("email"))
    usuario = normalizar_usuario(form.get("usuario")) or None
    password = form.get("password") or ""

    if not nombre:
        errores.append("Escribe el nombre.")
    if not _EMAIL.match(email):
        errores.append("Escribe un correo válido.")
    elif _email_en_uso(email, excepto_id=usuario_id):
        errores.append("Ese correo ya existe en otro usuario.")
    if usuario and not _USUARIO.match(usuario):
        errores.append("El nombre de usuario debe tener de 3 a 40 caracteres: letras sin tilde, "
                       "números, punto, guion o guion bajo.")
    elif usuario and _usuario_en_uso(usuario, excepto_id=usuario_id):
        errores.append("Ese nombre de usuario ya existe.")
    if usuario_id is None or password:
        if len(password) < MIN_PASSWORD:
            errores.append(f"La contraseña debe tener al menos {MIN_PASSWORD} caracteres.")
    roles, errores_rol = _validar_roles(form.getlist("roles"))
    errores += errores_rol
    especialidades, error_esp = _validar_especialidades(form.getlist("especialidades"), usuario_id)
    if error_esp:
        errores.append(error_esp)
    tutor_de, errores_tutor = tutorias.validar(form.getlist("tutor_de"), usuario_id)
    errores += errores_tutor

    datos = {"nombre": nombre, "email": email, "usuario": usuario, "password": password,
             "roles": roles, "activo": bool(form.get("activo")), "especialidades": especialidades,
             "tutor_de": tutor_de}
    return datos, errores


def _validar_especialidades(valores, usuario_id=None):
    """Ids de especialidades activas (o ya asignadas al usuario). Devuelve (ids, error o None)."""
    permitidas = {e["id"] for e in opciones_especialidad(usuario_id)}
    ids, invalida = [], False
    for v in dict.fromkeys(valores):
        if (v or "").strip().isdigit() and int(v) in permitidas:
            ids.append(int(v))
        else:
            invalida = True
    return ids, "Elige especialidades válidas." if invalida else None


# --- Escritura -----------------------------------------------------------------

def crear(datos):
    return crear_usuario(nombre=datos["nombre"], email=datos["email"], usuario=datos["usuario"],
                         password=datos["password"], roles=datos["roles"], debe_cambiar_clave=True,
                         especialidades=datos["especialidades"], tutor_de=datos["tutor_de"])


def actualizar(usuario_id, datos, clave_temporal=True):
    """Si trae contraseña nueva, queda temporal (la persona la cambia al entrar), salvo que el
    admin se la esté poniendo a sí mismo (`clave_temporal=False`)."""
    with transaccion() as cur:
        cur.execute(
            "UPDATE usuario SET nombre = %s, email = %s, usuario = %s, activo = %s WHERE id = %s",
            (datos["nombre"], datos["email"], datos["usuario"], datos["activo"], usuario_id),
        )
        if datos["password"]:
            cur.execute(
                "UPDATE usuario SET password_hash = %s, debe_cambiar_clave = %s WHERE id = %s",
                (generate_password_hash(datos["password"]), clave_temporal, usuario_id),
            )
        cur.execute("DELETE FROM usuario_rol WHERE usuario_id = %s", (usuario_id,))
        insertar_roles(cur, usuario_id, datos["roles"])
        asignar_especialidades(cur, usuario_id, datos["especialidades"])
        tutorias.asignar(cur, usuario_id, datos["tutor_de"])


def clave_temporal(largo=12):
    return "".join(secrets.choice(_ALFABETO_CLAVE) for _ in range(largo))


# --- Importación CSV -------------------------------------------------------------

COLUMNAS_OBLIGATORIAS = ("nombre", "email", "roles")


class ErrorCSV(ValueError):
    pass


def decodificar(contenido_bytes):
    """Excel en Chile guarda en UTF-8 (a veces con BOM) o en Windows-1252."""
    try:
        return contenido_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido_bytes.decode("cp1252")


def analizar_csv(texto):
    """Valida el CSV sin escribir nada.

    Devuelve una lista de filas {"fila", "nombre", "email", "roles", "errores"}; `fila` es el
    número de línea en la planilla (la 1 es el encabezado). Lanza ErrorCSV si faltan columnas.
    """
    texto = texto.lstrip("﻿")
    primera = texto.splitlines()[0] if texto.strip() else ""
    separador = ";" if primera.count(";") > primera.count(",") else ","
    lector = csv.DictReader(io.StringIO(texto), delimiter=separador)
    columnas = [(c or "").strip().lower() for c in (lector.fieldnames or [])]
    faltan = [c for c in COLUMNAS_OBLIGATORIAS if c not in columnas]
    if faltan:
        raise ErrorCSV(f"Faltan columnas: {', '.join(faltan)}. "
                       "Encabezado esperado: nombre, email, roles.")
    lector.fieldnames = columnas

    por_nombre = {_clave_nombre(e["nombre"]): e for e in consultar(
        "SELECT id, nombre FROM especialidad WHERE activo")}
    vistos = set()
    filas = []
    for numero, crudo in enumerate(lector, start=2):
        if not any((v or "").strip() for k, v in crudo.items() if k):
            continue  # fila vacía
        nombre = (crudo.get("nombre") or "").strip()
        email = normalizar_email(crudo.get("email"))
        errores = []
        if not nombre:
            errores.append("falta el nombre")
        if not _EMAIL.match(email):
            errores.append("correo no válido")
        elif email in vistos:
            errores.append("correo repetido en el archivo")
        elif _email_en_uso(email):
            errores.append("ya existe un usuario con ese correo")
        vistos.add(email)
        roles, errores_rol = _validar_roles(
            re.split(r"[\s|/]+", (crudo.get("roles") or "").strip().lower())
        )
        errores += [e.rstrip(".") for e in errores_rol]
        especialidades = []
        for texto_esp in (t.strip() for t in (crudo.get("especialidades") or "").split("|")):
            if not texto_esp:
                continue
            esp = por_nombre.get(_clave_nombre(texto_esp))
            if esp is None:
                errores.append(f"especialidad desconocida: {texto_esp}")
            elif esp not in especialidades:
                especialidades.append(esp)
        filas.append({"fila": numero, "nombre": nombre, "email": email, "roles": roles,
                      "especialidades": especialidades, "errores": errores})
    return filas


def _clave_nombre(texto):
    """Nombre comparable: sin tildes, sin mayúsculas y con espacios simples."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto)
                         if unicodedata.category(c) != "Mn")
    return " ".join(sin_tildes.lower().split())


def importar(filas):
    """Crea, en una transacción, las filas sin errores. Devuelve [(nombre, email, clave)]."""
    creados = []
    with transaccion() as cur:
        for f in (f for f in filas if not f["errores"]):
            clave = clave_temporal()
            cur.execute(
                "INSERT INTO usuario (nombre, email, password_hash, debe_cambiar_clave) "
                "VALUES (%s, %s, %s, TRUE)",
                (f["nombre"], f["email"], generate_password_hash(clave)),
            )
            usuario_id = cur.lastrowid
            insertar_roles(cur, usuario_id, f["roles"])
            asignar_especialidades(cur, usuario_id, [e["id"] for e in f["especialidades"]])
            creados.append((f["nombre"], f["email"], clave))
    return creados
