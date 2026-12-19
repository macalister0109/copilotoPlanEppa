"""Administración de la IA (T13a, solo admin): /admin/ia (proveedor por acción, límite diario y máximo de
ajustes por respuesta, R04;
el modelo de Groq se muestra, pero se cambia en GROQ_MODEL del .env) y /admin/uso (consultas a Groq y respuestas pegadas por usuario y día).

La clave de Groq vive solo en el .env del servidor: aquí solo se dice si está configurada."""
from datetime import date, timedelta

from flask import current_app, flash, redirect, render_template, request, url_for

from ..db import consultar, transaccion
from ..permisos import requiere_rol
from ..services import especificaciones, ia, uso_ia
from . import bp

PROVEEDORES = {clave: f"{x.nombre} ({'respuesta automática' if x.automatica else 'copiar y pegar'})"
               for clave, x in ia.IAS.items()}
SOLO_ADMIN = {"ia_proveedor_extraccion"}  # su IA no tiene que estar entre las que se ofrecen a los docentes
ACCIONES = (  # (clave de config, nombre, para qué)
    ("ia_proveedor_ayuda", "Ayuda por sección", "Botones «Dame ideas» y «Revisa lo que escribí»."),
    ("ia_proveedor_extraccion", "Extracción de programas", "Leer OA y AE de un tramo del programa."),
    ("ia_proveedor_revision", "Revisión de alineación", "Revisión de la EPPA completa con el autochequeo."),
    ("ia_proveedor_instrumento", "Instrumentos de evaluación",
     "Rúbricas, pautas, escalas y pruebas desde cada evaluación de K (respuestas largas: Groq puede "
     "chocar con su límite por minuto)."),
)
NOMBRE_ACCION = {"ideas": "ideas", "revisar": "revisar", "alineacion": "revisión de alineación",
                 "extraccion": "extracción", "instrumento": "instrumento"}
LIMITE_MAXIMO = 1000
DIAS_POR_DEFECTO = 14


def valores_actuales():
    valores = {clave: ia.normalizar(ia.leer_config(clave, ia.PROVEEDOR_POR_DEFECTO.get(clave, "claude")))
               for clave, _, _ in ACCIONES}
    valores[ia.CLAVE_OFRECIDAS] = ia.ofrecidas()
    valores["ia_limite_diario_default"] = str(ia.leer_config("ia_limite_diario_default",
                                                             uso_ia.LIMITE_POR_DEFECTO))
    valores["ia_max_ajustes"] = str(ia.max_ajustes())
    valores["instrumento_umbral_oa"] = str(especificaciones.umbral())
    valores[ia.CLAVE_RAZONAMIENTO_ALINEACION] = _razonamiento_actual()
    return valores


def _razonamiento_actual():
    valor = str(ia.leer_config(ia.CLAVE_RAZONAMIENTO_ALINEACION, "") or "").strip()
    return valor if valor in ia.RAZONAMIENTOS else ""


def validar(form):
    datos, errores = {}, []
    elegidas = {ia.normalizar(x) for x in form.getlist(ia.CLAVE_OFRECIDAS)}
    ofrecidas = [x for x in ia.IAS if x in elegidas]
    datos[ia.CLAVE_OFRECIDAS] = ofrecidas
    if not ofrecidas:
        errores.append("Ofrece al menos una IA a los docentes.")
    for clave, nombre, _ in ACCIONES:
        datos[clave] = ia.normalizar(form.get(clave))
        if datos[clave] not in PROVEEDORES:
            errores.append(f"Elige un proveedor válido para «{nombre}».")
        elif ofrecidas and clave not in SOLO_ADMIN and datos[clave] not in ofrecidas:
            errores.append(f"La IA por defecto de «{nombre}» ({ia.IAS[datos[clave]].nombre}) no está entre "
                           "las que se ofrecen.")
    datos["ia_limite_diario_default"] = (form.get("ia_limite_diario_default") or "").strip()
    if not (datos["ia_limite_diario_default"].isdigit()
            and int(datos["ia_limite_diario_default"]) <= LIMITE_MAXIMO):
        errores.append(f"El límite diario debe ser un número entero entre 0 y {LIMITE_MAXIMO}.")
    else:
        datos["ia_limite_diario_default"] = str(int(datos["ia_limite_diario_default"]))
    # R04: si el formulario no trae el campo (versión anterior de la página), se conserva el valor actual.
    ajustes = form.get("ia_max_ajustes")
    datos["ia_max_ajustes"] = str(ia.max_ajustes()) if ajustes is None else ajustes.strip()
    if not (datos["ia_max_ajustes"].isdigit() and int(datos["ia_max_ajustes"]) <= ia.MAX_AJUSTES_TOPE):
        errores.append(f"El máximo de ajustes debe ser un número entero entre 0 y {ia.MAX_AJUSTES_TOPE}.")
    else:
        datos["ia_max_ajustes"] = str(int(datos["ia_max_ajustes"]))
    # W03: % del puntaje sobre el que la tabla de especificaciones avisa que un OA concentra el instrumento.
    umbral = form.get("instrumento_umbral_oa")
    datos["instrumento_umbral_oa"] = str(especificaciones.umbral()) if umbral is None else umbral.strip()
    minimo, maximo = especificaciones.UMBRAL_MINIMO, especificaciones.UMBRAL_MAXIMO
    if not (datos["instrumento_umbral_oa"].isdigit() and minimo <= int(datos["instrumento_umbral_oa"]) <= maximo):
        errores.append(f"El umbral de concentración por OA debe ser un número entero entre {minimo} y {maximo}.")
    else:
        datos["instrumento_umbral_oa"] = str(int(datos["instrumento_umbral_oa"]))
    # IA01: razonamiento propio de la alineación ("" = el del modelo). Sin el campo, se conserva el actual.
    clave = ia.CLAVE_RAZONAMIENTO_ALINEACION
    valor = form.get(clave)
    datos[clave] = _razonamiento_actual() if valor is None else valor.strip()
    if datos[clave] not in ia.RAZONAMIENTOS:
        errores.append("Elige un razonamiento válido para la revisión de alineación.")
    return datos, errores


