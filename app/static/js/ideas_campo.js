// «Dame ideas» para el campo con el cursor (N02): recuerda el último campo de la sección que tuvo el foco
// (un texto, un grupo de chips o una fila de I, J o K), lo deja en el campo oculto `campo` y actualiza
// «Ideas para: …». El servidor resuelve el resto (app/eppa/ayuda_ia.py, `campo_a_trabajar`).
(function () {
  "use strict";

  const FILA = /^([a-z_]+)-(\d+)$/;

  // Nombre a mostrar para el campo `nombre`; null si no es un campo de la sección (botones, selector de IA).
  // `campos`: {nombre: etiqueta} de los campos simples; `tituloFila`: «Actividad 3» si está en una fila.
  function etiqueta(nombre, campos, tituloFila, nueva) {
    if (Object.prototype.hasOwnProperty.call(campos, nombre)) return campos[nombre];
    const m = FILA.exec(nombre || "");
    if (m && m[1] !== "id" && tituloFila) return tituloFila + (nueva ? " (nueva)" : "");
    return null;
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { etiqueta }; // para los tests (Node)
  }
  if (typeof document === "undefined") return;

  const oculto = document.getElementById("campo-ia");
  const linea = document.getElementById("ideas-para");
  if (!oculto || !linea || !oculto.form) return;
  const destino = linea.querySelector("[data-nombre]");
  let campos = {};
  try {
    campos = JSON.parse(linea.dataset.campos || "{}");
  } catch (e) {
    campos = {};
  }

  oculto.form.addEventListener("focusin", function (ev) {
    const el = ev.target;
    if (!el || !el.name) return;
    const fila = el.closest ? el.closest("li.fila-lista") : null;
    const titulo = fila ? fila.querySelector("h3") : null;
    const id = fila ? fila.querySelector('input[name^="id-"]') : null;
    const texto = etiqueta(el.name, campos, titulo ? titulo.textContent.trim() : "", id ? !id.value : false);
    if (texto === null) return;
    oculto.value = el.name;
    if (destino.textContent !== texto) destino.textContent = texto;
  });
})();
