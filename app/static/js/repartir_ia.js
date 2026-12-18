// Propuesta para toda la sección (W01, W09b): lleva cada parte de la respuesta a su campo (BC, H, D, V, G, ELM), marca
// las casillas propuestas (D, G: «Marcar estas», que nunca desmarca) o agrega una fila (I, J, K).
// - Nada se inserta sin el clic del docente. «Llevar todo» lleva todas las partes con un solo «Deshacer».
// - Las filas solo se agregan al final (o reemplazan la fila elegida): nunca se borra una fila existente.
// - Escribe en el formulario de la sección y dispara `input`: guarda el autoguardado de siempre (autoguardado.js),
//   con version_edicion y CSRF. No hay otro camino a la base de datos.
// Solo .value y textContent: lo que viene de la IA nunca se interpreta como HTML.
(function () {
  "use strict";

  const INDICE = /^([a-z_]+)-(\d+)$/;
  const BORRAR = /^borrar:(\d+)$/;

  // «descripcion-3» → «descripcion-7»; «borrar:3» → «borrar:7»; lo demás queda igual.
  function renombrar(nombre, nuevo) {
    if (INDICE.test(nombre || "")) return nombre.replace(INDICE, "$1-" + nuevo);
    if (BORRAR.test(nombre || "")) return "borrar:" + nuevo;
    return nombre;
  }

  // El índice para una fila nueva: uno más que el mayor de los nombres del formulario («texto-4» → 5).
  function siguienteIndice(nombres) {
    let mayor = -1;
    nombres.forEach(function (n) {
      const m = INDICE.exec(n || "");
      if (m) mayor = Math.max(mayor, Number(m[2]));
    });
    return mayor + 1;
  }

  // Si los valores de una fila están todos vacíos (la fila en blanco que trae la sección sin filas).
  function vacia(valores) {
    return Object.keys(valores).every(function (k) { return !String(valores[k] || "").trim(); });
  }

  // Las casillas ({value, checked}) que hay que marcar: las propuestas que están en el formulario y aún sin marcar.
  function porMarcar(casillas, opciones) {
    return casillas.filter(function (c) { return !c.checked && opciones.indexOf(c.value) >= 0; })
                   .map(function (c) { return c.value; });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { renombrar, siguienteIndice, vacia, porMarcar }; // para los tests (Node)
  }
  if (typeof document === "undefined") return;

  const insertar = window.insertarIdea; // de insertar_idea.js (se carga antes)
  const form = document.querySelector("form[data-autoguardado]");
  const bloque = document.querySelector("section[data-ia-repartir]");
  if (!bloque || !form || !insertar || form.querySelector("fieldset[disabled]")) return;

  const estado = bloque.querySelector("[data-ia-estado]");
  const deshacer = bloque.querySelector("[data-ia-deshacer]");
  const pila = []; // grupos de acciones; cada acción sabe deshacerse

  function avisarCambio(el) {
    (el || form).dispatchEvent(new Event("input", { bubbles: true }));
  }

  // --- Campos (V) ---

  function llevarCampo(boton, modo) {
    const campo = document.getElementById(boton.dataset.iaCampo);
    if (!campo || campo.disabled || campo.readOnly) return { aviso: "Ese campo no se puede editar." };
    const r = insertar(campo.value, boton.dataset.iaTexto, modo, "\n\n", campo.maxLength > 0 ? campo.maxLength : 0);
    const nombre = "«" + (boton.dataset.iaNombre || "el campo") + "»";
    const aviso = r.aviso.replace("del campo", "de " + nombre);
    if (!r.cambio) return { aviso: aviso };
    const antes = campo.value;
    campo.value = r.valor;
    avisarCambio(campo);
    return { aviso: aviso, accion: function () { campo.value = antes; avisarCambio(campo); } };
  }

  // --- Casillas (D, G) ---

  function marcarCasillas(boton) {
    let opciones;
    try {
      opciones = JSON.parse(boton.dataset.iaOpciones || "[]");
    } catch (e) {
      opciones = [];
    }
    const casillas = Array.prototype.filter.call(form.querySelectorAll('input[type="checkbox"]'), function (c) {
      return c.name === boton.dataset.iaCampo && !c.disabled;
    });
    const valores = porMarcar(casillas, opciones);
    const nombre = "«" + (boton.dataset.iaNombre || "la sección") + "»";
    if (!valores.length) return { aviso: "Esas casillas ya estaban marcadas en " + nombre + "." };
    const marcadas = casillas.filter(function (c) { return valores.indexOf(c.value) >= 0; });
    function poner(valor) {
      marcadas.forEach(function (c) {
        c.checked = valor;
        c.dispatchEvent(new Event("change", { bubbles: true }));
      });
      avisarCambio(marcadas[0]);
    }
    poner(true);
    return { aviso: "Listo: marcaste " + marcadas.length + " en " + nombre + ". Puedes deshacer.",
             accion: function () { poner(false); } };
  }

  // --- Filas (I, J, K) ---

  function filas() {
    return Array.prototype.slice.call(form.querySelectorAll("li.fila-lista"));
  }

  function indiceDe(li) {
    const id = li.querySelector('input[name^="id-"]');
    return id ? id.name.slice(3) : null;
  }

  function campoDe(li, clave) {
    return li.querySelector('[name="' + clave + "-" + indiceDe(li) + '"]');
  }

  function leerFila(li, claves) {
    const v = {};
    claves.forEach(function (k) { const c = campoDe(li, k); v[k] = c ? c.value : ""; });
    return v;
  }

  function escribirFila(li, valores) {
    Object.keys(valores).forEach(function (k) {
      const c = campoDe(li, k);
      if (!c) return;
      let valor = valores[k] == null ? "" : String(valores[k]);
      if (c.tagName === "SELECT" && !Array.prototype.some.call(c.options, function (o) { return o.value === valor; })) {
        valor = ""; // una opción que ya no está (otra meta, otro instrumento): queda «Elige…»
      }
      c.value = valor;
    });
    avisarCambio(li.querySelector("textarea, input, select"));
  }

  // Copia la última fila con un índice nuevo, sin valores, sin id y sin enlaces propios (instrumento, avisos).
  function filaNueva() {
    const todas = filas();
    const modelo = todas[todas.length - 1];
    const nuevo = siguienteIndice(Array.prototype.map.call(form.elements, function (e) { return e.name; }));
    const li = modelo.cloneNode(true);
    li.removeAttribute("id");
    li.querySelectorAll("a, .text-warning-emphasis").forEach(function (e) { e.remove(); });
    li.querySelectorAll("[name], [id], label[for], button[value]").forEach(function (e) {
      if (e.name) e.name = renombrar(e.name, nuevo);
      if (e.id) e.id = renombrar(e.id, nuevo);
      if (e.htmlFor) e.htmlFor = renombrar(e.htmlFor, nuevo);
      if (e.tagName === "BUTTON" && e.value) e.value = renombrar(e.value, nuevo);
    });
    li.querySelectorAll("input, textarea").forEach(function (e) { e.value = ""; });
    li.querySelectorAll("select").forEach(function (e) { e.selectedIndex = 0; });
    const titulo = li.querySelector("h3");
    if (titulo) titulo.textContent = titulo.textContent.replace(/\d+\s*$/, String(todas.length + 1));
    li.querySelectorAll(".visually-hidden").forEach(function (e) {
      e.textContent = e.textContent.replace(/\d+\s*$/, String(todas.length + 1));
    });
    modelo.parentNode.appendChild(li);
    return li;
  }

  function agregarFila(valores) {
    const todas = filas();
    if (!todas.length) return { aviso: "No encontré las filas de la sección." };
    const ultima = todas[todas.length - 1];
    const idUltima = ultima.querySelector('input[name^="id-"]');
    // La fila en blanco de una sección sin filas se usa en vez de crear otra.
    if (idUltima && !idUltima.value && vacia(leerFila(ultima, Object.keys(valores)))) {
      escribirFila(ultima, valores);
      return { aviso: "Listo: llenaste la fila en blanco. Puedes deshacer.", accion: function () {
        const limpio = {};
        Object.keys(valores).forEach(function (k) { limpio[k] = ""; });
        escribirFila(ultima, limpio);
      } };
    }
    const li = filaNueva();
    escribirFila(li, valores);
    return { aviso: "Listo: agregaste una fila al final. Puedes deshacer.", accion: function () {
      li.remove();
      avisarCambio();
    } };
  }

  function reemplazarFila(valores, indice) {
    const id = form.querySelector('input[name="id-' + indice + '"]');
    const li = id ? id.closest("li.fila-lista") : null;
    if (!li) return { aviso: "Esa fila ya no está en la sección." };
    const antes = leerFila(li, Object.keys(valores));
    escribirFila(li, valores);
    return { aviso: "Listo: reemplazaste la fila. Puedes deshacer.", accion: function () { escribirFila(li, antes); } };
  }

  // --- Botones ---

  function hacer(acciones, aviso) {
    if (acciones.length) {
      pila.push(acciones);
      deshacer.hidden = false;
    }
    estado.textContent = aviso;
  }

  function valoresDe(boton) {
    try {
      return JSON.parse(boton.dataset.iaFila || "{}");
    } catch (e) {
      return {};
    }
  }

  bloque.addEventListener("click", function (ev) {
    const boton = ev.target.closest("[data-ia-insertar], [data-ia-llevar-todo]");
    if (!boton) return;
    let r;
    if (boton.hasAttribute("data-ia-llevar-todo")) {
      const acciones = [];
      bloque.querySelectorAll('[data-ia-insertar="agregar"], [data-ia-insertar="fila"], [data-ia-insertar="marcar"]')
        .forEach(function (b) {
        const modo = b.dataset.iaInsertar;
        const x = modo === "fila" ? agregarFila(valoresDe(b))
                : modo === "marcar" ? marcarCasillas(b) : llevarCampo(b, "agregar");
        if (x.accion) acciones.push(x.accion);
      });
      hacer(acciones, acciones.length ? "Listo: llevaste " + acciones.length + " parte" + (acciones.length === 1 ? "" : "s")
                                        + ". Un solo «Deshacer» las quita todas."
                                      : "Todo ya estaba en la sección.");
      return;
    }
    const modo = boton.dataset.iaInsertar;
    if (modo === "fila") {
      r = agregarFila(valoresDe(boton));
    } else if (modo === "marcar") {
      r = marcarCasillas(boton);
    } else if (modo === "reemplazar-fila") {
      const destino = boton.closest("[data-ia-botones]").querySelector("[data-ia-fila-destino]");
      r = reemplazarFila(valoresDe(boton), destino ? destino.value : "");
    } else {
      r = llevarCampo(boton, modo);
    }
    hacer(r.accion ? [r.accion] : [], r.aviso);
  });

  deshacer.addEventListener("click", function () {
    const grupo = pila.pop();
    if (!grupo) return;
    grupo.slice().reverse().forEach(function (accion) { accion(); });
    deshacer.hidden = pila.length === 0;
    estado.textContent = "Deshecho: la sección volvió a como estaba antes de ese paso.";
    if (deshacer.hidden) bloque.querySelector("[data-ia-llevar-todo]").focus(); // el botón desaparece
  });

  bloque.querySelectorAll("[data-ia-botones]").forEach(function (b) { b.hidden = false; });
})();
