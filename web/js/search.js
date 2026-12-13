import { apiGet } from "./api.js";
import { CATEGORY_LABELS } from "./constants.js";

/**
 * @param {(query: string, category: string) => void} onSearch
 * @param {number} [waitMs]
 */
export function attachSearchDebounced(onSearch, waitMs = 320) {
  /** @type {ReturnType<typeof setTimeout> | null} */
  let t = null;
  return function schedule() {
    if (t) clearTimeout(t);
    t = setTimeout(() => {
      t = null;
      const q = /** @type {HTMLInputElement} */ (document.getElementById("globalSearchInput"));
      const cat = /** @type {HTMLSelectElement} */ (
        document.getElementById("globalSearchCategory")
      );
      if (!q || !cat) return;
      onSearch(q.value.trim(), cat.value);
    }, waitMs);
  };
}

/**
 * @param {string} q
 * @param {string} category
 * @param {HTMLElement} container
 * @param {HTMLElement} statusEl
 */
export async function runSearch(q, category, container, statusEl) {
  statusEl.textContent = "Buscando…";
  container.innerHTML = "";

  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (category) params.set("category", category);
  const path = `/api/products${params.toString() ? `?${params}` : ""}`;

  try {
    const products = await apiGet(path);
    statusEl.textContent = `${products.length} resultado(s)`;

    if (!products.length) {
      container.innerHTML =
        '<p class="text-muted mb-0">Sin resultados. Pruebe otro término o categoría.</p>';
      return;
    }

    container.innerHTML = `
      <div class="table-responsive">
        <table class="table table-sm table-hover align-middle mb-0">
          <thead>
            <tr>
              <th>Nombre</th>
              <th>Sucursal</th>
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
                <td>${esc(p.store_id)}</td>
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
