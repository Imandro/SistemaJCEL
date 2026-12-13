/* Venta (POS), recargas e historial de ventas. */

import { apiQuery, apiPost, apiGet, apiDelete } from "../api.js";
import { navigate, currentStore } from "../nav.js";
import {
  esc,
  fmtMoney,
  fmtDate,
  toast,
  openSheet,
  closeSheet,
  statusBadge,
  ORDER_STATUS,
  debounce,
} from "../ui.js";
import { scanCode } from "../scanner.js";
import { getUser } from "../auth.js";

/** @type {{product: object, device?: object, qty: number, price: number}[]} */
let cart = [];

const PACKAGES = {
  Tigo: ["MEGA1", "MEGA2", "MEGA4", "MEGA6", "MEGA7", "MEGA15", "Recarga General", "Recarga Saldo"],
  Claro: ["TODO1", "TODO2", "TODO3", "TODO4", "TODO5", "TODO8", "Recarga General", "Recarga Saldo"],
};

/* ------------------------------------------------------------------ */
/* POS                                                                 */
/* ------------------------------------------------------------------ */

/** Añade un producto (ya resuelto) al carrito de venta. */
export function addProductToCart(product, qty = 1, device = null) {
  const inCart = cart.find(
    (l) =>
      l.product.id === product.id &&
      (device ? l.device?.id === device.id : !l.device)
  );
  if (device && cart.some((l) => l.device?.id === device.id)) {
    toast("Este telefono ya esta en el carrito", "err");
    return false;
  }
  const available = Number(product.stock_quantity || 0);
  const already = cart
    .filter((l) => l.product.id === product.id)
    .reduce((sum, l) => sum + l.qty, 0);
  if (!device && available < 9000 && already + qty > available) {
    toast(`Sin stock para ${product.name} (disponible: ${available})`, "err");
    return false;
  }
  if (inCart) {
    inCart.qty += qty;
  } else {
    cart.push({
      product,
      device: device || undefined,
      qty,
      price: Number(device?.sale_price ?? product.price ?? 0),
    });
  }
  renderCart();
  return true;
}

function cartTotal() {
  return cart.reduce((sum, line) => sum + line.qty * Number(line.price || 0), 0);
}

function renderCart() {
  const wrap = document.getElementById("pos-cart");
  const bar = document.getElementById("pos-cart-bar");
  if (!wrap) return;

  if (!cart.length) {
    wrap.innerHTML = '<div class="empty">Carrito vacío. Busca o escanea un producto.</div>';
  } else {
    wrap.innerHTML = cart
      .map(
        (line, i) => `
      <div class="cart-line" data-idx="${i}">
        <div class="grow">
          <div class="title" style="font-weight:700">${esc(line.product.name)}</div>
          <div class="sub">${esc(line.device?.imei1 || line.product.sku || line.product.barcode || "")}${line.device ? ` | ${esc(line.device.battery_health == null ? "" : `${line.device.battery_health}%`)}` : ""}</div>
        </div>
        <div class="qty-stepper">
          <button type="button" data-act="dec" aria-label="Quitar">−</button>
          <span class="qty">${line.qty}</span>
          <button type="button" data-act="inc" aria-label="Aumentar" ${line.device ? "disabled" : ""}>+</button>
        </div>
        <input class="line-price" inputmode="decimal" value="${line.price}" data-act="price" aria-label="Precio" />
        <button type="button" class="icon-btn bordered" data-act="del" aria-label="Eliminar">×</button>
      </div>`
      )
      .join("");
  }

  const totalEl = document.getElementById("pos-total");
  if (totalEl) totalEl.textContent = fmtMoney(cartTotal());
  const checkout = /** @type {HTMLButtonElement} */ (document.getElementById("pos-checkout-btn"));
  if (checkout) checkout.disabled = cart.length === 0;
  if (bar) bar.style.display = cart.length ? "flex" : "none";
}

async function searchProducts(term) {
  const box = document.getElementById("pos-suggestions");
  if (!box) return;
  const q = (term || "").trim();
  if (q.length < 2) {
    box.innerHTML = "";
    return;
  }
  try {
    const rows = await apiQuery("/api/products", { q, store_id: currentStore() });
    if (!rows.length) {
      box.innerHTML = '<div class="empty">Sin resultados</div>';
      return;
    }
    box.innerHTML = rows
      .slice(0, 6)
      .map(
        (p) => `
      <button type="button" class="card-row" data-add="${esc(p.id)}">
        <div class="grow">
          <div class="title">${esc(p.name)}</div>
          <div class="sub">${esc(p.sku || p.barcode || "")} · stock ${p.stock_quantity}</div>
        </div>
        <span class="amount">${fmtMoney(p.price)}</span>
      </button>`
      )
      .join("");
  } catch (e) {
    toast(e.message || "Error buscando", "err");
  }
}

