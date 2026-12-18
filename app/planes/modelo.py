"""Plan anual (T20): un plan por profesor, asignatura y año, con OA/AE en los períodos 1–4.

El plan guarda el `programa_id` vigente al crearlo: si después cambia la versión vigente,
el plan sigue mostrando los OA de su programa (no se mezclan versiones, spec 10).
"""
import re
from datetime import date

from ..admin.modelo_catalogos import entero
from .. import tutorias as tutorias_m
from ..db import consultar, consultar_uno, transaccion
from ..programas.vigencia import objetivos_disponibles, programa_vigente

PERIODOS = (1, 2, 3, 4)
SIN_ESPECIALIDAD = "Aún no tienes una especialidad asignada: pídesela al administrador."
_CASILLA = re.compile(r"^p-([1-4])-(\d+)-(\d+)$")


def asignaturas_disponibles(filtro=None, tutorias=()):
    """Asignaturas activas con un programa vigente que tenga tramos aprobados.

    `filtro` (P04, ver app.especialidades): None = todas; si no, solo las de sus especialidades.
    Orientación (U03) no sale por especialidad: solo por `tutorias` (cursos que tutora ese año)
    del mismo nivel.
    """
    filas = consultar(
        "SELECT DISTINCT a.id, a.nombre, a.nivel, a.tipo, a.especialidad_id, a.orientacion "
        "FROM asignatura_modulo a "
        "JOIN programa_tramo t ON t.asignatura_modulo_id = a.id AND t.estado = 'aprobado' "
        "JOIN programa p ON p.id = t.programa_id AND p.vigente "
        "WHERE a.activo ORDER BY a.nombre"
    )
    if filtro is None:
        return filas
    return [a for a in filas
            if (a["orientacion"] and _cursos_de_orientacion(a, tutorias))
            or (not a["orientacion"] and a["especialidad_id"] in filtro.especialidades)]


def sin_programa(filtro=None):
    """W08: asignaturas activas de sus especialidades sin un programa vigente con tramos aprobados (no se pueden
    elegir: quedarían sin OA). Orientación queda fuera: va por tutoría. `filtro` None = todas (el admin)."""
    filas = consultar(
        "SELECT a.id, a.nombre, a.nivel, a.especialidad_id FROM asignatura_modulo a "
        "WHERE a.activo AND NOT a.orientacion AND NOT EXISTS ("
        "  SELECT 1 FROM programa_tramo t JOIN programa p ON p.id = t.programa_id AND p.vigente "
        "  WHERE t.asignatura_modulo_id = a.id AND t.estado = 'aprobado') "
        "ORDER BY a.nombre, a.nivel")
    if filtro is None:
        return filas
    return [a for a in filas if a["especialidad_id"] in filtro.especialidades]


def _cursos_de_orientacion(asignatura, tutorias):
    return [c for c in tutorias if tutorias_m.nivel_coincide(asignatura["nivel"], c["nivel"])]


def cursos_del_anio(anio, filtro=None, tutorias=()):
    """Cursos del año. Con filtro: los de sus especialidades (todos si tiene Formación General),
    más los que tutora."""
    filas = consultar("SELECT id, nivel, letra, especialidad_id FROM curso WHERE anio = %s "
                      "ORDER BY nivel, letra", (anio,))
    if filtro is None or filtro.todos_los_cursos:
        return filas
    tutorados = {c["id"] for c in tutorias}
    return [c for c in filas if c["especialidad_id"] in filtro.especialidades or c["id"] in tutorados]


def anio_por_defecto():
    return date.today().year


