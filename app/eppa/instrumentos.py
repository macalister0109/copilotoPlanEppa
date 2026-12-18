"""Instrumento de cada evaluación de K (I04): datos para la IA, pedido y guardado.

Un instrumento por evaluación (eppa_instrumento.evaluacion_id es UNIQUE). Volver a generarlo reemplaza el
contenido y el tipo, pero conserva la exigencia que eligió el docente. La validación del JSON está en
app/services/instrumentos.py.

W05: cada guardado crea una versión en eppa_instrumento_version (eppa_instrumento tiene la vigente y su número
en version_actual). Restaurar una versión crea otra nueva; nunca se borra ninguna.
"""
import json
import re

from ..db import consultar, consultar_uno, ejecutar, transaccion
from ..services import escala_notas, ia, prompts
from ..services import instrumentos as ins
from . import acuerdo as acu
from . import ayuda_ia
from . import listas
from . import secciones as sec


def evaluacion(eppa_id, evaluacion_id):
    """La evaluación de K con su número y su actividad, solo si es de esa EPPA (si no, None → 404)."""
    evals = listas.filas(listas.LISTAS["k"], eppa_id)
    acts = {a["id"]: (n, a) for n, a in enumerate(listas.filas(listas.LISTAS["j"], eppa_id), 1)}
    for n, e in enumerate(evals, 1):
        if e["id"] == evaluacion_id:
            numero_act, act = acts.get(e["actividad_id"], (None, None))
            return {**e, "numero": n, "actividad_numero": numero_act,
                    "actividad": act["descripcion"] if act else None}
    return None


def obtener(evaluacion_id):
    fila = consultar_uno("SELECT * FROM eppa_instrumento WHERE evaluacion_id = %s", (evaluacion_id,))
    if fila:
        fila["contenido"] = json.loads(fila["contenido"]) if isinstance(fila["contenido"], str) \
            else fila["contenido"]
    return fila


def oas(eppa_id):
    """[(código, texto)] de los OA elegidos en F, en su orden (W03: a qué OA puede apuntar cada ítem)."""
    filas = consultar(
        "SELECT o.codigo, o.texto FROM eppa_oa eo JOIN objetivo o ON o.id = eo.objetivo_id "
        "WHERE eo.eppa_id = %s ORDER BY o.orden, o.id", (eppa_id,))
    return list(dict.fromkeys((f["codigo"], f["texto"]) for f in filas))


def codigos(eppa_id):
    return [c for c, _ in oas(eppa_id)]


def evaluaciones_con_instrumento(eppa_id):
    return {f["evaluacion_id"] for f in consultar(
        "SELECT evaluacion_id FROM eppa_instrumento WHERE eppa_id = %s", (eppa_id,))}


def _lleno(valor):
    return valor is not None and str(valor).strip() not in ("", "[]")


def datos(eppa, ev, tipo):
    """DATOS del prompt: lo escrito en la EPPA (sin líneas vacías) y la evaluación a instrumentar."""
    d = {k: v for k, v in ayuda_ia.datos(eppa, sec.POR_SLUG["k"]).items()
         if _lleno(v) and k != "Sección a trabajar"}
    actividad = f"Actividad {ev['actividad_numero']}: {ev['actividad']}" if ev["actividad"] else "sin actividad"
    d["Evaluación a instrumentar"] = "\n".join([
        f"Evaluación {ev['numero']} de la sección K",
        f"Propósito: {listas.PROPOSITOS.get(ev['proposito'], ev['proposito'])}",
        f"Instrumento elegido en K: {ev['instrumento']}",
        f"Actividad que evalúa: {actividad}",
        f"Qué evalúa: {ev['que_evalua'] or '(sin completar)'}",
        f"Instrumento a crear: {ins.NOMBRES[tipo]}",
    ])
    return d


# J01: lo último que lee la IA de copiar y pegar (después de DATOS). ChatGPT y Gemini tienden a responder con
# texto o tablas si el formato solo aparece antes de los datos.
CIERRE_JSON = """=== FORMATO DE LA RESPUESTA (obligatorio) ===
Responde ÚNICAMENTE con el JSON del formato indicado en las instrucciones, dentro de un solo bloque de código ```json … ```.
- Nada de texto antes ni después del bloque: ni saludos, ni explicaciones, ni títulos.
- No conviertas el instrumento en tablas, listas ni Markdown: todo va dentro del JSON.
- Usa exactamente los nombres de campos del formato, con comillas dobles, sin comentarios ni comas finales.
- Si te pido corregir algo, responde de nuevo el JSON completo."""


