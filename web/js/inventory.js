import { apiGet } from "./api.js";
import { CATEGORY_LABELS } from "./constants.js";

/**
 * @param {string} storeId
 * @param {HTMLElement} container
 * @param {HTMLElement} statusEl
 */
export async function renderInventoryStore(storeId, container, statusEl) {
  statusEl.textContent = "Cargando…";
  container.innerHTML = "";
  try {
    const products = await apiGet(
      `/api/products?store_id=${encodeURIComponent(storeId)}`
    );
    statusEl.textContent = `${products.length} artículos`;
    container.innerHTML = `
      <div class="table-responsive">
        <table class="table table-sm table-hover align-middle mb-0">
          <thead>
            <tr>
              <th>Nombre</th>
              <th>Categoría</th>
              <th>SKU</th>
              <th class="text-end">Precio</th>
              <th class="text-end">Stock</th>
            </tr>
          </thead>
          <tbody>
            ${products
              .map(
                (p) => `
              <tr>
                <td>${esc(p.name)}</td>
                <td><span class="badge text-bg-light">${esc(catLabel(p.category))}</span></td>
                <td class="font-monospace small">${esc(p.sku || "—")}</td>
                <td class="text-end">${fmtMoney(p.price)}</td>
                <td class="text-end">${p.stock_quantity}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
    if (!products.length) {
      container.innerHTML =
        '<p class="text-muted mb-0">Sin productos en esta sucursal.</p>';
    }
  } catch (e) {
    statusEl.textContent = "";
    container.innerHTML = `<div class="alert alert-danger">${esc(e.message)}</div>`;
  }
}

function catLabel(c) {
  return CATEGORY_LABELS[c] || c || "—";
}

function esc(s) {
  const d = document.createElement("div");
  d.textContent = s == null ? "" : String(s);
  return d.innerHTML;
}

function fmtMoney(n) {
  return new Intl.NumberFormat("es-NI", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n);
}
