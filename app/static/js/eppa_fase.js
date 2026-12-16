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
    // Como app/horas.py (`leer`): coma o punto, hasta 2 decimales, mayor que 0 y hasta 200.
    const valor = String(texto).trim();
    if (!/^\d{1,3}([.,]\d{1,2})?$/.test(valor)) return "";
    const duracion = Number(valor.replace(",", "."));
    if (!(duracion > 0 && duracion <= 200)) return "";
    const total = otras + duracion;
    if (total < hf - margen) return `Con ${n(duracion)} h, quedarían ${n(hf - total)} h por planificar en la fase.`;
    if (total <= hf + margen) return `Con ${n(duracion)} h, cubres la fase.`;
    return `Con ${n(duracion)} h, te pasarías ${n(total - hf)} h de la fase.`;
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
