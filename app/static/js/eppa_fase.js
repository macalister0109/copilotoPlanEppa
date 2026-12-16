// Aviso de horas de la fase (A03): bajo «Duración» de la sección B/C, recalcula mientras se escribe
// cuántas horas quedarían en la fase con esa duración. Las frases y el margen de ±2 h son los mismos
// de app/eppa/fases.py (`linea`); el servidor deja HF, la suma de las otras EPPA y el margen en data-*.
(function () {
  "use strict";

  // 13.71 → «13,71»; 44 → «44» (como `_n` en fases.py).
  function n(x) {
    return String(Math.round(x * 100) / 100).replace(".", ",");
  }

  function linea(texto, hf, otras, margen) {
    const valor = String(texto).trim();
    if (!/^\d+$/.test(valor) || Number(valor) < 1) return "";
    const duracion = Number(valor);
    const total = otras + duracion;
    if (total < hf - margen) return `Con ${duracion} h, quedarían ${n(hf - total)} h por planificar en la fase.`;
    if (total <= hf + margen) return `Con ${duracion} h, cubres la fase.`;
    return `Con ${duracion} h, te pasarías ${n(total - hf)} h de la fase.`;
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { linea }; // para los tests (Node)
  }
  if (typeof document === "undefined") return;

  const aviso = document.getElementById("duracion_horas-fase");
  const campo = document.getElementById("duracion_horas");
  const salida = document.getElementById("duracion_horas-linea");
  if (!aviso || !campo || !salida || !aviso.dataset.hf) return;
  const hf = Number(aviso.dataset.hf);
  const otras = Number(aviso.dataset.otras);
  const margen = Number(aviso.dataset.margen);
  campo.addEventListener("input", () => {
    salida.textContent = linea(campo.value, hf, otras, margen);
  });
})();
