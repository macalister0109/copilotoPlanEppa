"""Secciones de la EPPA (T23): orden del asistente, guía fija, campos y guardado.

El orden sigue el razonamiento de la planificación, no el del formato oficial:
A → F → B/C → H → I → D → J → K → G → E/L/M → Revisión (spec 6.2). F, I, J, K y la
revisión tienen formularios propios (T24, T25, T29); aquí solo se muestran su guía y su avance.

Las columnas de cada sección son constantes de este módulo: el UPDATE se arma con ellas
(nunca con datos del formulario), y los valores van siempre como parámetros.
"""
import json
from dataclasses import dataclass, field

from ..db import consultar, consultar_uno, ejecutar

MAX_TEXTO = 10000


@dataclass(frozen=True)
class Campo:
    nombre: str              # columna de `eppa`
    etiqueta: str
    tipo: str = "area"       # area | texto | entero | chips
    obligatorio: bool = True  # para marcar la sección como completa
    catalogo: str = ""       # chips: tipo en catalogo_opcion
    maximo: int = MAX_TEXTO  # largo máximo (texto) o valor máximo (entero)
    ayuda: str = ""


@dataclass(frozen=True)
class Seccion:
    slug: str
    letra: str               # eppa.seccion_actual
    paso: str                # texto de la píldora
    tag: str
    titulo: str
    para_que: str
    pregunta: str
    campos: tuple = field(default_factory=tuple)
    ticket: str = ""         # secciones con formulario propio, aún no disponible


