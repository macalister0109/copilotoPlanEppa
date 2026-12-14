"""EPPA (T21): se crea solo desde un plan anual del profesor (sección A).

Quien crea la EPPA queda como responsable en `eppa_docente`; "mis EPPA" incluye además
las EPPA donde el usuario es codocente o PIE. Para quien no es docente de la EPPA se
responde 404 (no revela qué ids existen).
"""
from ..admin.modelo_catalogos import entero
from ..db import consultar, consultar_uno, transaccion
from ..planes import modelo as planes

PERIODOS = (1, 2, 3, 4)
ROLES = {"responsable": "Responsable", "codocente": "Codocente", "pie": "PIE"}


def cursos_del_plan(plan_id):
    return consultar("SELECT c.id, c.nivel, c.letra FROM plan_anual_curso pc "
                     "JOIN curso c ON c.id = pc.curso_id WHERE pc.plan_anual_id = %s "
                     "ORDER BY c.nivel, c.letra", (plan_id,))


def oa_por_periodo(plan_id):
    """{periodo: cantidad de filas OA/AE del plan en ese período}."""
    filas = consultar("SELECT periodo, COUNT(*) AS n FROM plan_anual_oa WHERE plan_anual_id = %s "
                      "GROUP BY periodo", (plan_id,))
    return {f["periodo"]: f["n"] for f in filas}


def siguiente_numero(plan_id):
    fila = consultar_uno("SELECT MAX(numero) AS n FROM eppa WHERE plan_anual_id = %s", (plan_id,))
    return (fila["n"] or 0) + 1


def validar_nueva(form, plan):
    periodo = entero(form.get("periodo"), 1, 4)
    texto_numero = (form.get("numero") or "").strip()
    numero = entero(texto_numero, 1, 99) if texto_numero else None
    del_plan = {c["id"]: c for c in cursos_del_plan(plan["id"])}
    elegidos = {entero(v, 1, 2**31) for v in form.getlist("cursos")}
    cursos = sorted(c for c in elegidos if c)
    datos = {"periodo": periodo, "numero": numero if numero else texto_numero, "cursos": cursos}
    errores = []
    if periodo is None:
        errores.append("Elige el período (1 a 4).")
    if texto_numero and numero is None:
        errores.append("Revisa el número de la EPPA: debe ser un entero entre 1 y 99.")
    if not elegidos:
        errores.append("Elige al menos un curso.")
    elif None in elegidos or not set(cursos) <= set(del_plan):
        errores.append("Elige solo cursos de tu plan anual.")
    elif len({del_plan[c]["nivel"] for c in cursos}) > 1:
        errores.append("Los cursos de una EPPA deben ser del mismo nivel.")
    if numero and not errores and consultar_uno(
        "SELECT id FROM eppa WHERE plan_anual_id = %s AND numero = %s", (plan["id"], numero)
    ):
        errores.append(f"Ya tienes la EPPA {numero:02d} en este plan: usa otro número.")
    return datos, errores


def crear(datos, plan, profesor_id):
    with transaccion() as cur:
        cur.execute(
            "INSERT INTO eppa (responsable_id, asignatura_modulo_id, plan_anual_id, anio, periodo, "
            "numero, actualizado_por) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (profesor_id, plan["asignatura_modulo_id"], plan["id"], plan["anio"],
             datos["periodo"], datos["numero"] or None, profesor_id))
        eppa_id = cur.lastrowid
        cur.execute("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) "
                    "VALUES (%s, %s, 'responsable')", (eppa_id, profesor_id))
        for curso_id in datos["cursos"]:
            cur.execute("INSERT INTO eppa_curso (eppa_id, curso_id) VALUES (%s, %s)",
                        (eppa_id, curso_id))
    return eppa_id


def cursos_texto(eppa_id):
    filas = consultar("SELECT c.nivel, c.letra FROM eppa_curso ec JOIN curso c ON c.id = ec.curso_id "
                      "WHERE ec.eppa_id = %s ORDER BY c.nivel, c.letra", (eppa_id,))
    return ", ".join(f"{c['nivel']}° {c['letra']}" for c in filas)


_COLUMNAS = ("SELECT e.id, e.anio, e.periodo, e.numero, e.estado, e.seccion_actual, e.titulo, "
             "e.plan_anual_id, e.responsable_id, d.rol_eppa, a.nombre AS asignatura, a.tipo "
             "FROM eppa e JOIN eppa_docente d ON d.eppa_id = e.id AND d.usuario_id = %s "
             "JOIN asignatura_modulo a ON a.id = e.asignatura_modulo_id ")


def obtener(eppa_id, usuario_id):
    """La EPPA completa, solo si el usuario es uno de sus docentes (si no, None → 404)."""
    eppa = consultar_uno(
        "SELECT e.*, d.rol_eppa, a.nombre AS asignatura, a.tipo, a.nota_alcance AS nota_alcance_asignatura "
        "FROM eppa e "
        "JOIN eppa_docente d ON d.eppa_id = e.id AND d.usuario_id = %s "
        "JOIN asignatura_modulo a ON a.id = e.asignatura_modulo_id WHERE e.id = %s",
        (usuario_id, eppa_id))
    if eppa:
        eppa["cursos"] = cursos_texto(eppa_id)
    return eppa


def listar(usuario_id):
    eppas = consultar(_COLUMNAS + "ORDER BY e.anio DESC, a.nombre, e.periodo, e.numero",
                      (usuario_id,))
    for e in eppas:
        e["cursos"] = cursos_texto(e["id"])
    return eppas


def docentes(eppa_id):
    return consultar("SELECT u.nombre, d.rol_eppa FROM eppa_docente d "
                     "JOIN usuario u ON u.id = d.usuario_id WHERE d.eppa_id = %s "
                     "ORDER BY d.rol_eppa = 'responsable' DESC, u.nombre", (eppa_id,))


def plan_del_profesor(plan_id, profesor_id):
    return planes.obtener(plan_id, profesor_id)


def planes_del_profesor(profesor_id):
    return planes.listar(profesor_id)


def version(eppa_id):
    return consultar_uno("SELECT version_edicion FROM eppa WHERE id = %s", (eppa_id,))["version_edicion"]


def nombre_responsable(eppa_id):
    return consultar_uno("SELECT u.nombre FROM eppa e JOIN usuario u ON u.id = e.responsable_id "
                         "WHERE e.id = %s", (eppa_id,))["nombre"]