async function resolveCodeToProduct(code) {
  try {
    const hit = await apiQuery("/api/lookup", { code });
    if (hit.product) {
      addProductToCart(hit.product);
      toast(`Añadido: ${hit.product.name}`, "ok");
      return;
    }
    if (hit.device) {
      if (hit.device.status !== "available") {
        toast(`Equipo no disponible: ${hit.device.status}`, "err");
        return;
      }
      const product = await apiGet(`/api/products/${hit.device.product_id}`);
      if (addProductToCart(product, 1, hit.device)) {
        toast(`Añadido: ${hit.device.product_name || product.name}`, "ok");
      }
      return;
    }
    if (hit.portability) {
      toast(`Número portado: ${hit.portability.phone_number}`, "");
      return;
    }
    toast(`Código no encontrado: ${code}`, "err");
  } catch (e) {
    toast(e.message || "Error", "err");
  }
}

async function checkout() {
  if (!cart.length) return;
  const user = getUser();
  const html = `
    <form id="checkout-form" class="card-form">
      <div class="row g-2">
        <div class="col-12">
          <label class="form-label">Cliente</label>
          <input class="form-control" id="co-customer" placeholder="Nombre del cliente" value="" />
        </div>
        <div class="col-6">
          <label class="form-label">Pago</label>
          <select class="form-select" id="co-payment">
            <option>Efectivo</option><option>Tarjeta</option><option>Transferencia</option>
          </select>
        </div>
        <div class="col-6">
          <label class="form-label">Vendedor</label>
          <input class="form-control" id="co-seller" value="${esc(user?.full_name || user?.username || "")}" />
        </div>
        <div class="col-12">
          <div class="d-flex justify-content-between fw-bold mb-2">
            <span>Total</span><span>${fmtMoney(cartTotal())}</span>
          </div>
          <button type="submit" class="btn btn-primary btn-lg w-100">Confirmar venta</button>
        </div>
      </div>
    </form>`;

  openSheet("Cobrar venta", html, null, (body) => {
    body.querySelector("#checkout-form")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const btn = /** @type {HTMLButtonElement} */ (ev.target.querySelector("button[type=submit]"));
      if (btn) btn.disabled = true;
      const payload = {
        customer_name: body.querySelector("#co-customer")?.value || "Cliente",
        payment_method: body.querySelector("#co-payment")?.value || "Efectivo",
        seller_name: body.querySelector("#co-seller")?.value || null,
        is_repair: false,
        status: "completed",
        currency: "NIO",
        store_id: currentStore() || null,
        items: cart.map((l) => ({
          product_id: l.product.id,
          device_unit_id: l.device?.id || null,
          quantity: l.qty,
          unit_price: Number(l.price || 0),
        })),
      };
      try {
        const res = await apiPost("/api/orders", payload);
        cart = [];
        renderCart();
        closeSheet();
        toast(`Venta registrada · ${fmtMoney(res.total_amount)}`, "ok");
        navigate("sales");
        switchSeg("history");
        renderHistory();
      } catch (e) {
        toast(e.message || "No se pudo registrar", "err");
        if (btn) btn.disabled = false;
      }
    });
  });
}

/* ------------------------------------------------------------------ */
/* Recargas                                                            */
/* ------------------------------------------------------------------ */

function fillPackages() {
  const op = /** @type {HTMLSelectElement} */ (document.getElementById("rc-operator"));
  const pkg = /** @type {HTMLSelectElement} */ (document.getElementById("rc-package"));
  if (!op || !pkg) return;
  pkg.innerHTML = (PACKAGES[op.value] || [])
    .map((p) => `<option>${esc(p)}</option>`)
    .join("");
}

