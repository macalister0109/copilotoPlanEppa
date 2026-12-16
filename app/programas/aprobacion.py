"""Aprobación y reapertura de un tramo (T18b).

Aprobar copia el JSON revisado a las tablas definitivas (objetivo → aprendizaje_esperado →
criterio_evaluacion en EMTP; objetivo → indicador en FG; actividad_sugerida en ambos) en
UNA transacción. En EMTP además completa los 12 OA genéricos A–L (ver `genericos`). Desde ahí lo usan los planes anuales y las EPPA.

Reabrir borra esas filas y devuelve el tramo a `extraido`, solo si ningún plan ni EPPA usa
sus objetivos. Si están en uso, no se toca: se debe subir una nueva versión del programa.
"""
from ..db import consultar_uno, transaccion
from . import genericos

LARGO_TITULO = 200  # actividad_sugerida.titulo


class NoSePuede(Exception):
    """La operación no aplica al estado actual del tramo (mensaje apto para el admin)."""


def _insertar_objetivo(cur, tramo, o, orden, unidad):
    cur.execute(
        "INSERT INTO objetivo (tramo_id, asignatura_modulo_id, codigo, tipo, texto, unidad, orden) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (tramo["id"], tramo["asignatura_modulo_id"], o["codigo"], o["tipo"], o["texto"],
         unidad, orden))
    return cur.lastrowid


def _insertar_ae(cur, objetivo_id, ae, orden):
    cur.execute(
        "INSERT INTO aprendizaje_esperado (objetivo_id, codigo, texto, orden) "
        "VALUES (%s, %s, %s, %s)", (objetivo_id, ae["codigo"], ae["texto"], orden))
    return cur.lastrowid


def _insertar_criterio(cur, ae_id, criterio):
    cur.execute(
        "INSERT INTO criterio_evaluacion (aprendizaje_esperado_id, codigo, texto) "
        "VALUES (%s, %s, %s)", (ae_id, criterio.get("codigo"), criterio["texto"]))


def _insertar_indicador(cur, objetivo_id, texto):
    cur.execute("INSERT INTO indicador (objetivo_id, texto) VALUES (%s, %s)",
                (objetivo_id, texto))


def _insertar_actividad(cur, tramo_id, titulo, resumen):
    if len(titulo) > LARGO_TITULO:  # el texto completo queda en el resumen
        titulo, resumen = titulo[:LARGO_TITULO - 1].rstrip() + "…", resumen or titulo
    cur.execute("INSERT INTO actividad_sugerida (tramo_id, titulo, resumen) VALUES (%s, %s, %s)",
                (tramo_id, titulo, resumen))


def aprobar(tramo, datos, usuario_id):
    """Escribe `datos` (ya validados) en las tablas definitivas y marca el tramo aprobado."""
    with transaccion() as cur:
        # Reclama el tramo: si dos personas aprueban a la vez, solo una pasa.
        tomado = cur.execute(
            "UPDATE programa_tramo SET estado = 'aprobado', aprobado_por = %s, aprobado_en = NOW() "
            "WHERE id = %s AND estado = 'extraido'", (usuario_id, tramo["id"]))
        if tomado != 1:
            raise NoSePuede("Este tramo ya está aprobado o cambió mientras lo revisabas.")
        unidad = datos.get("unidad") or None
        for i, o in enumerate(datos["objetivos"]):
            objetivo_id = _insertar_objetivo(cur, tramo, o, i, unidad)
            for j, ae in enumerate(o.get("aprendizajes_esperados", [])):
                ae_id = _insertar_ae(cur, objetivo_id, ae, j)
                for criterio in ae.get("criterios", []):
                    _insertar_criterio(cur, ae_id, criterio)
            for texto in o.get("indicadores", []):
                _insertar_indicador(cur, objetivo_id, texto)
        if tramo["tipo"] == "EMTP":  # los programas solo traen la letra: el texto sale del catálogo
            genericos.completar(cur, tramo)
        for s in datos.get("sugerencias", []):
            _insertar_actividad(cur, tramo["id"], s, None)
        for a in datos.get("actividades_sugeridas", []):
            _insertar_actividad(cur, tramo["id"], a["titulo"], a.get("resumen"))


_EN_USO = (
    "SELECT 1 AS si FROM objetivo o WHERE o.tramo_id = %s AND ("
    "EXISTS (SELECT 1 FROM plan_anual_oa p WHERE p.objetivo_id = o.id) OR "
    "EXISTS (SELECT 1 FROM eppa_oa e WHERE e.objetivo_id = o.id)) LIMIT 1"
)


def en_uso(tramo_id):
    return consultar_uno(_EN_USO, (tramo_id,)) is not None


def reabrir(tramo):
    if tramo["estado"] != "aprobado":
        raise NoSePuede("Este tramo no está aprobado: no hay nada que reabrir.")
    t = tramo["id"]
    with transaccion() as cur:
        # Se revisa el uso dentro de la transacción, con el tramo bloqueado.
        cur.execute("SELECT id FROM programa_tramo WHERE id = %s FOR UPDATE", (t,))
        cur.execute(_EN_USO, (t,))
        if cur.fetchone():
            raise NoSePuede("Este tramo ya se usa en planes anuales o EPPA: no se puede reabrir. "
                            "Para corregirlo, sube una nueva versión del programa.")
        cur.execute("DELETE c FROM criterio_evaluacion c "
                    "JOIN aprendizaje_esperado a ON a.id = c.aprendizaje_esperado_id "
                    "JOIN objetivo o ON o.id = a.objetivo_id WHERE o.tramo_id = %s", (t,))
        cur.execute("DELETE a FROM aprendizaje_esperado a "
                    "JOIN objetivo o ON o.id = a.objetivo_id WHERE o.tramo_id = %s", (t,))
        cur.execute("DELETE i FROM indicador i "
                    "JOIN objetivo o ON o.id = i.objetivo_id WHERE o.tramo_id = %s", (t,))
        cur.execute("DELETE FROM actividad_sugerida WHERE tramo_id = %s", (t,))
        cur.execute("DELETE FROM objetivo WHERE tramo_id = %s", (t,))
        cur.execute("UPDATE programa_tramo SET estado = 'extraido', aprobado_por = NULL, "
                    "aprobado_en = NULL WHERE id = %s AND estado = 'aprobado'", (t,))