def validar_nuevo(form, profesor_id, filtro=None, tutorias_de=lambda anio: ()):
    """`tutorias_de(anio)` → cursos que el profesor tutora ese año (U03)."""
    anio = entero(form.get("anio"), 2000, 2100)
    asignatura_id = entero(form.get("asignatura_modulo_id"), 1, 2**31)
    cursos = sorted({c for c in (entero(v, 1, 2**31) for v in form.getlist("cursos")) if c})
    datos = {"anio": anio or form.get("anio", ""), "asignatura_modulo_id": asignatura_id,
             "cursos": cursos}
    errores = []
    if anio is None:
        errores.append("Revisa el año del plan.")
    tutorias = tutorias_de(anio) if anio is not None else ()
    permitidas = {a["id"]: a for a in asignaturas_disponibles(filtro, tutorias)}
    if filtro is not None and not filtro.especialidades and not tutorias:
        errores.append(SIN_ESPECIALIDAD)
    elif asignatura_id not in permitidas:
        if asignatura_id in {a["id"] for a in asignaturas_disponibles()}:
            errores.append("Esa asignatura no es de tus especialidades.")
        else:
            errores.append("Esa asignatura no tiene un programa vigente con OA aprobados: "
                           "pídele al administrador que lo cargue.")
    if not cursos:
        errores.append("Elige al menos un curso.")
    elif anio is not None:
        validos = {c["id"] for c in cursos_del_anio(anio, filtro, tutorias)}
        asignatura = permitidas.get(asignatura_id)
        if not set(cursos) <= validos:
            errores.append(f"Elige solo cursos de {anio} que aparecen en la lista.")
        elif filtro is not None and asignatura and asignatura["orientacion"] and \
                not set(cursos) <= {c["id"] for c in _cursos_de_orientacion(asignatura, tutorias)}:
            errores.append("Orientación solo se planifica para el curso del que eres tutor.")
    if not errores and consultar_uno(
        "SELECT id FROM plan_anual WHERE profesor_id = %s AND asignatura_modulo_id = %s "
        "AND anio = %s", (profesor_id, asignatura_id, anio)
    ):
        errores.append("Ya tienes un plan para esa asignatura en ese año: ábrelo desde Mis planes.")
    return datos, errores


def crear(datos, profesor_id):
    with transaccion() as cur:
        cur.execute(
            "INSERT INTO plan_anual (profesor_id, asignatura_modulo_id, programa_id, anio) "
            "VALUES (%s, %s, %s, %s)",
            (profesor_id, datos["asignatura_modulo_id"],
             programa_vigente(datos["asignatura_modulo_id"]), datos["anio"]))
        plan_id = cur.lastrowid
        for curso_id in datos["cursos"]:
            cur.execute("INSERT INTO plan_anual_curso (plan_anual_id, curso_id) VALUES (%s, %s)",
                        (plan_id, curso_id))
    return plan_id


def obtener(plan_id, profesor_id):
    """El plan, solo si es de este profesor (si no, None → 404)."""
    return consultar_uno(
        "SELECT pa.*, a.nombre AS asignatura, a.tipo, a.nivel, p.titulo AS programa "
        "FROM plan_anual pa JOIN asignatura_modulo a ON a.id = pa.asignatura_modulo_id "
        "JOIN programa p ON p.id = pa.programa_id "
        "WHERE pa.id = %s AND pa.profesor_id = %s", (plan_id, profesor_id))


def cursos_texto(plan_id):
    filas = consultar("SELECT c.nivel, c.letra FROM plan_anual_curso pc "
                      "JOIN curso c ON c.id = pc.curso_id WHERE pc.plan_anual_id = %s "
                      "ORDER BY c.nivel, c.letra", (plan_id,))
    return ", ".join(f"{c['nivel']}° {c['letra']}" for c in filas)


def listar(profesor_id):
    planes = consultar(
        "SELECT pa.id, pa.anio, a.nombre AS asignatura, a.nivel AS nivel_asignatura, "
        "(SELECT COUNT(*) FROM plan_anual_oa po WHERE po.plan_anual_id = pa.id) AS asignaciones "
        "FROM plan_anual pa JOIN asignatura_modulo a ON a.id = pa.asignatura_modulo_id "
        "WHERE pa.profesor_id = %s ORDER BY pa.anio DESC, a.nombre", (profesor_id,))
    for p in planes:
        p["cursos"] = cursos_texto(p["id"])
        p["niveles"] = niveles(p["id"], p["nivel_asignatura"])
    return planes


# --- Plan anual en Word (W06b) ----------------------------------------------------------------------

