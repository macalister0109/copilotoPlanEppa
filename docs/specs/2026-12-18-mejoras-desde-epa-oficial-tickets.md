# Tickets · Mejoras desde la EPA oficial

Spec: `docs/specs/2026-12-18-mejoras-desde-epa-oficial.md`. Tests en `tests/test_wNN_*.py`, primero en rojo.

| Ticket | Qué hace | CA | Depende de | PR |
|---|---|---|---|---|
| W01a ✅ | `app/eppa/repartir.py`: esquemas por sección (V, I, J, K), validación, limpieza de encabezados y citas por valor; botón «Propuesta para toda la sección» (`repartir=1`); bloque de formato JSON en el prompt; `VERSION_ARMADO` 4; lo pegado se valida en la misma ruta | 1, 3 | — | 1 |
| W01b ✅ | Panel `_partes_ia.html` y `repartir_ia.js`: partes con botones (campos de V y filas de I, J y K), «Llevar todo» con un solo «Deshacer», filas nuevas copiadas, `aria-live`; tests con Node y en Chrome sin ventana | 2, 4 | W01a | 1 |
| W02 ✅ | Migración 027 (`seccion_V` v2); DATOS de V con el total de horas de J; aviso de horas en V; chequeo de actividades faltantes y de una sola clase (`app/eppa/eventos.py`) | 5, 6, 7 | W01a (por `VERSION_ARMADO`) | 2 |
| W03 ✅ | Migración 028 (`instrumento_base` v2 con OA); `oa` en el esquema con `enum` de F; `<select>` de OA en la edición; `services/especificaciones.py` (Fraction y mayor resto); avisos; umbral en Administración → IA; tabla en la vista y en la impresión | 8, 9 | — | 3 |
| W04 ✅ | Word del instrumento (ficha, tabla, ítems o rúbrica, escala de notas y pauta de corrección); `Content-Disposition` con `filename*` | 9, 10 | W03 | 3 |
| W05 ✅ | Migración 029 (versiones); versión por guardado; ver y restaurar; «Pedir una modificación» con los controles de R03 y su versión de copiar y pegar | 11, 12 | W03 | 4 |
| W06a ✅ | Administración → Plantilla plan anual, validación por marcas de texto y `cargar-semillas` (solo `FORMATO PLAN ANUAL-<año>.docx`, exacto: en la misma carpeta están los llenos de «3ro» y «4to», que no deben instalarse) | 13 | — | 5 |
| W06b ✅ | Relleno: el bloque copiado por plan (numeración de Word y `docPr` nuevos), cuadro en `wps` y VML, filas de OA y competencias con unión de períodos; botón en «Mis planes»; tests con una plantilla sintética | 14 | W06a ✅ | 5 |
| W09a ✅ | «Dame ideas» para un campo: lo pegado (Claude, ChatGPT, Gemini) vuelve con los botones de R02; filas existentes de I, J y K como destino (también con Groq) | 18 | — | 6 |
| W09b ✅ | «Propuesta para toda la sección» en BC, H, D, G y ELM: esquemas y reglas en `repartir.py`, casillas del catálogo con «Marcar estas»; `VERSION_ARMADO` y `repartir.VERSION` suben | 19 | W09a | 6 |
| W07 ✅ | Administración → Plan anual por especialidad: grilla de solo lectura, «Sin cubrir en <año>», 403 a quien no es admin | 15 | — | 7 |
| W08 ✅ | Aviso de asignaturas sin programa en «Nuevo plan anual» | 16 | — | 7 |

**Migraciones:** 027 (PR 2), 028 (PR 3), 029 (PR 4).

**Al cerrar cada PR:**
- la suite completa en verde, corrida en segundo plano (CA 20);
- qué cambió, cómo probarlo en eppa.mjvirtual.cl, qué migraciones aplica y el enlace `/pull/new/<rama>`;
- una entrada en `docs/bitacora.md`.
