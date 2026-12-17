/* Panel de IA (T10, M03): copiar el prompt y guardar la respuesta pegada desde Claude, ChatGPT o Gemini.
 * Lo pegado viene de afuera: se muestra siempre con textContent, nunca como HTML.
 * Contrato con el servidor: POST (FormData + X-CSRFToken) → JSON {ok, texto, errores}. */
(function () {
  "use strict";
  if (window.__panelIA) return; // la macro puede incluir el script más de una vez
  window.__panelIA = true;

  function csrf() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : "";
  }

  function elemento(etiqueta, clase, texto) {
    var el = document.createElement(etiqueta);
    if (clase) el.className = clase;
    if (texto !== undefined) el.textContent = texto;
    return el;
  }

  function mostrar(salida, datos) {
    salida.replaceChildren();
    if (datos.ok && datos.redirigir) {
      // I04: la ruta pide mostrar lo guardado (p. ej. el instrumento). Solo rutas de esta app.
      if (datos.redirigir.charAt(0) === "/" && datos.redirigir.charAt(1) !== "/") {
        window.location.assign(datos.redirigir);
        return;
      }
    }
    if (datos.ok) {
      salida.appendChild(elemento("div", "alert alert-success py-2 small", "Respuesta guardada."));
      if (datos.texto) salida.appendChild(elemento("div", "panel-ia-texto", datos.texto));
      return;
    }
    var alerta = elemento("div", "alert alert-danger py-2 small");
    alerta.setAttribute("role", "alert");
    alerta.appendChild(elemento("span", "", "No se pudo guardar:"));
    var lista = elemento("ul", "mb-0");
    (datos.errores && datos.errores.length ? datos.errores : ["Error desconocido."]).forEach(function (e) {
      lista.appendChild(elemento("li", "", e));
    });
    alerta.appendChild(lista);
    salida.appendChild(alerta);
  }

  // Copiar: portapapeles si se puede; si no, se selecciona el texto para copiarlo a mano.
  document.addEventListener("click", function (ev) {
    var boton = ev.target.closest("[data-ia-copiar]");
    if (!boton) return;
    var area = document.getElementById(boton.dataset.iaCopiar);
    var estado = document.getElementById(boton.dataset.iaEstado);
    var listo = boton.dataset.iaListo || "Copiado. Ahora ábrelo en la IA y pégalo.";
    function respaldo() {
      area.focus();
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      estado.textContent = ok
        ? listo
        : "Texto seleccionado: cópialo con Ctrl+C (en el celular, mantén presionado y elige Copiar).";
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(area.value).then(function () {
        estado.textContent = listo;
      }, respaldo);
    } else {
      respaldo();
    }
  });

  // Guardar lo pegado sin recargar la página (y sin tocar el formulario de la sección).
  document.addEventListener("submit", function (ev) {
    var form = ev.target.closest("form[data-ia-guardar]");
    if (!form) return;
    ev.preventDefault();
    var salida = document.getElementById(form.dataset.iaSalida);
    var boton = form.querySelector('button[type="submit"]');
    boton.disabled = true;
    salida.textContent = "Guardando…";
    fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-CSRFToken": csrf(), "Accept": "application/json" },
      credentials: "same-origin"
    })
      .then(function (r) { return r.json(); })
      .then(function (datos) { mostrar(salida, datos); })
      .catch(function () {
        mostrar(salida, { ok: false, errores: [
          "No se pudo guardar. Revisa tu conexión e intenta de nuevo: lo que pegaste sigue en el cuadro."
        ] });
      })
      .finally(function () { boton.disabled = false; });
  });
})();
