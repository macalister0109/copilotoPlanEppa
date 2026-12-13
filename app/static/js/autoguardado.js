// Autoguardado de una sección de la EPPA (T26).
// - Guarda 5 s después de dejar de escribir y antes de ir a otra sección.
// - Manda `version_edicion`: si otro docente guardó antes, el servidor responde 409 y aquí se
//   ofrece recargar o sobrescribir (reenviar con la versión nueva). Nunca se sobrescribe solo.
// - En I/J/K el servidor devuelve los ids de las filas nuevas para no duplicarlas.
// Solo textContent: nada de lo que llega del servidor se interpreta como HTML.
(() => {
  "use strict";
  const form = document.querySelector("form[data-autoguardado]");
  if (!form || form.querySelector("fieldset[disabled]")) return;

  const ESPERA_MS = 5000;
  const url = form.dataset.autoguardado;
  const seccion = form.dataset.seccion;
  const version = form.querySelector('input[name="version_edicion"]');
  const estado = document.getElementById("estado-guardado");
  const caja = document.getElementById("conflicto-autoguardado");
  const meta = document.querySelector('meta[name="csrf-token"]');
  const csrf = meta ? meta.content : "";

  let temporizador = null;
  let sucio = false;
  let bloqueado = false;   // conflicto o EPPA cerrada: no se reintenta solo
  let enCurso = null;

  const mostrar = (texto) => { if (estado) estado.textContent = texto; };
  const hora = () => new Date().toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit" });

  function datos() {
    const fd = new FormData(form);
    fd.set("seccion", seccion);
    return fd;
  }

  function marcarCambio() {
    if (bloqueado) return;
    sucio = true;
    mostrar("Cambios sin guardar…");
    clearTimeout(temporizador);
    temporizador = setTimeout(guardar, ESPERA_MS);
  }

  function aplicarIds(ids) {
    Object.entries(ids || {}).forEach(([indice, id]) => {
      const campo = form.querySelector(`input[name="id-${indice}"]`);
      if (campo) campo.value = id;
    });
  }

  function mostrarConflicto(mensaje) {
    bloqueado = true;
    mostrar("No se guardó.");
    if (!caja) return;
    caja.querySelector("[data-mensaje]").textContent = mensaje;
    caja.hidden = false;
  }

  async function enviar() {
    sucio = false;
    mostrar("Guardando…");
    let r;
    try {
      r = await fetch(url, { method: "POST", body: datos(), headers: { "X-CSRFToken": csrf },
                             credentials: "same-origin" });
    } catch (e) {
      sucio = true;
      mostrar("Sin conexión: se volverá a intentar.");
      return false;
    }
    let j = {};
    try { j = await r.json(); } catch (e) { /* respuesta sin JSON */ }
    if (r.ok && j.ok) {
      version.value = j.version;
      aplicarIds(j.ids);
      mostrar(j.aviso ? `Guardado a las ${hora()}. ${j.aviso}` : `Guardado a las ${hora()}.`);
      return true;
    }
    if (r.status === 409 && j.conflicto) {
      version.dataset.nueva = j.version;
      sucio = true;
      mostrarConflicto(j.mensaje);
      return false;
    }
    if (r.status === 409 && j.cerrada) {
      bloqueado = true;
      mostrar(j.mensaje);
      return false;
    }
    if (r.status === 422 && j.errores) {
      mostrar(`No se guardó: ${j.errores.join(" ")}`);
      return false;
    }
    sucio = true;
    bloqueado = true;  // error inesperado: no reintentar en bucle
    mostrar("No se pudo guardar automáticamente. Usa el botón Guardar.");
    return false;
  }

  function guardar() {
    clearTimeout(temporizador);
    if (!sucio || bloqueado) return Promise.resolve(!sucio);
    if (!enCurso) {
      enCurso = enviar().finally(() => {
        enCurso = null;
        // Lo que se escribió mientras se guardaba queda para el próximo turno.
        if (sucio && !bloqueado) temporizador = setTimeout(guardar, ESPERA_MS);
      });
    }
    return enCurso;
  }

  form.addEventListener("input", marcarCambio);
  form.addEventListener("change", marcarCambio);
  form.addEventListener("submit", () => { clearTimeout(temporizador); sucio = false; });

  // Antes de ir a otra sección, guardar lo pendiente.
  document.querySelectorAll("a[data-navegar]").forEach((a) => {
    a.addEventListener("click", async (ev) => {
      if (!sucio || bloqueado) return;
      ev.preventDefault();
      if (await guardar()) window.location.href = a.href;
    });
  });

  // Al cerrar o cambiar de página con cambios pendientes: envío en segundo plano.
  // Lleva la versión, así que si hubo un conflicto el servidor no sobrescribe nada.
  window.addEventListener("pagehide", () => {
    if (sucio && !bloqueado && navigator.sendBeacon) navigator.sendBeacon(url, datos());
  });

  if (caja) {
    caja.querySelector("[data-recargar]").addEventListener("click", () => {
      sucio = false;
      window.location.reload();
    });
    caja.querySelector("[data-sobrescribir]").addEventListener("click", () => {
      version.value = version.dataset.nueva;
      caja.hidden = true;
      bloqueado = false;
      sucio = true;
      guardar();
    });
  }
})();
