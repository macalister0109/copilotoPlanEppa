# Instrumentos de evaluación

## Objetivo
Desde cada evaluación de la sección K, crear su instrumento (rúbrica, pauta de cotejo, escala de apreciación,
prueba escrita o rúbrica de presentaciones) con ayuda de la IA, guardarlo en la EPPA, editarlo y acompañarlo de
una escala de notas calculada por la app con el % de exigencia que elija el docente.

## Alcance
**Incluye**
- Botón «Crear instrumento» en cada evaluación de K (y «Ver instrumento» si ya existe).
- Cinco tipos, con el tipo sugerido según el instrumento elegido en K:

  | Tipo | Estructura |
  |---|---|
  | Rúbrica | criterios × niveles de desempeño (por defecto 4 niveles con su puntaje) |
  | Rúbrica de presentaciones | igual que la rúbrica, con criterios propios de una exposición oral (dominio del tema, claridad, apoyo visual, tiempo, trabajo en equipo) |
  | Pauta de cotejo | indicadores con Sí/No y puntaje por indicador |
  | Escala de apreciación | indicadores × escala (p. ej. Siempre / Generalmente / A veces / Nunca) con puntaje por nivel |
  | Prueba escrita | instrucciones, ítems (selección múltiple, verdadero o falso, completación, desarrollo) con respuesta correcta y puntaje, y la tabla de especificaciones |

- Generación con IA como el resto del copiloto: por defecto **manual** (copiar el prompt, pegarlo en Claude y
  pegar la respuesta); el admin puede pasarla a Groq en Administración → IA («Instrumentos de evaluación»).
  La respuesta es JSON, validado con un esquema por tipo.
- El prompt usa la EPPA: OA y AE (texto oficial), meta, tarea auténtica, la actividad evaluada, el propósito
  y «qué evalúa» de esa evaluación, el acuerdo de alcance y la duración. Nunca datos de estudiantes.
- Edición en la app: tablas editables (agregar, quitar y cambiar filas), título e instrucciones.
- **Escala de notas** calculada por la app (no por la IA): puntaje máximo = suma de los puntajes del instrumento;
  exigencia editable (por defecto 60 %); tabla puntaje → nota.
- Copiar el instrumento con su escala, y una vista para imprimir o guardar como PDF desde el navegador.

**No incluye (por ahora)**
- Descargar en Word (ticket aparte, después de validar el formato con los docentes).
- Registrar puntajes o notas de estudiantes (la app no guarda datos de estudiantes).
- Google Docs.

## Escala de notas
Nota mínima 2,0, aprobación 4,0 y máxima 7,0. Con P = puntaje máximo, E = exigencia (60 % por defecto) y
p = puntaje obtenido, el puntaje de aprobación es `pa = E × P`, y:
- si `p < pa`: `nota = 2,0 + 2,0 × p / pa`
- si `p ≥ pa`: `nota = 4,0 + 3,0 × (p − pa) / (P − pa)`

Se redondea a un decimal (0,05 sube). La tabla tiene una fila por punto (por medio punto si el instrumento usa
medios puntos). Los límites (2,0, 4,0 y 7,0) quedan como constantes en un solo módulo, por si el reglamento
cambia.

Ejemplo: P = 20 y E = 60 % → pa = 12 → 12 pts = 4,0; 6 pts = 3,0; 16 pts = 5,5; 20 pts = 7,0.

## Modelo de datos
Migración `020_instrumentos.sql`:
```sql
CREATE TABLE eppa_instrumento (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  eppa_id INT UNSIGNED NOT NULL,
  evaluacion_id INT UNSIGNED NOT NULL UNIQUE,      -- uno por evaluación de K
  tipo ENUM('rubrica','rubrica_presentacion','pauta_cotejo','escala_apreciacion','prueba') NOT NULL,
  titulo VARCHAR(200) NOT NULL,
  contenido JSON NOT NULL,                         -- estructura del tipo (validada con su esquema)
  exigencia TINYINT UNSIGNED NOT NULL DEFAULT 60,  -- % para la nota 4,0
  actualizado_por INT UNSIGNED NULL,
  actualizado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (eppa_id) REFERENCES eppa(id) ON DELETE CASCADE,
  FOREIGN KEY (evaluacion_id) REFERENCES eppa_evaluacion(id) ON DELETE CASCADE,
  FOREIGN KEY (actualizado_por) REFERENCES usuario(id) ON DELETE SET NULL
)
```
Más las plantillas de prompt `instrumento_base` y una por tipo (`instrumento_rubrica`, …), editables en el admin,
y la acción de IA `instrumento` con su proveedor (`ia_proveedor_instrumento`, por defecto manual).

## Rutas y permisos
| Ruta | Qué hace | Quién |
|---|---|---|
| `GET /eppa/<id>/k/<eval_id>/instrumento` | ver el instrumento, o elegir el tipo y generarlo | docentes de la EPPA |
| `POST …/instrumento/generar` | arma el prompt (manual) o llama a Groq | responsable, EPPA en borrador |
| `POST …/instrumento/respuesta` | valida y guarda el JSON pegado | responsable, en borrador |
| `POST …/instrumento` | guarda la edición y la exigencia | responsable, en borrador |
| `GET …/instrumento/imprimir` | vista para imprimir con la escala de notas | docentes de la EPPA |

Los codocentes ven y copian; solo el responsable edita (igual que el resto de la EPPA). Todas las rutas validan
que la evaluación sea de esa EPPA (404 si no).

