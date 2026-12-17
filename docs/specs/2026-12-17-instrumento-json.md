# Instrumentos: exigir la respuesta en JSON a todas las IA de copiar y pegar

## Objetivo
Que Claude, ChatGPT y Gemini respondan el instrumento de evaluación **solo con el JSON** pedido, para que se
pueda pegar y guardar sin errores.

## Por qué pasa hoy
El prompt para copiar ya dice «Formato de la respuesta: solo JSON, sin texto antes ni después», pero esa línea
queda al final de las INSTRUCCIONES y después viene toda la sección DATOS. Lo último que lee la IA son los datos
de la EPPA, y ChatGPT y Gemini tienden a responder con texto, títulos o tablas.

## Alcance
**Incluye**
- Al final del prompt para copiar de los instrumentos, **después de DATOS**, se agrega un bloque fijo:
  ```
  === FORMATO DE LA RESPUESTA (obligatorio) ===
  Responde ÚNICAMENTE con el JSON del formato indicado en las instrucciones, dentro de un solo bloque de código
  ```json … ```.
  - Nada de texto antes ni después del bloque: ni saludos, ni explicaciones, ni títulos.
  - No conviertas el instrumento en tablas, listas ni Markdown: todo va dentro del JSON.
  - Usa exactamente los nombres de campos del formato, con comillas dobles, sin comentarios ni comas finales.
  - Si te pido corregir algo, responde de nuevo el JSON completo.
  ```
  Se aplica igual para Claude, ChatGPT y Gemini (el prompt es el mismo para las tres).
- El panel del instrumento, en modo copiar y pegar, agrega una ayuda bajo el cuadro para pegar:
  «Si la IA respondió con texto o tablas, pídele: "Responde solo con el JSON, en un bloque de código"».
- Con Groq no cambia nada: el esquema ya va en la llamada (respuesta estructurada).

**No incluye**
- La revisión de alineación (también pide JSON): se puede hacer igual después, si hace falta.
- Cambiar las plantillas editables de prompts del admin: el bloque va en el código, así no depende de que el
  admin lo mantenga y no necesita migración.

## Modelo de datos
Sin cambios.

## Decisiones
- El bloque va **al final**, después de DATOS: es lo último que lee la IA.
- Se pide un bloque ```json: la app ya sabe extraer el JSON de un bloque, y el botón «copiar código» de
  ChatGPT y Gemini copia solo el JSON.

## Criterios de aceptación
1. El prompt para copiar de cada tipo de instrumento termina con el bloque «FORMATO DE LA RESPUESTA», después de
   la sección DATOS.
2. El prompt para Groq (estructurado) no lo lleva.
3. El panel de copiar y pegar del instrumento muestra la ayuda para pedir solo el JSON.
4. Una respuesta pegada con el JSON dentro de un bloque ```json se guarda (como hoy).

## Tickets
- **J01** – Bloque final de formato en el prompt para copiar de instrumentos y ayuda en el panel · CA 1–4

## Estado
Spec aprobada el 2026-12-17. J01 hecho con TDD: `CIERRE_JSON` al final del prompt para copiar en
`app/eppa/instrumentos.py` y `ayuda_pegar` en `_panel_ia.html` (unida al cuadro con `aria-describedby`) ·
`tests/test_j01_instrumento_json.py`.
