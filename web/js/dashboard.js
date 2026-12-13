import { apiGet } from "./api.js";

let currentStats = null;
let periodBound = false;
let currencyBound = false;

function getActivePeriod() {
  const btn = document.querySelector("#period-selector .period-btn.active");
  return btn?.dataset?.period || "day";
}

function getSelectedCurrency() {
  const el = document.getElementById("currency-select");
  return el?.value || "NIO";
}

export async function loadDashboardStats(user) {
  const period = getActivePeriod();
  const currency = getSelectedCurrency();
  const stats = await apiGet(
    `/api/stats?period=${encodeURIComponent(period)}&display_currency=${encodeURIComponent(currency)}`
  );
  currentStats = stats;
  renderMainCards(stats, user);
  renderChart(stats);
  renderProductMargin(stats);
  bindLowStockClick();

  if (!periodBound) {
    periodBound = true;
    bindPeriodButtons(user);
  }

  if (!currencyBound) {
    currencyBound = true;
    const curEl = document.getElementById("currency-select");
    curEl?.addEventListener("change", async () => {
      await loadDashboardStats(user);
    });
  }
}

function renderMainCards(stats, user) {
  const el = document.getElementById("dashboard-cards");
  if (!el) return;
  el.innerHTML = `
    <div class="col-12 col-md-6 col-xl-3">
      <div class="card stat-card h-100"><div class="card-body">
        <div class="small text-muted">Ventas (${escapeHtml(stats.period_label)})</div>
        <div class="value text-jcel-primary">${money(stats.period_revenue)}</div>
        <div class="small text-muted">${stats.period_orders} orden(es)</div>
      </div></div>
    </div>
    <div class="col-12 col-md-6 col-xl-3">
      <div class="card stat-card h-100"><div class="card-body">
        <div class="small text-muted">Ventas totales</div>
        <div class="value text-jcel-primary">${money(stats.total_revenue)}</div>
        <div class="small text-muted">${stats.total_orders} órdenes / ${stats.total_items} ítems</div>
      </div></div>
    </div>
    <div class="col-12 col-md-6 col-xl-3">
      <div class="card stat-card h-100"><div class="card-body">
        <div class="small text-muted">Compras (costo) (${escapeHtml(stats.period_label)})</div>
        <div class="value">${money(stats.period_purchase_cost)}</div>
        <div class="small text-muted">Ticket prom.: ${money(stats.period_avg_ticket)}</div>
      </div></div>
    </div>
    <div class="col-12 col-md-6 col-xl-3">
      <div class="card stat-card h-100"><div class="card-body">
        <div class="small text-muted">Ganancia estimada (${escapeHtml(stats.period_label)})</div>
        <div class="value ${stats.period_estimated_profit >= 0 ? "text-success" : "text-danger"}">${money(stats.period_estimated_profit)}</div>
        <button id="low-stock-open-btn" type="button" class="btn btn-link p-0 small mt-1">
          Bajo stock (<=5): ${stats.low_stock_count}
        </button>
      </div></div>
    </div>
    <div class="col-12">
      <div class="card stat-card">
        <div class="card-body">
          <h3 class="h6 text-muted mb-3">Grafica de ventas vs compras vs ganancia</h3>
          <div id="stats-bars"></div>
          <div class="small text-muted mt-2">Sucursal: ${escapeHtml(user.store_id || "global")}</div>
        </div>
      </div>
    </div>
  `;
}

function renderChart(stats) {
  const el = document.getElementById("stats-bars");
  if (!el) return;
  const values = [
    { label: "Venta", v: stats.period_revenue, cls: "bg-primary" },
    { label: "Compra", v: stats.period_purchase_cost, cls: "bg-secondary" },
    { label: "Ganancia", v: Math.abs(stats.period_estimated_profit), cls: stats.period_estimated_profit >= 0 ? "bg-success" : "bg-danger" },
  ];
  const max = Math.max(...values.map((x) => x.v), 1);
  el.innerHTML = values
    .map(
      (x) => `
      <div class="mb-2">
        <div class="d-flex justify-content-between small"><span>${x.label}</span><span>${money(x.v)}</span></div>
        <div class="progress" role="progressbar" aria-label="${x.label}" aria-valuenow="${x.v}" aria-valuemin="0" aria-valuemax="${max}">
          <div class="progress-bar ${x.cls}" style="width: ${(x.v / max) * 100}%"></div>
        </div>
      </div>`
    )
    .join("");
}

function renderProductMargin(stats) {
  const select = document.getElementById("margin-product-select");
  const p1 = document.getElementById("margin-purchase");
  const p2 = document.getElementById("margin-sale");
  const p3 = document.getElementById("margin-profit");
  if (!select || !p1 || !p2 || !p3) return;
  const rows = stats.product_margins || [];
  select.innerHTML = `<option value="">Seleccione un producto...</option>` +
    rows.map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.name)}</option>`).join("");
  const refresh = () => {
    const id = select.value;
    const r = rows.find((x) => x.id === id);
    if (!r) {
      p1.textContent = "—"; p2.textContent = "—"; p3.textContent = "—";
      return;
    }
    p1.textContent = money(r.purchase_price);
    p2.textContent = money(r.sale_price);
    p3.textContent = money(r.unit_profit);
    p3.className = `value ${r.unit_profit >= 0 ? "text-success" : "text-danger"}`;
  };
  select.onchange = refresh;
  refresh();
}

function bindLowStockClick() {
  const btn = document.getElementById("low-stock-open-btn");
  const body = document.getElementById("lowStockModalBody");
  const count = document.getElementById("lowStockCount");
  if (!btn || !body || !count) return;
  btn.onclick = () => {
    const rows = (currentStats && currentStats.low_stock_products) || [];
    count.textContent = String(rows.length);
    body.innerHTML = rows.length
      ? `<div class="table-responsive"><table class="table table-sm"><thead><tr><th>Producto</th><th>Sucursal</th><th>Stock</th><th>SKU</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td>${escapeHtml(r.name)}</td><td>${escapeHtml(r.store_id)}</td><td class="text-danger fw-bold">${r.stock_quantity}</td><td>${escapeHtml(r.sku || "—")}</td></tr>`).join("")}
      </tbody></table></div>`
      : `<p class="text-muted mb-0">No hay productos bajo stock.</p>`;
    const Modal = window.bootstrap?.Modal;
    if (Modal) new Modal(document.getElementById("lowStockModal")).show();
  };
}

function bindPeriodButtons(user) {
  const container = document.getElementById("period-selector");
  if (!container) return;
  container.querySelectorAll(".period-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      container.querySelectorAll(".period-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      await loadDashboardStats(user);
    });
  });
}

function money(v) {
  const cur = currentStats?.display_currency || "NIO";
  const symbol = cur === "USD" ? "$" : "C$";
  const n = v == null ? 0 : v;
  const formatted = new Intl.NumberFormat("es-NI", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n || 0);
  return `${symbol}${formatted}`;
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s == null ? "" : String(s);
  return d.innerHTML;
}