async function submitRecharge(ev) {
  ev.preventDefault();
  const body = {
    operator: /** @type {HTMLSelectElement} */ (document.getElementById("rc-operator"))?.value,
    package_name: /** @type {HTMLSelectElement} */ (document.getElementById("rc-package"))?.value,
    phone: /** @type {HTMLInputElement} */ (document.getElementById("rc-phone"))?.value,
    unit_price: Number(
      (/** @type {HTMLInputElement} */ (document.getElementById("rc-price"))?.value || "0")
        .replace(",", ".")
    ),
    currency: /** @type {HTMLSelectElement} */ (document.getElementById("rc-currency"))?.value,
    payment_method: /** @type {HTMLSelectElement} */ (document.getElementById("rc-payment"))?.value,
    seller_name: /** @type {HTMLInputElement} */ (document.getElementById("rc-seller"))?.value || null,
    store_id: currentStore() || null,
  };
  try {
    await apiPost("/api/recharges", body);
    toast("Recarga registrada", "ok");
    const phone = /** @type {HTMLInputElement} */ (document.getElementById("rc-phone"));
    const price = /** @type {HTMLInputElement} */ (document.getElementById("rc-price"));
    if (phone) phone.value = "";
    if (price) price.value = "";
    renderRecharges();
  } catch (e) {
    toast(e.message || "No se pudo registrar", "err");
  }
}

async function renderRecharges() {
  const wrap = document.getElementById("recharge-list");
  if (!wrap) return;
  wrap.innerHTML = '<div class="empty">Cargando…</div>';
  try {
    const rows = await apiQuery("/api/recharges", { store_id: currentStore() });
    if (!rows.length) {
      wrap.innerHTML = '<div class="empty">Aún no hay recargas</div>';
      return;
    }
    wrap.innerHTML = rows
      .slice(0, 40)
      .map(
        (r) => `
      <div class="card-row">
        <div class="grow">
          <div class="title">${esc(r.package_name || "Recarga")}</div>
          <div class="sub">${esc(r.phone_number || "")} · ${fmtDate(r.created_at)}${r.seller_name ? " · " + esc(r.seller_name) : ""}</div>
        </div>
        <span class="amount">${fmtMoney(r.amount, r.currency)}</span>
      </div>`
      )
      .join("");
  } catch (e) {
    wrap.innerHTML = `<div class="empty">${esc(e.message || "Error")}</div>`;
  }
}

/* ------------------------------------------------------------------ */
/* Historial                                                           */
/* ------------------------------------------------------------------ */

let saleStatusFilter = "";
let saleSearch = "";

async function renderHistory() {
  const wrap = document.getElementById("sale-history");
  if (!wrap) return;
  wrap.innerHTML = '<div class="empty">Cargando…</div>';
  try {
    const rows = await apiQuery("/api/orders", {
      kind: "sales",
      store_id: currentStore(),
      status: saleStatusFilter,
      q: saleSearch,
    });
    if (!rows.length) {
      wrap.innerHTML = '<div class="empty">Sin ventas registradas</div>';
      return;
    }
    wrap.innerHTML = rows
      .map(
        (o) => `
      <button type="button" class="card-row" data-order="${esc(o.id)}">
        <div class="grow">
          <div class="title">${esc(o.customer_name)}</div>
          <div class="sub">${fmtDate(o.created_at)} · ${esc(o.items?.[0]?.custom_name || (o.items?.length ? "ítems" : "sin ítems"))}${o.items?.length > 1 ? ` +${o.items.length - 1}` : ""}</div>
        </div>
        <div class="text-end">
          <div class="amount">${fmtMoney(o.total_amount, o.currency)}</div>
          ${statusBadge(o.status, ORDER_STATUS)}
        </div>
      </button>`
      )
      .join("");
  } catch (e) {
    wrap.innerHTML = `<div class="empty">${esc(e.message || "Error")}</div>`;
  }
}