## Decisiones
- **La escala la calcula la app**, no la IA: es una fórmula, y así nunca trae errores.
- **JSON con esquema por tipo**: permite editar en tablas, sumar el puntaje máximo y revisar que la respuesta
  esté completa. En los ítems de completación, cada espacio se marca con `____` y la respuesta trae una palabra
  por espacio; la app lo verifica (el instrumento del otro sistema perdió los espacios).
- **Por defecto manual (Claude)**: un instrumento completo es largo y choca con el límite por minuto de Groq.
- **Uno por evaluación**: si se vuelve a generar, se reemplaza, avisando antes. Si se borra la evaluación en K,
  se borra su instrumento (la app lo avisa al borrar).
- **Coherencia**: el prompt pide que los criterios salgan de «qué evalúa» y de la meta, y respeta el acuerdo de
  alcance (los términos excluidos se revisan como en las demás respuestas).

## Riesgos
- Tabla nueva (migración aditiva, sin borrar nada). Respaldar antes en el VPS.
- Respuestas largas: con Groq puede chocar con el límite por minuto (el aviso ya lo explica, C18).
- Que el docente pegue datos de estudiantes en las instrucciones: el detector de datos de estudiantes se aplica
  al generar, como en las otras secciones.

## Criterios de aceptación
1. Cada evaluación de K muestra «Crear instrumento» o «Ver instrumento».
2. El tipo sugerido coincide con el instrumento elegido en K, y el docente puede cambiarlo.
3. En modo manual, el prompt incluye OA, meta, tarea auténtica, la actividad, el propósito, «qué evalúa» y el
   acuerdo de alcance; pegar un JSON válido guarda el instrumento; uno inválido muestra qué falta, sin guardar.
4. Con Groq, se genera y guarda en un paso (con un reintento si el JSON no cumple el esquema).
5. Los cinco tipos se muestran como tablas y se pueden editar.
6. La escala de notas usa 2,0 / 4,0 / 7,0 y la exigencia del docente, con el puntaje máximo del instrumento, y
   cumple el ejemplo de arriba.
7. Las pruebas con completación tienen `____` en cada espacio y una respuesta por espacio, o no se guardan.
8. Solo el responsable edita en borrador; los codocentes ven, copian e imprimen; nadie de fuera de la EPPA entra.
9. «Copiar» y la vista para imprimir traen el instrumento completo con su escala.

## Tickets
- **I01** – Migración 020 (tabla, prompts y proveedor) · 3, 4 · –
- **I02** – Servicio de escala de notas (fórmula, redondeo, medio punto) · 6 · –
- **I03** – Esquemas JSON de los cinco tipos, validación (incluye `____`) y puntaje máximo · 3, 5, 7 · I01
- **I04** – Generar: botón en K, elegir tipo, prompt manual o Groq, pegar respuesta y guardar · 1, 2, 3, 4, 8 · I01, I03
- **I05** – Ver y editar por tipo, exigencia y escala de notas al pie · 5, 6, 8 · I02, I04
- **I06** – Copiar y vista para imprimir · 9 · I05
- **I07** – Admin: proveedor «Instrumentos de evaluación» y prompts por tipo editables · 4 · I01

## Estado (primera entrega: I01 a I04)
- I01 hecho: `migrations/020_instrumentos.sql` (tabla, acción `instrumento` en `sugerencia_ia` y 6 prompts);
  `prompts.armar("instrumento", instrumento=tipo)`; `ia.ACCIONES["instrumento"]` (manual por defecto) ·
  `tests/test_i01_migracion_instrumentos.py`.
- I02 hecho: `app/services/escala_notas.py` (fracciones exactas, media décima hacia arriba) ·
  `tests/test_i02_escala_notas.py`.
- I03 hecho: `app/services/instrumentos.py` (esquemas, reglas propias, puntaje máximo, tipo sugerido, forma del
  JSON para el prompt manual) · `tests/test_i03_esquemas_instrumentos.py`.
- I04 hecho: `app/eppa/instrumentos.py` y rutas en `app/eppa/__init__.py`; `eppa/instrumento.html` con una vista
  de lectura por tipo (`_instrumento_vista.html`); enlace en cada evaluación de K; `Pedido.validador` para que el
  reintento de Groq también cubra las reglas propias; el panel de IA redirige al instrumento al guardar ·
  `tests/test_i04_generar_instrumento.py`.

## Estado (segunda entrega: I05 a I07)
- I05 hecho: edición por tipo en `eppa/_instrumento_form.html` (nombres de campos = contrato con
  `instrumentos.desde_formulario`); «Agregar» y «Quitar» no guardan hasta «Guardar instrumento»; exigencia 1 a 99;
  escala de notas al pie (`eppa/_escala_notas.html`, notas bajo 4,0 en rojo) · `tests/test_i05_editar_instrumento.py`.
- I06 hecho: `instrumentos.texto_plano` (sin «·») con botón «Copiar instrumento»; vista para imprimir o guardar
  como PDF (`/instrumento/imprimir`): hoja del estudiante y, en otra página, pauta y escala para el docente ·
  `tests/test_i06_copiar_imprimir.py`.
- I07 hecho: «Instrumentos de evaluación» en Administración → IA y los 6 prompts en Administración → Prompts
  (grupo «Instrumentos de evaluación») · `tests/test_i07_admin_instrumentos.py`.
- Sin migración nueva en esta entrega.