SECCIONES = (
    Seccion("a", "A", "A · Datos", "A · Datos", "Datos de la EPPA",
            "Identifica la EPPA: quiénes la dictan, en qué asignatura o módulo, para qué cursos y en qué período.",
            "¿Están bien el período y los cursos?"),
    Seccion("f", "F", "F · OA", "F · Contenidos Mineduc", "Objetivos de aprendizaje",
            "Ancla la EPPA al programa ministerial. Todo lo demás debe apuntar a estos OA y a una competencia "
            "concreta de tu plan anual.",
            "¿Qué OA o competencias de tu plan anual trabajarás en esta EPPA?",
            (Campo("contenido_declarativo", "F.2 · Contenidos declarativos",
                   ayuda="Los contenidos que se desprenden de los OA elegidos y cuyo aprendizaje debes garantizar."),)),
    Seccion("bc", "B", "B/C · Título", "B · C · Título y duración", "Título y duración",
            "Un título corto y atractivo engancha a los estudiantes y resume el desafío. La duración, en horas "
            "pedagógicas, debe ser realista para las metas parciales y actividades.",
            "¿Cómo se lo presentarías a tus estudiantes en una frase?",
            (Campo("titulo", "Título", "texto", maximo=200, ayuda="Ej.: Resuelve el laberinto"),
             Campo("duracion_horas", "Duración (horas pedagógicas)", "entero", maximo=200, ayuda="Ej.: 12"))),
    Seccion("h", "H", "H · Meta", "H · Meta de aprendizaje", "Meta de aprendizaje",
            "Dice qué lograrán los estudiantes, mediante qué tarea auténtica (un problema real o de la comunidad), "
            "con qué habilidad y contenido, y qué actitud fortalecen.",
            "¿Qué problema real resolverán y qué deberían ser capaces de hacer al final?",
            (Campo("meta", "Meta de aprendizaje"),
             Campo("tarea_autentica", "Tarea auténtica",
                   ayuda="El producto o desafío real con que demostrarán lo aprendido."))),
    Seccion("i", "I", "I · Metas parciales", "I · Metas parciales", "Metas parciales",
            "Son los 3 o 4 escalones que llevan a la meta. Cada uno debería tener al menos una actividad.",
            "¿Qué tienen que aprender primero, después y al final?"),
    Seccion("d", "D", "D · Estrategia", "D · Estrategia de enseñanza", "Estrategia de enseñanza",
            "La metodología activa que mejor sirve a la meta. Puedes combinar más de una, pero tiene que verse "
            "en las actividades.",
            "¿Cómo quieres que aprendan: jugando, construyendo, sirviendo a otros?",
            (Campo("estrategias_sel", "Estrategias", "chips", catalogo="estrategia"),
             Campo("estrategia", "Cómo la aplicarás", ayuda="Ej.: ABP: el Kiosquito del colegio necesita…"))),
    Seccion("j", "J", "J · Actividades", "J · Actividades", "Actividades del estudiante",
            "La secuencia desde el inicio hasta la tarea auténtica. Cada actividad apoya una meta parcial.",
            "¿Qué harán los estudiantes, clase a clase?"),
    # Formato EPA del sistema nuevo del colegio (no está en el formato A–M): campos opcionales.
    Seccion("v", "V", "V · Eventos", "V · Eventos de aprendizaje (formato EPA)", "Eventos de aprendizaje",
            "Cuentan cómo se vive la unidad en el aula, en cuatro momentos, para el formato EPA del sistema "
            "nuevo del colegio. Son opcionales: el formato A–M no los pide.",
            "¿Qué desafío vivirán y cómo empieza, se desarrolla y se cierra la experiencia?",
            (Campo("experiencia", "Experiencia", obligatorio=False,
                   ayuda="El desafío que asumen y lo que vivirán al resolverlo."),
             Campo("inicio", "Inicio", obligatorio=False,
                   ayuda="Cómo se presenta el desafío y se activan los conocimientos previos."),
             Campo("desarrollo", "Desarrollo", obligatorio=False,
                   ayuda="El trabajo de los estudiantes y cómo los acompañas."),
             Campo("cierre", "Cierre", obligatorio=False,
                   ayuda="Puesta en común, metacognición y evidencia para retroalimentar."))),
    Seccion("k", "K", "K · Evaluación", "K · Evaluaciones", "Evaluaciones",
            "Para cada actividad clave: propósito (diagnóstica, formativa o sumativa), instrumento y qué se evalúa.",
            "¿Cómo sabrás que lograron cada meta parcial?"),
    Seccion("g", "G", "G · Sello", "G · Énfasis colegial y sello marista", "Énfasis y sello marista",
            "El estilo marista no es un agregado: es la forma en que se aprende en la unidad. El principio de "
            "fondo es el aprendizaje de todos.",
            "¿Qué rasgos del estilo marista se viven en esta unidad y cómo se notan en el aula?",
            (Campo("enfasis_sel", "Competencia para el aprendizaje (énfasis colegial)", "chips", catalogo="enfasis"),
             Campo("enfasis_detalle", "Cómo se trabaja", obligatorio=False),
             Campo("rasgos_sel", "Rasgos del estilo marista", "chips", catalogo="rasgo_marista"),
             Campo("sello_marista", "Cómo se viven en la unidad"),
             Campo("aprendizaje_de_todos", "Aprendizaje de todos",
                   ayuda="Cómo apoyarás a quienes más les cuesta. No escribas nombres ni datos de estudiantes."))),
    Seccion("elm", "E", "E/L/M · Cierre", "E · L · M · Descripción, materiales y anexos", "Descripción y recursos",
            "La descripción se escribe al final, como resumen de todo lo anterior. Luego, los materiales y anexos.",
            "¿Cómo resumirías esta EPPA en 3 o 4 líneas?",
            (Campo("descripcion", "Descripción"),
             Campo("materiales", "Materiales pedagógicos", ayuda="Ej.: Classroom, proyector, PC"),
             Campo("anexos", "Anexos (enlaces o documentos)", obligatorio=False))),
    Seccion("revision", "R", "Revisión", "Cierre", "Revisión de alineación",
            "Antes de entregar, revisa que OA, meta, metas parciales, actividades, evaluación y sello calcen "
            "entre sí.", "", ticket="T30"),
)
POR_SLUG = {s.slug: s for s in SECCIONES}

# Secciones con "Dame ideas" y "Revisa lo que escribí" (T27) → letras del formato oficial cuyas
# instrucciones usa el prompt. A, F y la revisión no tienen botones (como en el prototipo).
LETRAS_IA = {"bc": "BC", "h": "H", "i": "I", "d": "D", "j": "J", "v": "V", "k": "K", "g": "G", "elm": "ELM"}
POR_LETRA = {s.letra: s for s in SECCIONES}

# UPDATE de cada sección, armado una vez con nombres de columna constantes (ver docstring).
_UPDATE = {
    s.slug: "UPDATE eppa SET " + ", ".join(c.nombre + " = %s" for c in s.campos)
    + ", seccion_actual = %s, actualizado_por = %s, version_edicion = version_edicion + 1"
    + " WHERE id = %s AND estado = 'borrador' AND (%s IS NULL OR version_edicion = %s)"
    for s in SECCIONES if s.campos
}