function openOrderSheet(orderId) {
  apiQuery("/api/orders", { kind: "all", store_id: currentStore() })
    .then((rows) => {
      const o = rows.find((x) => x.id === orderId);
      if (!o) {
        toast("Orden no encontrada", "err");
        return;
      }
      const itemsHtml = (o.items || [])
        .map(
          (it) => `
        <div class="card-row">
          <div class="grow">
            <div class="title">${esc(it.custom_name || "Ítem")}</div>
            <div class="sub">x${it.quantity} · ${fmtMoney(it.unit_price)}${it.imei_serial ? " · IMEI " + esc(it.imei_serial) : ""}</div>
          </div>
        </div>`
        )
        .join("");

      const user = getUser();
      const statusBtns = ["pending", "repair_in_progress", "ready_to_deliver", "completed", "cancelled"]
        .filter((s) => s !== o.status)
        .map(
          (s) =>
            `<button type="button" class="btn btn-outline-secondary" data-status="${s}">${ORDER_STATUS[s].label}</button>`
        )
        .join("");

      const balance = Math.max(0, Number(o.total_amount || 0) - Number(o.advance_payment || 0));
      openSheet(
        `Venta ${o.id.slice(0, 8).toUpperCase()}`,
        `
        <div class="detail-grid">
          <div><div class="k">Cliente</div><div class="v">${esc(o.customer_name)}</div></div>
          <div><div class="k">Fecha</div><div class="v">${fmtDate(o.created_at)}</div></div>
          <div><div class="k">Total</div><div class="v">${fmtMoney(o.total_amount, o.currency)}</div></div>
          <div><div class="k">Anticipo / saldo</div><div class="v">${fmtMoney(o.advance_payment || 0, o.currency)} / <strong>${fmtMoney(balance, o.currency)}</strong></div></div>
          <div><div class="k">Pago</div><div class="v">${esc(o.payment_method || "—")}</div></div>
          <div><div class="k">Estado</div><div class="v">${statusBadge(o.status, ORDER_STATUS)}</div></div>
          <div><div class="k">Sucursal</div><div class="v">${esc(o.store_id)}</div></div>
        </div>
        <div class="action-row">
          <a class="btn btn-outline-primary" href="/api/orders/${o.id}/ticket" target="_blank" rel="noopener">Ticket / imprimir</a>
        </div>
        <div class="card-form mt-2">
          <label class="form-label">Registrar anticipo / pago (monto total abonado)</label>
          <div class="d-flex gap-2">
            <input class="form-control" id="pay-amount" inputmode="decimal" value="${Number(o.advance_payment || 0)}" />
            <button type="button" class="btn btn-primary" id="pay-save">Guardar</button>
          </div>
        </div>
        <h3 class="section-title">Ítems</h3>
        <div class="list">${itemsHtml || '<div class="empty">Sin ítems</div>'}</div>
        <div class="section-title">Cambiar estado</div>
        <div class="action-row">${statusBtns}</div>
        ${
          user?.role === "admin"
            ? `<div class="action-row"><button type="button" class="btn btn-outline-danger" data-delete>Eliminar venta</button></div>`
            : ""
        }
        `,
        null,
        (body) => {
          body.querySelector("#pay-save")?.addEventListener("click", async () => {
            const raw = body.querySelector("#pay-amount")?.value || "0";
            const amount = Number(String(raw).replace(",", "."));
            if (Number.isNaN(amount) || amount < 0) { toast("Monto inválido", "err"); return; }
            try {
              await apiPost(`/api/orders/${o.id}/payment`, { advance_payment: amount });
              toast("Pago actualizado", "ok");
              closeSheet();
              renderHistory();
            } catch (e) { toast(e.message || "Error", "err"); }
          });
          body.querySelectorAll("[data-status]").forEach((btn) => {
            btn.addEventListener("click", async () => {
              try {
                await apiPost(`/api/orders/${o.id}/status`, { status: btn.dataset.status });
                toast("Estado actualizado", "ok");
                closeSheet();
                renderHistory();
              } catch (e) {
                toast(e.message || "Error", "err");
              }
            });
          });
          body.querySelector("[data-delete]")?.addEventListener("click", async () => {
            if (!window.confirm("¿Eliminar esta venta? El stock volverá al inventario.")) return;
            try {
              await apiDelete(`/api/orders/${o.id}`);
              toast("Venta eliminada", "ok");
              closeSheet();
              renderHistory();
            } catch (e) {
              toast(e.message || "Error", "err");
            }
          });
        }
      );
    })
    .catch((e) => toast(e.message || "Error", "err"));
}

/* ------------------------------------------------------------------ */
/* Pestañas / wiring                                                   */
/* ------------------------------------------------------------------ */

function switchSeg(seg) {
  document.querySelectorAll("#sales-tabs .seg").forEach((b) => {
    b.classList.toggle("active", b.dataset.seg === seg);
  });
  document.querySelectorAll("[data-seg-panel]").forEach((p) => {
    p.classList.toggle("d-none", p.getAttribute("data-seg-panel") !== seg);
  });
  if (seg === "recharge") renderRecharges();
  if (seg === "history") renderHistory();
}