def armar_pedido(eppa, ev, tipo, usuario_id, proveedor=None, anexo_manual=""):
    """Pedido de IA para `proveedor` (None: la de la acción). Con Groq el esquema va en la llamada (structured
    outputs); para las de copiar y pegar, la forma del JSON va en el prompt. `anexo_manual` (W05) va en el prompt
    para copiar justo antes del cierre. Lanza prompts.FaltaPlantilla si falta una capa activa."""
    d = datos(eppa, ev, tipo)
    validos = codigos(eppa["id"])
    forma = ins.esquema(tipo, validos or None)  # W03: cada fila dice qué OA de F evalúa (sin OA en F, como antes)
    manual, versiones = prompts.armar("instrumento", tipo=eppa["tipo"], datos=d, instrumento=tipo,
                                      anexo=ins.formato_para_prompt(tipo))
    manual = f"{manual.rstrip()}\n\n{anexo_manual}{CIERRE_JSON}\n"
    if ia.es_automatico(proveedor or ia.proveedor_de("instrumento")):
        texto, _ = prompts.armar("instrumento", tipo=eppa["tipo"], datos=d, instrumento=tipo)
        pedido = ia.armar_pedido("instrumento", texto, esquema=forma, versiones=versiones)
        pedido.estructurado, pedido.prompt_manual = True, manual
    else:
        pedido = ia.armar_pedido("instrumento", manual, esquema=forma, versiones=versiones)
    pedido.validador = lambda datos_ia: ins.validar(tipo, datos_ia, validos, exigir_oa=bool(validos))
    pedido.contexto = {"usuario_id": usuario_id, "eppa_id": eppa["id"], "seccion": "k"}
    pedido.terminos_excluidos = acu.terminos(eppa)
    pedido.textos_oficiales = ayuda_ia.textos_oficiales(d)
    return pedido


def guardar(eppa_id, evaluacion_id, tipo, contenido, usuario_id, origen="pegada", sugerencia_id=None):
    """Crea o reemplaza el instrumento de la evaluación (la exigencia se conserva) y su versión nueva (W05).
    `origen`: ia, pegada o modificacion."""
    with transaccion() as cur:
        cur.execute(
            "INSERT INTO eppa_instrumento (eppa_id, evaluacion_id, tipo, titulo, contenido, actualizado_por) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE tipo = VALUES(tipo), "
            "titulo = VALUES(titulo), contenido = VALUES(contenido), actualizado_por = VALUES(actualizado_por)",
            (eppa_id, evaluacion_id, tipo, contenido["titulo"][:200],
             json.dumps(contenido, ensure_ascii=False), usuario_id))
        return _nueva_version(cur, evaluacion_id, origen, usuario_id, sugerencia_id)


# --- Versiones (W05) -------------------------------------------------------------------------------

ORIGENES = {"ia": "Creada con el copiloto", "pegada": "Respuesta pegada", "modificacion": "Modificación pedida",
            "manual": "Edición a mano", "restaurada": "Restaurada"}
GENERACIONES = ("ia", "pegada")  # reinician la cuenta de modificaciones seguidas
MAX_PETICION = 500  # caracteres de «Pedir una modificación» (como un ajuste de R03)


def _nueva_version(cur, evaluacion_id, origen, usuario_id, sugerencia_id=None):
    """Copia el instrumento vigente como versión nueva (dentro de la transacción) y devuelve su número."""
    cur.execute("SELECT id, tipo, titulo, contenido, exigencia FROM eppa_instrumento WHERE evaluacion_id = %s "
                "FOR UPDATE", (evaluacion_id,))
    i = cur.fetchone()
    cur.execute("SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM eppa_instrumento_version WHERE instrumento_id = %s",
                (i["id"],))
    numero = cur.fetchone()["n"]
    cur.execute("INSERT INTO eppa_instrumento_version (instrumento_id, numero, tipo, titulo, contenido, exigencia, "
                "origen, sugerencia_id, creado_por) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (i["id"], numero, i["tipo"], i["titulo"], i["contenido"], i["exigencia"], origen, sugerencia_id,
                 usuario_id))
    cur.execute("UPDATE eppa_instrumento SET version_actual = %s WHERE id = %s", (numero, i["id"]))
    return numero


