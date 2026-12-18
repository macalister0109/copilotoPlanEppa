# Tickets · Mejoras al panel de IA

Spec: `docs/specs/2026-12-18-mejoras-panel-ia.md`. Tests en `tests/test_rNN_*.py`, primero en rojo.

| Ticket | Qué hace | CA | Depende de | PR |
|---|---|---|---|---|
| R01 | Transparencia: migración 025 (`sugerencia_ia.prompt`); la alineación y el instrumento recargan con `?sugerencia=`; el panel muestra «Lo que recibió la IA» (DATOS) y «Prompt enviado» en `<details>`, en todos los paneles; a11y y 375 px | 1, 2 | — | 1 |
| R02 | Llevar la idea al campo: el panel separa las ideas y, con un campo `area` o `texto`, ofrece «Reemplazar», «Agregar al final» y «Deshacer» (`panel_ia.js`); sin duplicar; guarda por el autoguardado | 3, 4 | — | 2 |
| R03 | «Pide un ajuste»: ruta `…/ajuste`, conversación en campos ocultos, `ia.pedir` con mensajes extra, controles (privacidad, términos, citas, cupo, registro con `ajuste = n`), avisos de C18 | 5, 6, 7 | R01 | 3 |
| R04 | Administración → IA: «Máximo de ajustes por respuesta» (`ia_max_ajustes`, 0 a 10, por defecto 4) | 7 | R03 | 3 |
| R05 | Migración 026 `glosario_termino` con los 14 términos sin definición y las secciones propuestas; Administración → Glosario | 8 | — | 4 |
| R06 | «¿Qué significa…?» en la guía de cada sección (`<details>`, solo los términos con definición) | 9 | R05 | 4 |
| R07 | Filtros GET en «Mis EPPA» (año, período, asignatura, estado). Sin filtro por profesor (decisión de Macarena; queda pendiente) | 10 | — | 5 |

**Al cerrar cada PR:**
- la suite completa en verde (CA 11);
- qué cambió, cómo probarlo en eppa.mjvirtual.cl y qué migraciones aplica el despliegue (el PR 1 trae la 025 y el
  PR 4, la 026);
- una entrada en `docs/bitacora.md`.
