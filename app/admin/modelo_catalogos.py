"""Catálogos: especialidades, asignaturas/módulos y cursos.

Cada `validar_*` devuelve (datos_limpios, errores) para re-mostrar el formulario.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from ..db import consultar, consultar_uno, ejecutar

TIPOS = ("EMTP", "FG")
NIVELES_ASIGNATURA = ("1° medio", "2° medio", "3° medio", "4° medio", "3° y 4° medio")
NIVELES_CURSO = (1, 2, 3, 4)
_LETRA = re.compile(r"^[A-Z]{1,3}$")


def entero(valor, minimo, maximo):
    """Entero en [minimo, maximo] o None si no es válido."""
    try:
        n = int((valor or "").strip())
    except ValueError:
        return None
    return n if minimo <= n <= maximo else None


def _id_opcional(valor):
    try:
        return int(valor or 0) or None
    except ValueError:
        return None


# --- Especialidades ------------------------------------------------------------

def listar_especialidades(solo_activas=False):
    if solo_activas:
        return consultar("SELECT id, nombre, activo FROM especialidad WHERE activo ORDER BY nombre")
    return consultar("SELECT id, nombre, activo FROM especialidad ORDER BY activo DESC, nombre")


def obtener_especialidad(especialidad_id):
    return consultar_uno(
        "SELECT id, nombre, activo FROM especialidad WHERE id = %s", (especialidad_id,)
    )


def validar_especialidad(form, especialidad_id=None):
    nombre = " ".join((form.get("nombre") or "").split())
    errores = []
    if not nombre:
        errores.append("Escribe el nombre de la especialidad.")
    elif len(nombre) > 120:
        errores.append("El nombre puede tener hasta 120 caracteres.")
    else:
        # La colación de la BD no distingue mayúsculas: "programación" = "Programación".
        fila = consultar_uno("SELECT id FROM especialidad WHERE nombre = %s", (nombre,))
        if fila and fila["id"] != especialidad_id:
            errores.append("Esa especialidad ya existe.")
    return {"nombre": nombre, "activo": bool(form.get("activo"))}, errores


def crear_especialidad(datos):
    return ejecutar("INSERT INTO especialidad (nombre) VALUES (%s)", (datos["nombre"],))


def actualizar_especialidad(especialidad_id, datos):
    ejecutar(
        "UPDATE especialidad SET nombre = %s, activo = %s WHERE id = %s",
        (datos["nombre"], datos["activo"], especialidad_id),
    )


# --- Asignaturas / módulos -------------------------------------------------------

def listar_asignaturas():
    return consultar(
        "SELECT a.id, a.nombre, a.tipo, a.nivel, a.horas_anuales, a.nota_alcance, a.activo, a.orientacion, "
        "a.horas_fase1, a.horas_fase2, a.horas_fase3, a.horas_fase4, "
        "e.nombre AS especialidad FROM asignatura_modulo a "
        "JOIN especialidad e ON e.id = a.especialidad_id "
        "ORDER BY a.activo DESC, e.nombre, a.nivel, a.nombre"
    )


def obtener_asignatura(asignatura_id):
    return consultar_uno(
        "SELECT id, especialidad_id, nombre, tipo, nivel, horas_anuales, nota_alcance, activo, orientacion, "
        "horas_fase1, horas_fase2, horas_fase3, horas_fase4 FROM asignatura_modulo WHERE id = %s",
        (asignatura_id,),
    )


def validar_asignatura(form, asignatura_id=None):
    errores = []
    nombre = " ".join((form.get("nombre") or "").split())
    tipo = form.get("tipo") or ""
    nivel = form.get("nivel") or ""
    especialidad_id = _id_opcional(form.get("especialidad_id"))
    horas_txt = (form.get("horas_anuales") or "").strip()
    horas = entero(horas_txt, 1, 2000) if horas_txt else None
    nota = (form.get("nota_alcance") or "").strip() or None
    fases = {f"horas_fase{n}": (form.get(f"horas_fase{n}") or "").strip() for n in FASES}
    horas_fase = {campo: _horas_fase(texto) for campo, texto in fases.items()}

    if not nombre:
        errores.append("Escribe el nombre de la asignatura o módulo.")
    elif len(nombre) > 150:
        errores.append("El nombre puede tener hasta 150 caracteres.")
    if tipo not in TIPOS:
        errores.append("Elige el tipo: EMTP o FG.")
    if nivel not in NIVELES_ASIGNATURA:
        errores.append("Elige un nivel válido.")
    if horas_txt and horas is None:
        errores.append("Las horas anuales deben ser un número entre 1 y 2000.")
    for n in FASES:
        if fases[f"horas_fase{n}"] and horas_fase[f"horas_fase{n}"] is None:
            errores.append(f"Las horas de la fase {n} deben ser un número mayor que 0 y menor que "
                           f"{HORAS_FASE_MAX} (puede tener decimales, p. ej. 44,57).")
    if not especialidad_id or not obtener_especialidad(especialidad_id):
        errores.append("Elige una especialidad válida.")
    elif nombre and nivel in NIVELES_ASIGNATURA:
        fila = consultar_uno(
            "SELECT id FROM asignatura_modulo WHERE especialidad_id = %s AND nombre = %s AND nivel = %s",
            (especialidad_id, nombre, nivel),
        )
        if fila and fila["id"] != asignatura_id:
            errores.append("Esa asignatura ya existe en esa especialidad y nivel.")

    datos = {"nombre": nombre, "tipo": tipo, "nivel": nivel, "especialidad_id": especialidad_id,
             "horas_anuales": horas, "nota_alcance": nota, "activo": bool(form.get("activo")),
             "orientacion": bool(form.get("orientacion")), **horas_fase}
    return datos, errores


FASES = (1, 2, 3, 4)
HORAS_FASE_MAX = 1000


def _horas_fase(texto):
    """«44,57» o «44.57» → Decimal; vacío, texto, 0, negativas o demasiadas → None."""
    try:
        valor = Decimal(texto.replace(",", "."))
    except (InvalidOperation, AttributeError):
        return None
    return valor.quantize(Decimal("0.01")) if valor.is_finite() and 0 < valor < HORAS_FASE_MAX else None


def crear_asignatura(datos):
    return ejecutar(
        "INSERT INTO asignatura_modulo (especialidad_id, nombre, tipo, nivel, horas_anuales, nota_alcance, "
        "orientacion, horas_fase1, horas_fase2, horas_fase3, horas_fase4) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (datos["especialidad_id"], datos["nombre"], datos["tipo"], datos["nivel"],
         datos["horas_anuales"], datos["nota_alcance"], datos["orientacion"],
         *(datos[f"horas_fase{n}"] for n in FASES)),
    )


def actualizar_asignatura(asignatura_id, datos):
    ejecutar(
        "UPDATE asignatura_modulo SET especialidad_id = %s, nombre = %s, tipo = %s, nivel = %s, "
        "horas_anuales = %s, nota_alcance = %s, activo = %s, orientacion = %s, horas_fase1 = %s, "
        "horas_fase2 = %s, horas_fase3 = %s, horas_fase4 = %s WHERE id = %s",
        (datos["especialidad_id"], datos["nombre"], datos["tipo"], datos["nivel"],
         datos["horas_anuales"], datos["nota_alcance"], datos["activo"], datos["orientacion"],
         *(datos[f"horas_fase{n}"] for n in FASES), asignatura_id),
    )


# --- Cursos ----------------------------------------------------------------------

def anio_actual():
    return date.today().year


def listar_cursos(anio):
    return consultar(
        "SELECT c.id, c.anio, c.nivel, c.letra, e.nombre AS especialidad, t.nombre AS tutor, "
        "EXISTS(SELECT 1 FROM plan_anual_curso p WHERE p.curso_id = c.id) "
        "OR EXISTS(SELECT 1 FROM eppa_curso ec WHERE ec.curso_id = c.id) AS en_uso "
        "FROM curso c LEFT JOIN especialidad e ON e.id = c.especialidad_id "
        "LEFT JOIN usuario t ON t.id = c.tutor_id "
        "WHERE c.anio = %s ORDER BY c.nivel, c.letra",
        (anio,),
    )


def validar_curso(form):
    errores = []
    anio = entero(form.get("anio"), 2020, 2100)
    nivel = entero(form.get("nivel"), 1, 4)
    letra = (form.get("letra") or "").strip().upper()
    especialidad_id = _id_opcional(form.get("especialidad_id"))

    if anio is None:
        errores.append("Escribe un año entre 2020 y 2100.")
    if nivel is None:
        errores.append("Elige un nivel de 1° a 4° medio.")
    if not _LETRA.match(letra):
        errores.append("La letra del curso debe tener de 1 a 3 letras (ej. F).")
    if especialidad_id and not obtener_especialidad(especialidad_id):
        errores.append("Elige una especialidad válida o deja el curso sin especialidad.")
    if not errores and consultar_uno(
        "SELECT id FROM curso WHERE anio = %s AND nivel = %s AND letra = %s", (anio, nivel, letra)
    ):
        errores.append(f"El curso {nivel}° {letra} de {anio} ya existe.")

    datos = {"anio": anio, "nivel": nivel, "letra": letra, "especialidad_id": especialidad_id}
    return datos, errores


def crear_curso(datos):
    return ejecutar(
        "INSERT INTO curso (anio, nivel, letra, especialidad_id) VALUES (%s, %s, %s, %s)",
        (datos["anio"], datos["nivel"], datos["letra"], datos["especialidad_id"]),
    )


def obtener_curso(curso_id):
    return consultar_uno(
        "SELECT c.id, c.anio, "
        "EXISTS(SELECT 1 FROM plan_anual_curso p WHERE p.curso_id = c.id) "
        "OR EXISTS(SELECT 1 FROM eppa_curso ec WHERE ec.curso_id = c.id) AS en_uso "
        "FROM curso c WHERE c.id = %s",
        (curso_id,),
    )


def borrar_curso(curso_id):
    ejecutar("DELETE FROM curso WHERE id = %s", (curso_id,))