class OpcionInvalida(ValueError):
    """Un chip que no está en el catálogo: el formulario fue manipulado (400)."""


def siguiente(seccion):
    i = SECCIONES.index(seccion)
    return SECCIONES[i + 1] if i + 1 < len(SECCIONES) else None


def anterior(seccion):
    i = SECCIONES.index(seccion)
    return SECCIONES[i - 1] if i > 0 else None


def lista_json(valor):
    if not valor:
        return []
    return json.loads(valor) if isinstance(valor, str) else list(valor)


def opciones(seccion, eppa):
    """{campo: [textos]} de los chips: los activos del catálogo y los ya elegidos aunque estén inactivos."""
    resultado = {}
    for c in seccion.campos:
        if c.tipo != "chips":
            continue
        activos = [f["texto"] for f in consultar(
            "SELECT texto FROM catalogo_opcion WHERE tipo = %s AND activo ORDER BY orden, texto",
            (c.catalogo,))]
        elegidos = [t for t in lista_json(eppa.get(c.nombre)) if t not in activos]
        resultado[c.nombre] = activos + elegidos
    return resultado


def leer(seccion, form, opciones_validas):
    """(valores, errores). Lanza OpcionInvalida si llega un chip que no se ofreció."""
    valores, errores = {}, []
    for c in seccion.campos:
        if c.tipo == "chips":
            elegidos = form.getlist(c.nombre)
            validas = opciones_validas[c.nombre]
            if any(e not in validas for e in elegidos):
                raise OpcionInvalida(c.nombre)
            valores[c.nombre] = [o for o in validas if o in elegidos]
            continue
        texto = (form.get(c.nombre) or "").strip()
        valores[c.nombre] = texto
        if c.tipo == "entero" and texto:
            if not texto.isdigit() or not 1 <= int(texto) <= c.maximo:
                errores.append(f"Revisa la duración: un número entero entre 1 y {c.maximo}."
                               if c.nombre == "duracion_horas"
                               else f"Revisa «{c.etiqueta}»: un número entre 1 y {c.maximo}.")
        elif len(texto) > c.maximo:
            errores.append(f"Revisa el título: máximo {c.maximo} caracteres." if c.nombre == "titulo"
                           else f"«{c.etiqueta}» es muy largo: máximo {c.maximo} caracteres.")
    return valores, errores


def guardar(seccion, eppa_id, valores, usuario_id, version=None):
    """Guarda la sección. False si la EPPA ya no está en borrador o si `version` no es la
    actual (otro docente guardó antes: ver guardado.motivo_rechazo)."""
    parametros = []
    for c in seccion.campos:
        v = valores[c.nombre]
        if c.tipo == "chips":
            parametros.append(json.dumps(v, ensure_ascii=False) if v else None)
        elif c.tipo == "entero":
            parametros.append(int(v) if v else None)
        else:
            parametros.append(v or None)
    # version_edicion siempre sube, así que la fila cuenta como afectada aunque nada más cambie.
    return ejecutar(_UPDATE[seccion.slug], (*parametros, seccion.letra, usuario_id, eppa_id, version, version)) == 1


def completas(eppa):
    """Slugs de las secciones con todo lo obligatorio lleno."""
    n = consultar_uno(
        "SELECT (SELECT COUNT(*) FROM eppa_oa WHERE eppa_id = %s) AS f, "
        "(SELECT COUNT(*) FROM eppa_meta_parcial WHERE eppa_id = %s) AS i, "
        "(SELECT COUNT(*) FROM eppa_actividad WHERE eppa_id = %s) AS j, "
        "(SELECT COUNT(*) FROM eppa_evaluacion WHERE eppa_id = %s) AS k",
        (eppa["id"],) * 4)
    # Además de sus campos, estas secciones necesitan filas propias (o una revisión).
    filas = {"f": n["f"] > 0, "i": n["i"] > 0, "j": n["j"] > 0, "k": n["k"] > 0,
             "revision": eppa.get("revision_en") is not None}
    return {s.slug for s in SECCIONES
            if filas.get(s.slug, True)
            and all(lista_json(eppa.get(c.nombre)) if c.tipo == "chips" else eppa.get(c.nombre)
                    for c in s.campos if c.obligatorio)}


def guia_marista():
    return consultar("SELECT tipo, titulo, referencia, texto, ejemplo FROM guia_marista "
                     "WHERE activo ORDER BY tipo = 'principio', orden, titulo")
