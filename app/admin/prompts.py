"""Versiones de prompts (T13b, solo admin): /admin/prompts.

Cada capa del prompt (services/prompts.py) tiene versiones numeradas en `prompt_plantilla`; solo
una por clave está activa, y es la que se usa desde la consulta siguiente. Las versiones no se
editan ni se borran: cada `sugerencia_ia` guarda qué versiones usó."""
from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..db import consultar, consultar_uno, transaccion
from ..permisos import requiere_rol
from ..services.cuadros import CUADROS
from ..services.instrumentos import NOMBRES as NOMBRES_INSTRUMENTO
from ..services.prompts import SECCIONES
from . import bp

MAX_TEXTO = 60000
MAX_NOTA = 255

# Las claves que lee services/prompts.py, en el orden en que se arman: (clave, nombre, grupo).
CLAVES = (
    ("sistema_base", "Base del sistema", "Comunes"),
    ("marco_marista", "Marco marista", "Comunes"),
    ("contexto_EMTP", "Contexto EMTP", "Comunes"),
    ("contexto_FG", "Contexto Formación General", "Comunes"),
    *((f"seccion_{letra}", f"Sección {letra} · {titulo}", "Por sección")
      for letra, titulo in CUADROS if letra in SECCIONES),
    ("seccion_V", "Sección V · Eventos de aprendizaje (formato EPA)", "Por sección"),
    ("accion_ideas", "Acción «Dame ideas»", "Acciones"),
    ("accion_revisar", "Acción «Revisa lo que escribí»", "Acciones"),
    ("revision_alineacion", "Revisión de alineación", "Acciones"),
    ("instrumento_base", "Instrumentos: reglas comunes", "Instrumentos de evaluación"),
    *((f"instrumento_{tipo}", f"Instrumento: {nombre}", "Instrumentos de evaluación")
      for tipo, nombre in NOMBRES_INSTRUMENTO.items()),
    ("extraccion_EMTP", "Extracción de programas EMTP", "Extracción"),
    ("extraccion_FG", "Extracción de programas FG", "Extracción"),
)
NOMBRES = {clave: nombre for clave, nombre, _ in CLAVES}
GRUPOS = tuple(dict.fromkeys(grupo for _, _, grupo in CLAVES))


def _clave_o_404(clave):
    if clave not in NOMBRES:
        abort(404)
    return clave


def resumen():
    """Una fila por clave conocida: versión activa, cuántas hay y cuándo se creó la última."""
    filas = {f["clave"]: f for f in consultar(
        "SELECT clave, COUNT(*) AS versiones, MAX(CASE WHEN activa THEN version END) AS activa, "
        "MAX(creado_en) AS ultima FROM prompt_plantilla GROUP BY clave")}
    return [{"clave": clave, "nombre": nombre, "grupo": grupo, **filas.get(clave, {"versiones": 0})}
            for clave, nombre, grupo in CLAVES]


def versiones(clave):
    return consultar(
        "SELECT p.id, p.version, p.texto, p.activa, p.nota, p.creado_en, u.nombre AS autor "
        "FROM prompt_plantilla p LEFT JOIN usuario u ON u.id = p.creado_por "
        "WHERE p.clave = %s ORDER BY p.version DESC", (clave,))


def crear(clave, texto, nota, activar, usuario_id):
    """Agrega la versión siguiente; si `activar`, queda como la única activa. Devuelve su número."""
    with transaccion() as cur:
        # Bloquea las versiones de la clave para que dos admins no tomen el mismo número.
        cur.execute("SELECT COALESCE(MAX(version), 0) + 1 AS siguiente FROM prompt_plantilla "
                    "WHERE clave = %s FOR UPDATE", (clave,))
        version = cur.fetchone()["siguiente"]
        if activar:
            cur.execute("UPDATE prompt_plantilla SET activa = FALSE WHERE clave = %s", (clave,))
        cur.execute("INSERT INTO prompt_plantilla (clave, version, texto, activa, nota, creado_por) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (clave, version, texto, bool(activar), nota or None, usuario_id))
    return version


def activar(prompt_id):
    """Deja activa esa versión y desactiva las demás de su clave. Devuelve (clave, versión) o None."""
    with transaccion() as cur:
        cur.execute("SELECT clave, version FROM prompt_plantilla WHERE id = %s FOR UPDATE", (prompt_id,))
        fila = cur.fetchone()
        if fila is None:
            return None
        cur.execute("UPDATE prompt_plantilla SET activa = (id = %s) WHERE clave = %s",
                    (prompt_id, fila["clave"]))
    return fila["clave"], fila["version"]


# --- Vistas --------------------------------------------------------------------------

@bp.get("/prompts")
@requiere_rol("admin")
def prompts():
    return render_template("admin/prompts.html", claves=resumen(), grupos=GRUPOS)


@bp.get("/prompts/<clave>")
@requiere_rol("admin")
def prompt_versiones(clave):
    clave = _clave_o_404(clave)
    return render_template("admin/prompt_versiones.html", clave=clave, nombre=NOMBRES[clave],
                           versiones=versiones(clave))


def _render_nueva(clave, form, errores=(), codigo=200):
    return render_template("admin/prompt_nueva.html", clave=clave, nombre=NOMBRES[clave], form=form,
                           errores=errores, max_nota=MAX_NOTA), codigo


@bp.get("/prompts/<clave>/nueva")
@requiere_rol("admin")
def nueva_version_prompt(clave):
    clave = _clave_o_404(clave)
    base = consultar_uno("SELECT version, texto FROM prompt_plantilla WHERE clave = %s "
                         "ORDER BY activa DESC, version DESC LIMIT 1", (clave,))
    return _render_nueva(clave, {"texto": base["texto"] if base else "", "nota": "", "activar": True,
                                 "desde": base["version"] if base else None})


@bp.post("/prompts/<clave>/nueva")
@requiere_rol("admin")
def crear_version_prompt(clave):
    clave = _clave_o_404(clave)
    form = {"texto": (request.form.get("texto") or "").replace("\r\n", "\n").strip(),
            "nota": (request.form.get("nota") or "").strip(),
            "activar": bool(request.form.get("activar"))}
    errores = []
    if not form["texto"]:
        errores.append("Escribe el texto del prompt.")
    elif len(form["texto"]) > MAX_TEXTO:
        errores.append(f"El texto es demasiado largo (máximo {MAX_TEXTO:,} caracteres).".replace(",", "."))
    if len(form["nota"]) > MAX_NOTA:
        errores.append(f"La nota puede tener hasta {MAX_NOTA} caracteres.")
    if errores:
        return _render_nueva(clave, form, errores, 422)
    version = crear(clave, form["texto"], form["nota"], form["activar"], current_user.id)
    flash(f"Versión {version} de {clave} creada" + (" y activada." if form["activar"] else
          ". Sigue activa la anterior: actívala cuando quieras."), "success")
    return redirect(url_for("admin.prompt_versiones", clave=clave))


@bp.post("/prompts/<int:prompt_id>/activar")
@requiere_rol("admin")
def activar_prompt(prompt_id):
    resultado = activar(prompt_id)
    if resultado is None:
        abort(404)
    clave, version = resultado
    flash(f"Versión {version} de {clave} activada. Se usa desde la próxima consulta.", "success")
    return redirect(url_for("admin.prompt_versiones", clave=clave))
