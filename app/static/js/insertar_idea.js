// Llevar una idea al campo (R02): «Reemplazar», «Agregar al final» y «Deshacer» bajo las ideas del copiloto.
// - Nada se inserta sin el clic del docente.
// - Escribe en el campo del formulario y dispara `input`: guarda el autoguardado de siempre (autoguardado.js),
//   con version_edicion y CSRF. No hay otro camino a la base de datos.
// - «Deshacer» vuelve atrás paso a paso mientras siga en la sección (la pila vive en memoria).
// Solo .value y textContent: lo que viene de la IA nunca se interpreta como HTML.
(function () {
  "use strict";

  // Nuevo valor del campo. `sep`: «\n\n» en un área, « » en una línea. `maximo`: largo máximo (0 = sin límite).
  // Devuelve {valor, cambio, aviso}; con cambio = false, el campo queda igual.
  function insertar(actual, idea, modo, sep, maximo) {
    actual = actual || "";
    idea = String(idea || "").trim();
    let valor;
    if (modo === "reemplazar") {
      if (actual === idea) return { valor: actual, cambio: false, aviso: "El campo ya tiene esa idea." };
      valor = idea;
    } else {
      const base = actual.replace(/\s+$/, "");
      if (idea && base.endsWith(idea)) {
        return { valor: actual, cambio: false, aviso: "Esa idea ya está al final del campo." };
      }
      valor = base ? base + sep + idea : idea;
    }
    if (maximo > 0 && valor.length > maximo) {
      return { valor: actual, cambio: false,
               aviso: `La idea no cabe: el campo admite máximo ${maximo} caracteres.` };
    }
    return { valor: valor, cambio: true,
             aviso: modo === "reemplazar" ? "Listo: reemplazaste el texto del campo. Puedes deshacer."
                                          : "Listo: agregaste la idea al final del campo. Puedes deshacer." };
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { insertar }; // para los tests (Node)
  }
  if (typeof document === "undefined") return;
  window.insertarIdea = insertar; // W01: repartir_ia.js usa la misma regla (sin duplicar, máximo del campo)

  function preparar(bloque) {
    if (bloque.dataset.listo) return;
    bloque.dataset.listo = "1";
    // W09e: con «Llevar a», el destino es el campo elegido en ese momento.
    const selector = bloque.querySelector("[data-ia-destino-campo]");
    function editable(id) {
      const c = document.getElementById(id);
      return c && !c.disabled && !c.readOnly ? c : null;
    }
    function destino() {
      const id = selector ? selector.value : bloque.dataset.iaDestino;
      const nombre = selector ? selector.options[selector.selectedIndex].textContent
                              : (bloque.dataset.iaNombre || "el campo");
      return { campo: editable(id), nombre: nombre };
    }
    if (!destino().campo) return; // EPPA cerrada o sin permiso: no se ofrece
    const estado = bloque.querySelector("[data-ia-estado]");
    const deshacer = bloque.querySelector("[data-ia-deshacer]");
    const pila = []; // {campo, nombre, valor}: cada paso recuerda su propio campo

    function escribir(campo, valor) {
      campo.value = valor;
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    }

    bloque.addEventListener("click", function (ev) {
      const boton = ev.target.closest("[data-ia-insertar]");
      if (!boton) return;
      const d = destino();
      if (!d.campo) {
        estado.textContent = "Ese campo no se puede editar.";
        return;
      }
      const area = d.campo.tagName === "TEXTAREA";
      const r = insertar(d.campo.value, boton.dataset.iaTexto, boton.dataset.iaInsertar,
                         area ? "\n\n" : " ", d.campo.maxLength > 0 ? d.campo.maxLength : 0);
      if (r.cambio) {
        pila.push({ campo: d.campo, nombre: d.nombre, valor: d.campo.value });
        escribir(d.campo, r.valor);
        deshacer.hidden = false;
      }
      estado.textContent = r.aviso.replace("del campo", "de «" + d.nombre + "»");
    });

    deshacer.addEventListener("click", function () {
      const paso = pila.pop();
      if (!paso) return;
      escribir(paso.campo, paso.valor);
      deshacer.hidden = pila.length === 0;
      estado.textContent = "Deshecho: «" + paso.nombre + "» volvió a como estaba.";
      if (deshacer.hidden) paso.campo.focus(); // el botón desaparece: el foco no se pierde
    });

    bloque.hidden = false;
  }

  document.querySelectorAll("section.llevar-idea[data-ia-destino]").forEach(preparar);
})();