def niveles(plan_id, nivel_asignatura):
    """Niveles (3, 4…) del plan: los de su asignatura («3° medio», «3° y 4° medio») que tienen cursos en el plan.
    Sin cursos de esos niveles, los de la asignatura; si la asignatura no dice nivel, los de sus cursos."""
    de_asignatura = {int(n) for n in re.findall(r"([1-4])\s*°", nivel_asignatura or "")}
    de_cursos = {c["nivel"] for c in consultar(
        "SELECT DISTINCT c.nivel FROM plan_anual_curso pc JOIN curso c ON c.id = pc.curso_id "
        "WHERE pc.plan_anual_id = %s", (plan_id,))}
    return sorted((de_asignatura & de_cursos) or de_asignatura or de_cursos)


def grupos_word(planes):
    """[(año, nivel)] con planes, del más nuevo al más antiguo: un Word por cada uno (W06)."""
    return sorted({(p["anio"], n) for p in planes for n in p["niveles"]}, key=lambda g: (-g[0], g[1]))


def para_word(profesor_id, anio, nivel):
    """Los planes del profesor de ese año y nivel, con su grilla y lo marcado, en el orden de «Mis planes»."""
    planes = []
    for p in listar(profesor_id):
        if p["anio"] == anio and nivel in p["niveles"]:
            plan = obtener(p["id"], profesor_id)
            planes.append({**plan, "grilla": filas(plan), "marcadas": asignaciones(plan["id"])})
    return planes


def filas(plan):
    """Filas de la grilla: [{'oa': {...}, 'aes': [...]}]. Sin AE, la fila es el propio OA."""
    oas = objetivos_disponibles(plan["asignatura_modulo_id"], programa_id=plan["programa_id"])
    aes = consultar(
        "SELECT ae.id, ae.objetivo_id, ae.codigo, ae.texto FROM aprendizaje_esperado ae "
        "JOIN objetivo o ON o.id = ae.objetivo_id JOIN programa_tramo t ON t.id = o.tramo_id "
        "WHERE t.programa_id = %s AND t.estado = 'aprobado' AND o.asignatura_modulo_id = %s "
        "ORDER BY ae.orden, ae.id", (plan["programa_id"], plan["asignatura_modulo_id"]))
    por_oa = {}
    for ae in aes:
        por_oa.setdefault(ae["objetivo_id"], []).append(ae)
    return [{"oa": oa, "aes": por_oa.get(oa["id"], [])} for oa in oas]


def casillas_validas(grilla):
    """(objetivo_id, ae_id o 0) que se pueden asignar en este plan."""
    validas = set()
    for fila in grilla:
        if fila["aes"]:
            validas |= {(fila["oa"]["id"], ae["id"]) for ae in fila["aes"]}
        else:
            validas.add((fila["oa"]["id"], 0))
    return validas


def asignaciones(plan_id):
    return {(f["periodo"], f["objetivo_id"], f["aprendizaje_esperado_id"] or 0) for f in consultar(
        "SELECT periodo, objetivo_id, aprendizaje_esperado_id FROM plan_anual_oa "
        "WHERE plan_anual_id = %s", (plan_id,))}


def leer_casillas(form, validas):
    """{(periodo, oa, ae)} marcadas. ValueError si alguna no corresponde a este plan."""
    marcadas = set()
    for clave in form:
        if not clave.startswith("p-"):
            continue
        m = _CASILLA.match(clave)
        if not m:
            raise ValueError(clave)
        periodo, oa, ae = (int(x) for x in m.groups())
        if (oa, ae) not in validas:
            raise ValueError(clave)
        marcadas.add((periodo, oa, ae))
    return marcadas


def guardar(plan_id, marcadas):
    """Reemplaza las asignaciones del plan (una transacción)."""
    with transaccion() as cur:
        cur.execute("DELETE FROM plan_anual_oa WHERE plan_anual_id = %s", (plan_id,))
        for periodo, oa, ae in sorted(marcadas):
            cur.execute(
                "INSERT INTO plan_anual_oa (plan_anual_id, periodo, objetivo_id, aprendizaje_esperado_id) "
                "VALUES (%s, %s, %s, %s)", (plan_id, periodo, oa, ae or None))