def versiones(instrumento_id):
    """Todas las versiones, la más nueva primero, con quién la guardó."""
    filas = consultar("SELECT v.numero, v.origen, v.titulo, v.creado_en, u.nombre AS autor "
                      "FROM eppa_instrumento_version v LEFT JOIN usuario u ON u.id = v.creado_por "
                      "WHERE v.instrumento_id = %s ORDER BY v.numero DESC", (instrumento_id,))
    return [{**f, "nombre_origen": ORIGENES[f["origen"]]} for f in filas]


def version(instrumento_id, numero):
    fila = consultar_uno("SELECT v.*, u.nombre AS autor FROM eppa_instrumento_version v "
                         "LEFT JOIN usuario u ON u.id = v.creado_por "
                         "WHERE v.instrumento_id = %s AND v.numero = %s", (instrumento_id, numero))
    if fila:
        fila["contenido"] = json.loads(fila["contenido"]) if isinstance(fila["contenido"], str) \
            else fila["contenido"]
        fila["nombre_origen"] = ORIGENES[fila["origen"]]
    return fila


def restaurar(evaluacion_id, numero, usuario_id):
    """Vuelve a una versión anterior creando una nueva igual (origen «restaurada»). None si no existe."""
    with transaccion() as cur:
        cur.execute("SELECT v.tipo, v.titulo, v.contenido, v.exigencia FROM eppa_instrumento_version v "
                    "JOIN eppa_instrumento i ON i.id = v.instrumento_id "
                    "WHERE i.evaluacion_id = %s AND v.numero = %s", (evaluacion_id, numero))
        v = cur.fetchone()
        if v is None:
            return None
        cur.execute("UPDATE eppa_instrumento SET tipo = %s, titulo = %s, contenido = %s, exigencia = %s, "
                    "actualizado_por = %s WHERE evaluacion_id = %s",
                    (v["tipo"], v["titulo"], v["contenido"], v["exigencia"], usuario_id, evaluacion_id))
        return _nueva_version(cur, evaluacion_id, "restaurada", usuario_id)


def modificaciones_seguidas(instrumento_id):
    """Modificaciones pedidas desde la última vez que se creó el instrumento (con IA o pegado)."""
    return consultar_uno(
        "SELECT COUNT(*) AS n FROM eppa_instrumento_version WHERE instrumento_id = %s AND origen = 'modificacion' "
        "AND numero > (SELECT COALESCE(MAX(numero), 0) FROM eppa_instrumento_version "
        "WHERE instrumento_id = %s AND origen IN ('ia', 'pegada'))", (instrumento_id, instrumento_id))["n"]


MODIFICACION = """Modifica el instrumento según esta petición del docente: «{peticion}».
Cambia solo lo que pide la petición y conserva todo lo demás igual. Sigue las mismas reglas de las instrucciones
(OA, alcance, puntajes) y responde con el JSON completo del instrumento modificado."""


def armar_modificacion(eppa, ev, instrumento, peticion, usuario_id, numero, proveedor=None):
    """(pedido, conversación) de «Pedir una modificación» (W05): el prompt original, el JSON vigente y la petición.
    Con Groq, el JSON va como la respuesta anterior y la petición como el turno siguiente (igual que «Pide un
    ajuste», R03); para copiar y pegar, los dos van al final del prompt. `numero`: la modificación n.° tantos."""
    vigente = "```json\n" + json.dumps(instrumento["contenido"], ensure_ascii=False, indent=2) + "\n```"
    mensaje = MODIFICACION.format(peticion=peticion)
    anexo = f"=== INSTRUMENTO ACTUAL ===\n{vigente}\n\n=== MODIFICACIÓN PEDIDA ===\n{mensaje}\n\n"
    pedido = armar_pedido(eppa, ev, instrumento["tipo"], usuario_id, proveedor=proveedor, anexo_manual=anexo)
    pedido.versiones["ajuste"] = numero
    return pedido, [{"role": "assistant", "content": vigente}, {"role": "user", "content": mensaje}]


# --- Edición (I05) ---------------------------------------------------------------------------------

def _indices(form, patron):
    """Índices de las filas presentes en el formulario (en orden), según un patrón como r"^criterio-(\\d+)$"."""
    return sorted({int(m.group(1)) for k in form for m in [re.match(patron, k)] if m})