def guardar(datos):
    with transaccion() as cur:
        for clave, valor in datos.items():
            valor = ",".join(valor) if isinstance(valor, list) else valor
            cur.execute("INSERT INTO config (clave, valor) VALUES (%s, %s) "
                        "ON DUPLICATE KEY UPDATE valor = VALUES(valor)", (clave, valor))


def _render(valores, errores=(), codigo=200):
    return render_template(
        "admin/ia.html", valores=valores, errores=errores, acciones=ACCIONES, proveedores=PROVEEDORES,
        hay_clave=ia.hay_clave_groq(), limite_maximo=LIMITE_MAXIMO, ajustes_tope=ia.MAX_AJUSTES_TOPE,
        umbral_minimo=especificaciones.UMBRAL_MINIMO, umbral_maximo=especificaciones.UMBRAL_MAXIMO,
        modelo=ia.modelo_de("revisar"), modelo_ideas=ia.modelo_de("ideas"), razonamientos=ia.RAZONAMIENTOS,
        timeout_alineacion=current_app.config.get("IA_TIMEOUT_ALINEACION", ia.TIMEOUT_ALINEACION_POR_DEFECTO),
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
            "tokens_entrada": 0, "tokens_salida": 0, "pegadas": 0, "errores": 0, "motivos": []})

    for f in consultar(
            "SELECT u.fecha, u.usuario_id, us.nombre, u.llamadas, u.tokens_entrada, u.tokens_salida "
            "FROM uso_ia u JOIN usuario us ON us.id = u.usuario_id "
            "WHERE u.fecha > CURDATE() - INTERVAL %s DAY", (dias,)):
        fila(f["fecha"], f["usuario_id"], f["nombre"]).update(
            llamadas=f["llamadas"], tokens_entrada=f["tokens_entrada"], tokens_salida=f["tokens_salida"])
    for f in consultar(
            "SELECT DATE(s.creado_en) AS fecha, s.usuario_id, us.nombre, "
            "SUM(s.proveedor IN ('manual', 'claude', 'chatgpt', 'gemini')) AS pegadas, SUM(s.estado <> 'ok') AS errores "
            "FROM sugerencia_ia s JOIN usuario us ON us.id = s.usuario_id "
            "WHERE s.creado_en >= CURDATE() - INTERVAL %s DAY GROUP BY 1, 2, 3", (dias - 1,)):
        fila(f["fecha"], f["usuario_id"], f["nombre"]).update(
            pegadas=int(f["pegadas"] or 0), errores=int(f["errores"] or 0))
    # IA01: «Con error» por motivo y acción.
    for f in consultar(
            "SELECT DATE(s.creado_en) AS fecha, s.usuario_id, us.nombre, s.motivo, s.accion, COUNT(*) AS n "
            "FROM sugerencia_ia s JOIN usuario us ON us.id = s.usuario_id "
            "WHERE s.creado_en >= CURDATE() - INTERVAL %s DAY AND s.estado <> 'ok' "
            "GROUP BY 1, 2, 3, 4, 5 ORDER BY n DESC, s.motivo, s.accion", (dias - 1,)):
        fila(f["fecha"], f["usuario_id"], f["nombre"])["motivos"].append(
            (ia.nombre_motivo(f["motivo"]), NOMBRE_ACCION.get(f["accion"], f["accion"]), int(f["n"])))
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