function wireExport() {
  document.getElementById("export-recharges-btn")?.addEventListener("click", () => {
    const params = new URLSearchParams();
    const store = document.getElementById("store-filter")?.value || "";
    if (store) params.set("store_id", store);
    window.location.href = "/api/export/recharges.csv?" + params.toString();
  });
  document.getElementById("export-sales-btn")?.addEventListener("click", () => {
    const params = new URLSearchParams();
    const store = document.getElementById("store-filter")?.value || "";
    if (store) params.set("store_id", store);
    const base = "/api/export/orders.csv?kind=sales";
    window.location.href = base + (base.includes("?") ? "&" : "?") + params.toString();
  });
}

let wired = false;

export function wireSales() {
  if (wired) return;
  wired = true;
  wireExport();

  document.getElementById("sales-tabs")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest(".seg");
    if (btn) switchSeg(btn.dataset.seg);
  });

  const posSearch = /** @type {HTMLInputElement} */ (document.getElementById("pos-search"));
  posSearch?.addEventListener("input", debounce(() => searchProducts(posSearch.value), 280));

  document.getElementById("pos-suggestions")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-add]");
    if (!btn) return;
    const id = btn.getAttribute("data-add");
    // Detalle completo (stock incluido) para validar el carrito.
    apiGet(`/api/products/${id}`)
      .then((p) => {
        addProductToCart(p);
        const box = document.getElementById("pos-suggestions");
        if (box) box.innerHTML = "";
        if (posSearch) posSearch.value = "";
      })
      .catch((e) => toast(e.message || "Error", "err"));
  });

  document.getElementById("pos-cart")?.addEventListener("click", (ev) => {
    const target = /** @type {HTMLElement} */ (ev.target.closest("[data-act]"));
    if (!target) return;
    const line = /** @type {HTMLElement} */ (target.closest(".cart-line"));
    const idx = Number(line?.dataset.idx);
    if (Number.isNaN(idx) || !cart[idx]) return;
    const act = target.dataset.act;
    if (act === "inc") {
      const p = cart[idx].product;
      const available = Number(p.stock_quantity || 0);
      if (available < 9000 && cart[idx].qty + 1 > available) {
        toast(`Sin stock (disponible: ${available})`, "err");
        return;
      }
      cart[idx].qty += 1;
    }
    if (act === "dec") {
      cart[idx].qty -= 1;
      if (cart[idx].qty <= 0) cart.splice(idx, 1);
    }
    if (act === "del") cart.splice(idx, 1);
    renderCart();
  });

  document.getElementById("pos-cart")?.addEventListener("change", (ev) => {
    const input = /** @type {HTMLInputElement} */ (ev.target);
    if (input.dataset.act !== "price") return;
    const line = input.closest(".cart-line");
    const idx = Number(line?.dataset.idx);
    const val = Number(String(input.value).replace(",", "."));
    if (!Number.isNaN(idx) && cart[idx] && val >= 0) {
      cart[idx].price = val;
      const totalEl = document.getElementById("pos-total");
      if (totalEl) totalEl.textContent = fmtMoney(cartTotal());
    }
  });

  document.getElementById("pos-checkout-btn")?.addEventListener("click", checkout);

  document.getElementById("pos-scan-btn")?.addEventListener("click", async () => {
    const code = await scanCode("Escanea el producto para añadirlo al carrito");
    if (code) resolveCodeToProduct(code);
  });

  document.getElementById("rc-operator")?.addEventListener("change", fillPackages);
  document.getElementById("recharge-form")?.addEventListener("submit", submitRecharge);

  document.getElementById("sale-filter-chips")?.addEventListener("click", (ev) => {
    const chip = ev.target.closest(".chip");
    if (!chip) return;
    document
      .querySelectorAll("#sale-filter-chips .chip")
      .forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    saleStatusFilter = chip.dataset.status || "";
    renderHistory();
  });

  const saleSearchInput = /** @type {HTMLInputElement} */ (document.getElementById("sale-search"));
  saleSearchInput?.addEventListener("input", () => { saleSearch = saleSearchInput.value.trim(); renderHistory(); });

  document.getElementById("sale-history")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-order]");
    if (btn) openOrderSheet(btn.getAttribute("data-order"));
  });
}

/** Render inicial de la vista Venta. */
export function renderSales() {
  wireSales();
  fillPackages();
  renderCart();
}