def _numero(texto):
    """«1,5» o «1.5» → 1.5; «2» → 2; vacío o texto → None."""
    try:
        valor = float((texto or "").strip().replace(",", "."))
    except ValueError:
        return None
    return int(valor) if valor.is_integer() else valor


def _puntos(form, campo, donde, errores):
    valor = _numero(form.get(campo))
    if valor is None:
        errores.append(f"{donde}: el puntaje debe ser un número")
        return (form.get(campo) or "").strip()  # se devuelve tal cual, para mostrarlo de nuevo
    return valor


def _lineas(texto):
    return [x.strip() for x in (texto or "").splitlines() if x.strip()]


def _niveles(form, errores):
    return [{"nombre": (form.get(f"nivel-{j}-nombre") or "").strip(),
             "puntos": _puntos(form, f"nivel-{j}-puntos", f"Nivel {n}", errores)}
            for n, j in enumerate(_indices(form, r"^nivel-(\d+)-nombre$"), 1)]


def desde_formulario(tipo, form):
    """(contenido, errores de lectura) a partir del formulario de edición. El contenido conserva lo escrito
    aunque tenga errores, para volver a mostrarlo."""
    errores = []
    c = {"titulo": (form.get("titulo") or "").strip(), "instrucciones": (form.get("instrucciones") or "").strip()}
    if tipo in ("rubrica", "rubrica_presentacion", "escala_apreciacion"):
        c["niveles"] = _niveles(form, errores)
    if tipo in ("rubrica", "rubrica_presentacion"):
        niveles = _indices(form, r"^nivel-(\d+)-nombre$")
        c["criterios"] = [{"criterio": (form.get(f"criterio-{i}") or "").strip(),
                           "oa": (form.get(f"criterio-{i}-oa") or "").strip(),
                           "descriptores": [(form.get(f"descriptor-{i}-{j}") or "").strip() for j in niveles]}
                          for i in _indices(form, r"^criterio-(\d+)$")]
    elif tipo == "pauta_cotejo":
        c["indicadores"] = [{"indicador": (form.get(f"indicador-{i}") or "").strip(),
                             "oa": (form.get(f"indicador-{i}-oa") or "").strip(),
                             "puntos": _puntos(form, f"puntos-{i}", f"Indicador {n}", errores)}
                            for n, i in enumerate(_indices(form, r"^indicador-(\d+)$"), 1)]
    elif tipo == "escala_apreciacion":
        c["indicadores"] = [{"indicador": (form.get(f"indicador-{i}") or "").strip(),
                             "oa": (form.get(f"indicador-{i}-oa") or "").strip()}
                            for i in _indices(form, r"^indicador-(\d+)$")]
    else:
        c["items"] = [{"tipo": form.get(f"item-{i}-tipo") if form.get(f"item-{i}-tipo") in ins.TIPOS_ITEM
                       else "desarrollo",
                       "indicador": (form.get(f"item-{i}-indicador") or "").strip(),
                       "oa": (form.get(f"item-{i}-oa") or "").strip(),
                       "enunciado": (form.get(f"item-{i}-enunciado") or "").strip(),
                       "opciones": _lineas(form.get(f"item-{i}-opciones")),
                       "respuestas": _lineas(form.get(f"item-{i}-respuestas")),
                       "puntos": _puntos(form, f"item-{i}-puntos", f"Ítem {n}", errores)}
                      for n, i in enumerate(_indices(form, r"^item-(\d+)-enunciado$"), 1)]
    for fila in _filas(tipo, c):  # W03: sin OA elegido no se guarda la clave (igual que antes de W03)
        if not fila["oa"]:
            del fila["oa"]
    return c, errores


def _filas(tipo, c):
    return c["criterios"] if tipo in ("rubrica", "rubrica_presentacion") else \
        c["indicadores"] if tipo in ("pauta_cotejo", "escala_apreciacion") else c["items"]


def fila_vacia(tipo, c):
    if tipo in ("rubrica", "rubrica_presentacion"):
        return {"criterio": "", "oa": "", "descriptores": [""] * len(c["niveles"])}
    if tipo == "pauta_cotejo":
        return {"indicador": "", "oa": "", "puntos": 1}
    if tipo == "escala_apreciacion":
        return {"indicador": "", "oa": ""}
    return {"tipo": "desarrollo", "indicador": "", "oa": "", "enunciado": "", "opciones": [], "respuestas": [], "puntos": 1}


