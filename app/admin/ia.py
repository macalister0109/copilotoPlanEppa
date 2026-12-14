"""Administración de la IA (T13a, solo admin): /admin/ia (proveedor por acción, modelo de Groq y
límite diario) y /admin/uso (consultas a Groq y respuestas pegadas por usuario y día).

La clave de Groq vive solo en el .env del servidor: aquí solo se dice si está configurada."""
import re
from datetime import date, timedelta

from flask import flash, redirect, render_template, request, url_for

from ..db import consultar, transaccion
from ..permisos import requiere_rol
from ..services import ia, uso_ia
from . import bp

PROVEEDORES = {"groq": "Groq (respuesta automática)", "manual": "Copiar prompt (el docente lo pega en Claude)"}
ACCIONES = (  # (clave de config, nombre, para qué)
    ("ia_proveedor_ayuda", "Ayuda por sección", "Botones «Dame ideas» y «Revisa lo que escribí»."),
    ("ia_proveedor_extraccion", "Extracción de programas", "Leer OA y AE de un tramo del programa."),
    ("ia_proveedor_revision", "Revisión de alineación", "Revisión de la EPPA completa con el autochequeo."),
)
LIMITE_MAXIMO = 1000
_MODELO = re.compile(r"[A-Za-z0-9._:/-]{1,60}")
DIAS_POR_DEFECTO = 14


def valores_actuales():
    valores = {clave: ia.leer_config(clave, ia.PROVEEDOR_POR_DEFECTO.get(clave, "manual"))
               for clave, _, _ in ACCIONES}
    valores["ia_modelo"] = ia.leer_config("ia_modelo", ia.MODELO_POR_DEFECTO)
    valores["ia_limite_diario_default"] = str(ia.leer_config("ia_limite_diario_default",
                                                             uso_ia.LIMITE_POR_DEFECTO))
    return valores


def validar(form):
    datos, errores = {}, []
    for clave, nombre, _ in ACCIONES:
        datos[clave] = (form.get(clave) or "").strip()
        if datos[clave] not in PROVEEDORES:
            errores.append(f"Elige un proveedor válido para «{nombre}».")
    datos["ia_modelo"] = (form.get("ia_modelo") or "").strip()
    if not _MODELO.fullmatch(datos["ia_modelo"]):
        errores.append("Escribe el nombre del modelo tal como lo da Groq (sin espacios), "
                       "por ejemplo openai/gpt-oss-120b.")
    datos["ia_limite_diario_default"] = (form.get("ia_limite_diario_default") or "").strip()
    if not (datos["ia_limite_diario_default"].isdigit()
            and int(datos["ia_limite_diario_default"]) <= LIMITE_MAXIMO):
        errores.append(f"El límite diario debe ser un número entero entre 0 y {LIMITE_MAXIMO}.")
    else:
        datos["ia_limite_diario_default"] = str(int(datos["ia_limite_diario_default"]))
    return datos, errores


def guardar(datos):
    with transaccion() as cur:
        for clave, valor in datos.items():
            cur.execute("INSERT INTO config (clave, valor) VALUES (%s, %s) "
                        "ON DUPLICATE KEY UPDATE valor = VALUES(valor)", (clave, valor))


def _render(valores, errores=(), codigo=200):
    return render_template(
        "admin/ia.html", valores=valores, errores=errores, acciones=ACCIONES, proveedores=PROVEEDORES,
        hay_clave=ia.hay_clave_groq(), limite_maximo=LIMITE_MAXIMO,
    ), codigo


@bp.get("/ia")
@requiere_rol("admin")
def config_ia():
    return _render(valores_actuales())


@bp.post("/ia")
@requiere_rol("admin")
def guardar_config_ia():
    datos, errores = validar(request.form)
    if errores:
        return _render(datos, errores, 422)
    guardar(datos)
    flash("Configuración de la IA guardada. Se aplica desde la próxima consulta.", "success")
    return redirect(url_for("admin.config_ia"))


# --- Uso ---------------------------------------------------------------------------

def uso_por_dia(dias):
    """Filas {fecha, usuario_id, nombre, llamadas, tokens_entrada, tokens_salida, pegadas, errores}
    de los últimos `dias` días (hoy incluido), de la más reciente a la más antigua."""
    filas = {}

    def fila(fecha, usuario_id, nombre):
        return filas.setdefault((fecha, usuario_id), {
            "fecha": fecha, "usuario_id": usuario_id, "nombre": nombre, "llamadas": 0,
            "tokens_entrada": 0, "tokens_salida": 0, "pegadas": 0, "errores": 0})

    for f in consultar(
            "SELECT u.fecha, u.usuario_id, us.nombre, u.llamadas, u.tokens_entrada, u.tokens_salida "
            "FROM uso_ia u JOIN usuario us ON us.id = u.usuario_id "
            "WHERE u.fecha > CURDATE() - INTERVAL %s DAY", (dias,)):
        fila(f["fecha"], f["usuario_id"], f["nombre"]).update(
            llamadas=f["llamadas"], tokens_entrada=f["tokens_entrada"], tokens_salida=f["tokens_salida"])
    for f in consultar(
            "SELECT DATE(s.creado_en) AS fecha, s.usuario_id, us.nombre, "
            "SUM(s.proveedor = 'manual') AS pegadas, SUM(s.estado <> 'ok') AS errores "
            "FROM sugerencia_ia s JOIN usuario us ON us.id = s.usuario_id "
            "WHERE s.creado_en >= CURDATE() - INTERVAL %s DAY GROUP BY 1, 2, 3", (dias - 1,)):
        fila(f["fecha"], f["usuario_id"], f["nombre"]).update(
            pegadas=int(f["pegadas"] or 0), errores=int(f["errores"] or 0))
    return sorted(filas.values(), key=lambda f: (-f["fecha"].toordinal(), f["nombre"]))


@bp.get("/uso")
@requiere_rol("admin")
def uso_ia_admin():
    dias = request.args.get("dias", type=int) or DIAS_POR_DEFECTO
    dias = max(1, min(dias, 365))
    filas = uso_por_dia(dias)
    return render_template("admin/uso.html", filas=filas, dias=dias,
                           desde=date.today() - timedelta(days=dias - 1),
                           limite=valores_actuales()["ia_limite_diario_default"])
