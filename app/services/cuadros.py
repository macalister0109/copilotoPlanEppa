"""Los 13 cuadros del Word oficial de la EPPA, en orden (letra, título).

Módulo sin dependencias: lo usan la exportación (T32/T33) y la administración (T13), y así
importarlo nunca arma un ciclo entre `eppa`, `admin` y `services.exportar`."""
CUADROS = (
    ("A", "Datos"), ("B", "Título"), ("C", "Duración"), ("D", "Estrategia de enseñanza"),
    ("E", "Descripción"), ("F", "Contenidos Mineduc"), ("G", "Énfasis colegial"),
    ("H", "Meta de aprendizaje"), ("I", "Metas parciales de aprendizaje"), ("J", "Actividades"),
    ("K", "Evaluaciones"), ("L", "Materiales pedagógicos"), ("M", "Anexos pedagógicos"),
)
