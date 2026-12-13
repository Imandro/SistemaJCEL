/* Navegación entre vistas sin importar circularmente desde main.js. */

/** @type {((viewId: string) => void) | null} */
let handler = null;

/** @param {(viewId: string) => void} fn */
export function setNavigate(fn) {
  handler = fn;
}

/** @param {string} viewId */
export function navigate(viewId) {
  if (handler) handler(viewId);
}

/** Sucursal seleccionada en el header ("" = todas, solo admin). */
export function currentStore() {
  const el = document.getElementById("store-filter");
  return el ? el.value : "";
}