def agregar_fila(tipo, c):
    _filas(tipo, c).append(fila_vacia(tipo, c))


def quitar_fila(tipo, c, posicion):
    filas = _filas(tipo, c)
    if 0 <= posicion < len(filas):
        del filas[posicion]


def leer_exigencia(texto):
    """La exigencia (1 a 99) o None si no es válida."""
    valor = _numero(texto)
    return int(valor) if isinstance(valor, int) and 0 < valor < 100 else None


def actualizar(evaluacion_id, contenido, exigencia, usuario_id):
    """Guarda la edición a mano como versión nueva. Si no cambió nada, no hace nada (devuelve None)."""
    with transaccion() as cur:
        cur.execute("SELECT contenido, exigencia FROM eppa_instrumento WHERE evaluacion_id = %s FOR UPDATE",
                    (evaluacion_id,))
        actual = cur.fetchone()
        guardado = json.loads(actual["contenido"]) if isinstance(actual["contenido"], str) else actual["contenido"]
        if guardado == contenido and actual["exigencia"] == exigencia:
            return None
        cur.execute("UPDATE eppa_instrumento SET titulo = %s, contenido = %s, exigencia = %s, actualizado_por = %s "
                    "WHERE evaluacion_id = %s",
                    (contenido["titulo"][:200], json.dumps(contenido, ensure_ascii=False), exigencia, usuario_id,
                     evaluacion_id))
        return _nueva_version(cur, evaluacion_id, "manual", usuario_id)


def escala(instrumento):
    """Datos de la escala de notas del instrumento guardado: máximo, puntaje de aprobación y tabla."""
    maximo = ins.puntaje_maximo(instrumento["tipo"], instrumento["contenido"])
    if not maximo or maximo <= 0:
        return None
    exigencia = instrumento["exigencia"]
    return {"maximo": maximo, "exigencia": exigencia, "aprobacion": maximo * exigencia / 100,
            "tabla": escala_notas.tabla(maximo, exigencia)}


# --- Copiar (I06) ----------------------------------------------------------------------------------

def _n(x):
    """Número con coma decimal, como se escribe en Chile."""
    return f"{x:g}".replace(".", ",")


def texto_plano(instrumento):
    """El instrumento con su escala de notas, en texto plano para pegar (sin «·», que otros sistemas rompen)."""
    tipo, c = instrumento["tipo"], instrumento["contenido"]
    lineas = [c["titulo"], ins.NOMBRES[tipo]]
    if c.get("instrucciones"):
        lineas.append(f"Instrucciones: {c['instrucciones']}")
    lineas.append("")
    if tipo in ("rubrica", "rubrica_presentacion"):
        for cr in c["criterios"]:
            lineas.append(f"Criterio: {cr['criterio']}")
            lineas += [f"- {n['nombre']} ({_n(n['puntos'])} pts): {d}" for n, d in zip(c["niveles"], cr["descriptores"])]
            lineas.append("")
    elif tipo == "pauta_cotejo":
        lineas += [f"{i}. {x['indicador']} ({_n(x['puntos'])} pts)   Sí ___  No ___"
                   for i, x in enumerate(c["indicadores"], 1)]
    elif tipo == "escala_apreciacion":
        lineas.append("Niveles: " + ", ".join(f"{n['nombre']} ({_n(n['puntos'])})" for n in c["niveles"]))
        lineas += [f"{i}. {x['indicador']}" for i, x in enumerate(c["indicadores"], 1)]
    else:
        for i, it in enumerate(c["items"], 1):
            lineas.append(f"{i}. {it['enunciado']} ({_n(it['puntos'])} pts)")
            if it["tipo"] == "seleccion_multiple":
                lineas += [f"   {chr(97 + k)}) {o}" for k, o in enumerate(it["opciones"])]
            elif it["tipo"] == "verdadero_falso":
                lineas.append("   V ___  F ___")
        lineas += ["", "Pauta de corrección"]
        lineas += [f"{i}. {' / '.join(it['respuestas'])}" for i, it in enumerate(c["items"], 1)]
    e = escala(instrumento)
    if e:
        lineas += ["", f"Escala de notas (puntaje máximo {_n(e['maximo'])} pts, exigencia {e['exigencia']} %)"]
        lineas += [f"{_n(p)} pts: {f'{nota:.1f}'.replace('.', ',')}" for p, nota in e["tabla"]]
    return "\n".join(lineas).strip() + "\n"
