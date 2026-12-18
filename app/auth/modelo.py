"""Usuarios y roles: consultas y verificación de credenciales."""
import secrets

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import consultar, consultar_uno, ejecutar, transaccion

ROLES = ("profesor", "admin")

# Hash fijo para comparar cuando el correo no existe: iguala el tiempo de respuesta
# y evita revelar qué correos están registrados.
_HASH_SEÑUELO = generate_password_hash(secrets.token_urlsafe(32))


MAX_FALLOS = 5
VENTANA_MINUTOS = 15


def clave_bloqueo(identificador):
    """Los intentos se cuentan por cuenta: si el identificador (correo o usuario) es de una
    cuenta, se usa su correo; así alternar correo y usuario no suma intentos extra."""
    fila = _buscar_por_identificador(identificador)
    return fila["email"] if fila else normalizar_email(identificador)


def esta_bloqueado(clave):
    fila = consultar_uno(
        "SELECT COUNT(*) AS n FROM intento_login "
        "WHERE email = %s AND creado_en > NOW() - INTERVAL %s MINUTE",
        (clave, VENTANA_MINUTOS),
    )
    return fila["n"] >= MAX_FALLOS


def registrar_fallo(clave):
    ejecutar("INSERT INTO intento_login (email) VALUES (%s)", (clave,))


def limpiar_fallos(clave):
    ejecutar("DELETE FROM intento_login WHERE email = %s", (clave,))


def normalizar_email(email):
    return (email or "").strip().lower()


normalizar_usuario = normalizar_email  # mismas reglas: sin espacios y en minúsculas


def _buscar_por_identificador(identificador):
    """Busca por correo si trae @; si no, por nombre de usuario."""
    valor = normalizar_email(identificador)
    if not valor:
        return None
    columna_sql = (
        "SELECT id, nombre, email, activo, password_hash, debe_cambiar_clave FROM usuario WHERE email = %s"
        if "@" in valor
        else "SELECT id, nombre, email, activo, password_hash, debe_cambiar_clave FROM usuario WHERE usuario = %s"
    )
    return consultar_uno(columna_sql, (valor,))


class Usuario(UserMixin):
    def __init__(self, fila, roles):
        self.id = fila["id"]
        self.nombre = fila["nombre"]
        self.email = fila["email"]
        self.activo = bool(fila["activo"])
        self.debe_cambiar_clave = bool(fila.get("debe_cambiar_clave"))
        self.roles = set(roles)

    @property
    def is_active(self):
        return self.activo

    def tiene_rol(self, *roles):
        return bool(self.roles.intersection(roles))


def _roles_de(usuario_id):
    filas = consultar(
        "SELECT r.codigo FROM usuario_rol ur JOIN rol r ON r.id = ur.rol_id "
        "WHERE ur.usuario_id = %s",
        (usuario_id,),
    )
    return [f["codigo"] for f in filas]


def obtener_usuario(usuario_id):
    fila = consultar_uno(
        "SELECT id, nombre, email, activo, debe_cambiar_clave FROM usuario WHERE id = %s", (usuario_id,)
    )
    return Usuario(fila, _roles_de(fila["id"])) if fila else None


def verificar_credenciales(identificador, password):
    """Devuelve el Usuario si el correo o usuario existe, está activo y la contraseña calza;
    si no, None."""
    fila = _buscar_por_identificador(identificador)
    if fila is None:
        check_password_hash(_HASH_SEÑUELO, password or "")
        return None
    if not check_password_hash(fila["password_hash"], password or ""):
        return None
    if not fila["activo"]:
        return None
    return Usuario(fila, _roles_de(fila["id"]))


def clave_correcta(usuario_id, password):
    fila = consultar_uno("SELECT password_hash FROM usuario WHERE id = %s", (usuario_id,))
    return bool(fila) and check_password_hash(fila["password_hash"], password or "")


def cambiar_clave(usuario_id, nueva):
    """La persona eligió su contraseña: deja de ser temporal."""
    ejecutar("UPDATE usuario SET password_hash = %s, debe_cambiar_clave = FALSE WHERE id = %s",
             (generate_password_hash(nueva), usuario_id))


def crear_usuario(nombre, email, password, roles=("profesor",), activo=True, usuario=None,
                  debe_cambiar_clave=False, especialidades=(), tutor_de=()):
    desconocidos = set(roles) - set(ROLES)
    if desconocidos:
        raise ValueError(f"Roles desconocidos: {sorted(desconocidos)}")
    with transaccion() as cur:
        cur.execute(
            "INSERT INTO usuario (nombre, email, usuario, password_hash, activo, debe_cambiar_clave) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (nombre.strip(), normalizar_email(email), normalizar_usuario(usuario) or None,
             generate_password_hash(password), activo, debe_cambiar_clave),
        )
        usuario_id = cur.lastrowid
        insertar_roles(cur, usuario_id, roles)
        if especialidades:
            from ..especialidades import asignar
            asignar(cur, usuario_id, especialidades)
        if tutor_de:
            from .. import tutorias
            tutorias.asignar(cur, usuario_id, tutor_de)
    return usuario_id


def insertar_roles(cur, usuario_id, roles):
    """Asigna roles dentro de una transacción."""
    for codigo in roles:
        cur.execute(
            "INSERT INTO usuario_rol (usuario_id, rol_id) SELECT %s, id FROM rol WHERE codigo = %s",
            (usuario_id, codigo),
        )
