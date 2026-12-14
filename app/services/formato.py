"""Respuestas de la IA como markdown seguro (correcciones IA, T07).

El prompt pide texto plano, pero si el modelo igual usa markdown (`**Opción 1**`), se muestra con
formato en vez de con asteriscos. La respuesta viene de afuera: el HTML pasa por bleach con una lista
blanca mínima (sin atributos ni enlaces), así que un `<script>` o un `onerror` nunca llegan a la página.

Uso en plantillas: `{{ texto | md_seguro }}`.
"""
import re

import bleach
import markdown
from markupsafe import Markup

ETIQUETAS = ["p", "ul", "ol", "li", "strong", "em", "br"]
# Una línea de lista justo después de un párrafo: markdown exige una línea en blanco antes.
_LISTA_PEGADA = re.compile(r"^(?!\s*(?:[-*+]|\d+[.)])\s)(.+)\n(?=\s*(?:[-*+]|\d+[.)])\s)", re.M)


def md_seguro(texto):
    if not texto:
        return Markup("")
    html = markdown.markdown(_LISTA_PEGADA.sub(r"\1\n\n", texto), extensions=["nl2br", "sane_lists"])
    return Markup(bleach.clean(html, tags=ETIQUETAS, attributes={}, protocols=[], strip=True,
                               strip_comments=True))
