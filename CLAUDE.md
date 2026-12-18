# Copiloto EPPA Marista: notas para Claude Code

Flask + MariaDB 10.11 (Docker) + Groq. En producción: https://eppa.mjvirtual.cl (VPS Debian).
Flujo de trabajo: skill de-idea-a-ship (entrevista → spec en `docs/specs/` → tickets → OK → TDD → review → retro).

## Reglas
- No hacer push a `main` ni desplegar al VPS sin confirmación. Cada feature va en una rama nueva desde
  `origin/main`. Macarena abre y fusiona los PR (no hay `gh`): darle el enlace `/pull/new/<rama>`.
- Antes de hacer commit, revisar `git status` y `git log origin/main`: a veces Macarena hace el commit y fusiona
  ella misma. Si la rama ya está fusionada, no se sube nada más ahí: lo que sigue va en una rama nueva.
- Ningún cambio de estructura sin migración numerada en `migrations/NNN_nombre.sql` (no hay Alembic). Se aplica
  con `flask db-migrate`.
  Al ejecutarlas, las migraciones se cortan por `;` al final de línea y se les quitan los comentarios ` -- `:
  dentro de un texto, ninguna línea puede terminar en `;` ni contener ` -- `.
- Nunca `DROP`, `TRUNCATE` ni `DELETE` sin `WHERE` sobre una base real. En producción, solo con respaldo previo y
  confirmación explícita.
- Sin credenciales en el código ni en los commits.
- El repo es público: el contenido del colegio (autochequeo, ejemplos, plantilla Word) se carga en el VPS con
  `flask cargar-semillas`. Los textos Mineduc sí pueden ir al repo.
- Las definiciones del modelo marista (glosario) no se inventan ni se generan con IA.
- Cada despliegue lleva su entrada en `docs/bitacora.md`.

## Tests
- La suite completa tarda 12 a 17 minutos. Correrla en segundo plano y no ejecutar otros tests al mismo tiempo:
  comparten la BD de test.
  Tampoco editar plantillas ni código mientras corre: Jinja lee las plantillas del disco y aparecen fallos falsos.
- Al pegar una respuesta, el `enum` del esquema se valida antes que el validador propio: el error que ve el
  docente es «debe ser uno de …».
- Si una pantalla nueva nombra algo a propósito (un aviso, por ejemplo), los tests viejos con «X not in html»
  fallan: limitar la búsqueda al elemento (el `<select>`, la sección).
- Si aparece «conexión denegada», Docker Desktop se detuvo: reiniciarlo y esperar a que `bd` esté healthy.
- El fixture `bd` vacía todas las tablas antes de cada test, salvo `schema_version` y `rol`. Las filas que
  inserta una migración (por ejemplo, el glosario) hay que volver a cargarlas en el test.
- `profe` y `client` son el mismo cliente. La lista de EPPA está en `/eppa` (sin barra) y el admin en `/admin/`.
- Los formularios de sección responden 200 con errores; los del admin, 422.
- Accesibilidad: `test_t35_accesibilidad.problemas(html)` necesita una página completa.
- JS estático: exportar las funciones puras con `module.exports` y probarlas con Node.
- Para Groq simulado, usar `groq_falso.groq_guion`. Hay tests que reemplazan `FalsoAdapter.pedir(self, p)`:
  pasar argumentos nuevos solo cuando hacen falta.

## IA
- Prompt = capas de `prompt_plantilla` (editables en el admin) + bloques fijos en el código. Cuando cambie cómo
  se arma el prompt, subir `prompts.VERSION_ARMADO`. No cambiar plantillas activas sin crear una versión nueva.
- Todo pedido pasa por:
  - privacidad (T28, con «Enviar igual» registrado);
  - términos excluidos del acuerdo de alcance;
  - citas de OA/AE;
  - cupo diario (`uso_ia`);
  - registro en `sugerencia_ia`, con el prompt enviado.
- La IA nunca escribe en la BD por su cuenta: lo que se lleva a un campo pasa por el autoguardado y
  `version_edicion`. En el navegador, solo `textContent` y `.value`, nunca `innerHTML`.

## Despliegue (VPS)
- Antes de dar los comandos, confirmar que el PR está fusionado: si no, `git pull` no trae nada y el build sale
  todo `CACHED`.
- Comandos:
  ```
  cd ~/copilotoPlanEppa
  git pull
  ./despliegue/respaldar.sh
  docker compose -f docker-compose.prod.yml up -d --build
  docker compose -f docker-compose.prod.yml exec app flask db-migrate   # solo si hay migración
  docker compose -f docker-compose.prod.yml logs --tail 50 app
  ```
