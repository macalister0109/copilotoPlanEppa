// Barra de pasos de la EPPA (T35): en el celular no caben todas las píldoras, así que al abrir
// una sección se desplaza la barra (solo ella, no la página) para dejar el paso actual a la vista.
document.querySelectorAll(".pasos").forEach((barra) => {
  const actual = barra.querySelector('[aria-current="step"]');
  if (!actual || barra.scrollWidth <= barra.clientWidth) return;
  const item = actual.closest("li");
  barra.scrollLeft = item.offsetLeft - (barra.clientWidth - item.offsetWidth) / 2;
});
