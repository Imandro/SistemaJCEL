/* Inventario: lista, alta/edición, ajuste de stock, archivar y eliminar. */

import { apiQuery, apiGet, apiPost, apiPut, apiDelete } from "../api.js";
import { currentStore } from "../nav.js";
import { esc, fmtMoney, toast, openSheet, closeSheet, debounce } from "../ui.js";
import { scanCode } from "../scanner.js";
import { getUser } from "../auth.js";
import { addProductToCart } from "./sales.js";
import { navigate } from "../nav.js";

const CATEGORY_LABELS = {
  cellphone: "Equipo",
  spare_part: "Repuesto",
  accessory: "Accesorio",
  general: "General",
};

let listStatus = "";

/** Render de la lista de inventario. */
export async function renderInventory() {
  const wrap = document.getElementById("inv-list");
  const status = document.getElementById("inv-status");
  if (!wrap) return;
  if (status) status.textContent = "Cargando…";
  wrap.innerHTML = '<div class="empty">Cargando…</div>';
  try {
    const rows = await apiQuery("/api/products", {
      store_id: currentStore(),
      q: listStatus,
    });
    if (status) status.textContent = `${rows.length} productos`;
    if (!rows.length) {
      wrap.innerHTML = '<div class="empty">Sin productos. Toca + para agregar el primero.</div>';
      return;
    }
    wrap.innerHTML = rows
      .map((p) => {
        const stock = Number(p.stock_quantity || 0);
        const cls = stock <= 0 ? "zero" : stock <= 5 ? "low" : "";
        return `
      <button type="button" class="card-row" data-product="${esc(p.id)}">
        <div class="grow">
          <div class="title">${esc(p.name)}</div>
          <div class="sub">${esc(p.sku || p.barcode || p.imei || "—")} · ${esc(CATEGORY_LABELS[p.category] || p.category || "")}</div>
        </div>
        <span class="stock-pill ${cls}">${stock}</span>
        <span class="amount">${fmtMoney(p.price)}</span>
      </button>`;
      })
      .join("");
  } catch (e) {
    if (status) status.textContent = "";
    wrap.innerHTML = `<div class="empty">${esc(e.message || "Error al cargar")}</div>`;
  }
}

/** Detalle de producto en hoja inferior. */
export async function openProductSheet(productId) {
  let p;
  try {
    p = await apiGet(`/api/products/${productId}`);
  } catch (e) {
    toast(e.message || "Producto no encontrado", "err");
    return;
  }
  const user = getUser();
  const isAdmin = user?.role === "admin";

  openSheet(
    p.name,
    `
    <div class="detail-grid">
      <div><div class="k">Precio</div><div class="v">${fmtMoney(p.price, p.currency)}</div></div>
      <div><div class="k">Costo</div><div class="v">${fmtMoney(p.purchase_price, p.currency)}</div></div>
      <div><div class="k">Stock</div><div class="v">${p.stock_quantity}</div></div>
      <div><div class="k">Mínimo</div><div class="v">${p.min_stock}</div></div>
      <div><div class="k">Categoría</div><div class="v">${esc(CATEGORY_LABELS[p.category] || p.category || "—")}</div></div>
      <div><div class="k">Marca</div><div class="v">${esc(p.brand || "—")}</div></div>
      <div><div class="k">SKU</div><div class="v">${esc(p.sku || "—")}</div></div>
      <div><div class="k">Código</div><div class="v">${esc(p.barcode || "—")}</div></div>
      <div><div class="k">IMEI</div><div class="v">${esc(p.imei || "—")}</div></div>
      <div><div class="k">Sucursal</div><div class="v">${esc(p.store_id)}</div></div>
      <div><div class="k">Proveedor</div><div class="v">${esc(p.supplier || "—")}</div></div>
      <div><div class="k">Ubicación</div><div class="v">${esc(p.location || "—")}</div></div>
    </div>
    ${p.notes ? `<p class="small text-muted">${esc(p.notes)}</p>` : ""}
    ${p.is_active ? "" : '<span class="badge-soft muted">Archivado</span>'}
    <div class="action-row">
      <button type="button" class="btn btn-primary" data-act="sell">Vender</button>
      <button type="button" class="btn btn-outline-secondary" data-act="edit">Editar</button>
      <button type="button" class="btn btn-outline-secondary" data-act="stock">Ajustar stock</button>
      <button type="button" class="btn btn-outline-secondary" data-act="kardex">Kardex</button>
      ${isAdmin ? `<button type="button" class="btn btn-outline-secondary" data-act="archive">${p.is_active ? "Archivar" : "Desarchivar"}</button>` : ""}
      ${isAdmin ? `<button type="button" class="btn btn-outline-danger" data-act="delete">Eliminar</button>` : ""}
    </div>`,
    null,
    (body) => {
      body.querySelector('[data-act="sell"]')?.addEventListener("click", () => {
        if (addProductToCart(p)) {
          closeSheet();
          navigate("sales");
          toast(`Añadido: ${p.name}`, "ok");
        }
      });
      body.querySelector('[data-act="edit"]')?.addEventListener("click", () => openProductForm(p));
      body.querySelector('[data-act="stock"]')?.addEventListener("click", () => openStockSheet(p));
      body.querySelector('[data-act="kardex"]')?.addEventListener("click", () => openKardexSheet(p));
      body.querySelector('[data-act="archive"]')?.addEventListener("click", async () => {
        try {
          await apiPost(`/api/products/${p.id}/archive`, { is_active: p.is_active });
          toast(p.is_active ? "Producto archivado" : "Producto activado", "ok");
          closeSheet();
          renderInventory();
        } catch (e) {
          toast(e.message || "Error", "err");
        }
      });
      body.querySelector('[data-act="delete"]')?.addEventListener("click", async () => {
        if (!window.confirm(`¿Eliminar "${p.name}" definitivamente?`)) return;
        try {
          await apiDelete(`/api/products/${p.id}`);
          toast("Producto eliminado", "ok");
          closeSheet();
          renderInventory();
        } catch (e) {
          toast(e.message || "No se pudo eliminar", "err");
        }
      });
    }
  );
}

/** Detalle de una unidad física encontrada por QR o IMEI. */
export async function openDeviceSheet(deviceId) {
  let d;
  try {
    d = await apiGet(`/api/devices/${deviceId}`);
  } catch (e) {
    toast(e.message || "Equipo no encontrado", "err");
    return;
  }
  openSheet(
    d.product_name || "Teléfono",
    `<div class="detail-grid">
      <div><div class="k">Estado</div><div class="v">${esc(d.status || "—")}</div></div>
      <div><div class="k">Batería</div><div class="v">${d.battery_health == null ? "—" : `${d.battery_health}%`}</div></div>
      <div><div class="k">Condición</div><div class="v">${esc(d.condition_grade || "—")}</div></div>
      <div><div class="k">Almacenamiento</div><div class="v">${esc(d.storage || "—")}</div></div>
      <div><div class="k">Color</div><div class="v">${esc(d.color || "—")}</div></div>
      <div><div class="k">IMEI 1</div><div class="v">${esc(d.imei1 || "—")}</div></div>
      <div><div class="k">IMEI 2</div><div class="v">${esc(d.imei2 || "—")}</div></div>
      <div><div class="k">Serial</div><div class="v">${esc(d.serial_number || "—")}</div></div>
      <div><div class="k">Operador</div><div class="v">${esc(d.carrier || "—")}</div></div>
      <div><div class="k">Liberado</div><div class="v">${d.is_unlocked ? "Sí" : "No"}</div></div>
      <div><div class="k">Bloqueo activación</div><div class="v">${d.activation_lock ? "Sí" : "No"}</div></div>
      <div><div class="k">Garantía</div><div class="v">${esc(d.warranty_period || "—")}</div></div>
      <div><div class="k">Ubicación</div><div class="v">${esc(d.location || "—")}</div></div>
    </div>
    ${d.functional_tests ? `<p class="small text-muted"><b>Pruebas funcionales:</b> ${Object.entries(d.functional_tests).map(([label, ok]) => `${esc(label)} ${ok ? "✓" : "✗"}`).join(" · ")}</p>` : ""}
    ${d.condition_notes ? `<p class="small text-muted">${esc(d.condition_notes)}</p>` : ""}
    ${d.accessories ? `<p class="small text-muted"><b>Accesorios:</b> ${esc(d.accessories)}</p>` : ""}
    ${d.notes ? `<p class="small text-muted">${esc(d.notes)}</p>` : ""}`
  );
}

function productFormHtml(p) {
  const user = getUser();
  const isAdmin = user?.role === "admin";
  const stores = isAdmin
    ? ["JCEL", "JCEL 2", "JCEL 3"]
        .map(
          (s) =>
            `<option ${s === (p?.store_id || user?.store_id) ? "selected" : ""}>${s}</option>`
        )
        .join("")
    : "";
  return `
  <form id="product-form" class="card-form">
    <div class="row g-2">
      <div class="col-12">
        <label class="form-label">Nombre *</label>
        <input class="form-control" id="pf-name" required value="${esc(p?.name || "")}" />
      </div>
      <div class="col-6">
        <label class="form-label">Precio</label>
        <input class="form-control" id="pf-price" inputmode="decimal" value="${p?.price ?? 0}" />
      </div>
      <div class="col-6">
        <label class="form-label">Costo</label>
        <input class="form-control" id="pf-cost" inputmode="decimal" value="${p?.purchase_price ?? 0}" />
      </div>
      <div class="col-6">
        <label class="form-label">Stock</label>
        <input class="form-control" id="pf-stock" inputmode="numeric" value="${p?.stock_quantity ?? 0}" />
      </div>
      <div class="col-6">
        <label class="form-label">Stock mínimo</label>
        <input class="form-control" id="pf-min" inputmode="numeric" value="${p?.min_stock ?? 5}" />
      </div>
      <div class="col-6">
        <label class="form-label">Categoría</label>
        <select class="form-select" id="pf-category">
          ${Object.entries(CATEGORY_LABELS)
            .map(
              ([k, v]) =>
                `<option value="${k}" ${p?.category === k ? "selected" : ""}>${v}</option>`
            )
            .join("")}
        </select>
      </div>
      <div class="col-6">
        <label class="form-label">Marca</label>
        <input class="form-control" id="pf-brand" value="${esc(p?.brand || "")}" />
      </div>
      <div class="col-6">
        <label class="form-label">SKU</label>
        <input class="form-control" id="pf-sku" value="${esc(p?.sku || "")}" autocapitalize="none" />
      </div>
      <div class="col-6">
        <label class="form-label">Código de barras</label>
        <input class="form-control" id="pf-barcode" value="${esc(p?.barcode || "")}" inputmode="numeric" />
      </div>
      <div class="col-6">
        <label class="form-label">IMEI</label>
        <input class="form-control" id="pf-imei" value="${esc(p?.imei || "")}" inputmode="numeric" />
      </div>
      <div class="col-6">
        <label class="form-label">Proveedor</label>
        <input class="form-control" id="pf-supplier" value="${esc(p?.supplier || "")}" />
      </div>
      <div class="col-6">
        <label class="form-label">Ubicación</label>
        <input class="form-control" id="pf-location" value="${esc(p?.location || "")}" />
      </div>
      <div class="col-6">
        <label class="form-label">Moneda</label>
        <select class="form-select" id="pf-currency">
          <option value="NIO" ${p?.currency !== "USD" ? "selected" : ""}>Córdobas</option>
          <option value="USD" ${p?.currency === "USD" ? "selected" : ""}>Dólares</option>
        </select>
      </div>
      ${
        isAdmin
          ? `<div class="col-6">
        <label class="form-label">Sucursal</label>
        <select class="form-select" id="pf-store">${stores}</select>
      </div>`
          : ""
      }
      <div class="col-12">
        <label class="form-label">Notas</label>
        <textarea class="form-control" id="pf-notes" rows="2">${esc(p?.notes || "")}</textarea>
      </div>
      <div class="col-12 d-grid">
        <button type="submit" class="btn btn-primary btn-lg">${p ? "Guardar cambios" : "Crear producto"}</button>
      </div>
    </div>
  </form>`;
}

/** Alta / edición de producto. */
export function openProductForm(product = null) {
  openSheet(
    product ? "Editar producto" : "Nuevo producto",
    productFormHtml(product),
    null,
    (body) => {
      body.querySelector("#product-form")?.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const val = (id) => body.querySelector(`#${id}`)?.value ?? "";
        const payload = {
          name: val("pf-name"),
          price: Number(String(val("pf-price")).replace(",", ".")) || 0,
          purchase_price: Number(String(val("pf-cost")).replace(",", ".")) || 0,
          stock_quantity: parseInt(val("pf-stock"), 10) || 0,
          min_stock: parseInt(val("pf-min"), 10) || 5,
          category: val("pf-category") || "general",
          brand: val("pf-brand") || null,
          sku: val("pf-sku") || null,
          barcode: val("pf-barcode") || null,
          imei: val("pf-imei") || null,
          supplier: val("pf-supplier") || null,
          location: val("pf-location") || null,
          currency: val("pf-currency") || "NIO",
          notes: val("pf-notes") || null,
          store_id: val("pf-store") || null,
          is_active: product ? product.is_active : true,
        };
        if (!payload.name.trim()) {
          toast("El nombre es obligatorio", "err");
          return;
        }
        try {
          if (product) {
            await apiPut(`/api/products/${product.id}`, payload);
            toast("Producto actualizado", "ok");
          } else {
            await apiPost("/api/products", payload);
            toast("Producto creado", "ok");
          }
          closeSheet();
          renderInventory();
        } catch (e) {
          toast(e.message || "No se pudo guardar", "err");
        }
      });
    }
  );
}

/** Ajuste de stock con kardex (entrada / salida / valor final). */
export async function openKardexSheet(product) {
  openSheet(`Kardex · ${product.name}`, '<div class="empty">Cargando…</div>');
  try {
    const rows = await apiGet(`/api/products/${product.id}/movements`);
    const typeLabel = { entrada: "Entrada", salida: "Salida", ajuste: "Ajuste" };
    const html = rows.length
      ? `<div class="list">${rows.map((m) => `
          <div class="card-row">
            <div class="grow">
              <div class="title">${esc(typeLabel[m.movement_type] || m.movement_type)} ${m.quantity > 0 ? "+" : ""}${m.quantity}</div>
              <div class="sub">${esc(m.reason || "—")}${m.reference ? " · ref " + esc(String(m.reference).slice(0,8)) : ""}</div>
              <div class="sub">${new Date(m.created_at).toLocaleString("es")}</div>
            </div>
            <div class="text-end">
              <div class="amount">${m.qty_after ?? "—"}</div>
              <div class="sub">stock</div>
            </div>
          </div>`).join("")}</div>`
      : '<div class="empty">Sin movimientos registrados</div>';
    openSheet(`Kardex · ${product.name}`, html);
  } catch (e) {
    openSheet(`Kardex · ${product.name}`, `<div class="empty">${esc(e.message || "Error")}</div>`);
  }
}

export function openStockSheet(product) {
  openSheet(
    `Stock · ${product.name}`,
    `
    <div class="card-form">
      <div class="mb-2 small text-muted">Actual: <strong>${product.stock_quantity}</strong></div>
      <div class="row g-2">
        <div class="col-12">
          <label class="form-label">Tipo de movimiento</label>
          <select class="form-select" id="sa-type">
            <option value="entrada">Entrada (+)</option>
            <option value="salida">Salida (−)</option>
            <option value="ajuste" selected>Ajustar a valor final</option>
          </select>
        </div>
        <div class="col-12">
          <label class="form-label">Cantidad</label>
          <input class="form-control" id="sa-qty" inputmode="numeric" placeholder="Ej. 10" />
        </div>
        <div class="col-12">
          <label class="form-label">Motivo</label>
          <input class="form-control" id="sa-reason" placeholder="Ej. Conteo físico" />
        </div>
        <div class="col-12 d-grid">
          <button type="button" class="btn btn-primary btn-lg" id="sa-save">Registrar movimiento</button>
        </div>
      </div>
    </div>`,
    null,
    (body) => {
      body.querySelector("#sa-save")?.addEventListener("click", async () => {
        const type = body.querySelector("#sa-type")?.value;
        const qty = parseInt(body.querySelector("#sa-qty")?.value, 10);
        const reason = body.querySelector("#sa-reason")?.value || null;
        if (Number.isNaN(qty)) {
          toast("Indica una cantidad", "err");
          return;
        }
        const payload =
          type === "ajuste"
            ? { qty_after: qty, movement_type: "ajuste", reason }
            : {
                delta: type === "entrada" ? Math.abs(qty) : -Math.abs(qty),
                movement_type: type,
                reason,
              };
        try {
          await apiPost(`/api/products/${product.id}/stock`, payload);
          toast("Movimiento registrado", "ok");
          closeSheet();
          renderInventory();
        } catch (e) {
          toast(e.message || "No se pudo ajustar", "err");
        }
      });
    }
  );
}

/**
 * Selector de producto (para reparaciones).
 * @returns {Promise<object|null>}
 */
export function pickProduct() {
  return new Promise((resolve) => {
    let settled = false;
    const done = (value) => {
      if (settled) return;
      settled = true;
      resolve(value);
    };
    openSheet(
      "Seleccionar producto",
      `
      <div class="search-row">
        <input type="search" class="form-control" id="pick-search" placeholder="Nombre, SKU o código…" autofocus />
        <button type="button" class="icon-btn bordered" id="pick-scan" aria-label="Escanear"><span class="symbol symbol-scan" aria-hidden="true"></span></button>
      </div>
      <div id="pick-results" class="list"></div>`,
      () => done(null),
      (body) => {
        const input = /** @type {HTMLInputElement} */ (body.querySelector("#pick-search"));
        const results = body.querySelector("#pick-results");

        const run = async () => {
          const q = input?.value?.trim() || "";
          if (q.length < 2) {
            if (results) results.innerHTML = '<div class="empty">Escribe al menos 2 letras</div>';
            return;
          }
          try {
            const rows = await apiQuery("/api/products", { q, store_id: currentStore() });
            if (!results) return;
            if (!rows.length) {
              results.innerHTML = '<div class="empty">Sin resultados</div>';
              return;
            }
            results.innerHTML = rows
              .map(
                (p) => `
              <button type="button" class="card-row" data-pick="${esc(p.id)}">
                <div class="grow">
                  <div class="title">${esc(p.name)}</div>
                  <div class="sub">${esc(p.sku || p.barcode || "")} · stock ${p.stock_quantity}</div>
                </div>
                <span class="amount">${fmtMoney(p.price)}</span>
              </button>`
              )
              .join("");
          } catch (e) {
            if (results) results.innerHTML = `<div class="empty">${esc(e.message || "Error")}</div>`;
          }
        };

        input?.addEventListener("input", debounce(run, 280));
        body.querySelector("#pick-scan")?.addEventListener("click", async () => {
          const code = await scanCode("Escanea el producto");
          if (!code) return;
          input.value = code;
          run();
        });
        results?.addEventListener("click", async (ev) => {
          const btn = ev.target.closest("[data-pick]");
          if (!btn) return;
          try {
            const p = await apiGet(`/api/products/${btn.getAttribute("data-pick")}`);
            closeSheet();
            done(p);
          } catch (e) {
            toast(e.message || "Error", "err");
          }
        });

        if (results) results.innerHTML = '<div class="empty">Escribe al menos 2 letras</div>';
        setTimeout(() => input?.focus(), 60);
      }
    );
  });
}

let wired = false;

export function wireInventory() {
  if (wired) return;
  wired = true;

  const search = /** @type {HTMLInputElement} */ (document.getElementById("inv-search"));
  search?.addEventListener(
    "input",
    debounce(() => {
      listStatus = search.value.trim();
      renderInventory();
    }, 300)
  );

  document.getElementById("inv-list")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-product]");
    if (btn) openProductSheet(btn.getAttribute("data-product"));
  });

  document.getElementById("inv-add-btn")?.addEventListener("click", () => openProductForm());
  document.getElementById("inv-scan-btn")?.addEventListener("click", async () => {
    const code = await scanCode("Escanea el código del producto");
    if (!code) return;
    try {
      const hit = await apiQuery("/api/lookup", { code });
      if (hit.product) openProductSheet(hit.product.id);
      else if (hit.device) openDeviceSheet(hit.device.id);
      else toast(`Código no encontrado: ${code}`, "err");
    } catch (e) {
      toast(e.message || "Error", "err");
    }
  });

  document.getElementById("export-csv-btn")?.addEventListener("click", () => {
    const params = new URLSearchParams();
    const store = currentStore();
    if (store) params.set("store_id", store);
    window.location.href = `/api/export/products.csv?${params.toString()}`;
  });
}

/** Render inicial de la vista Inventario. */
export function renderInventoryView() {
  wireInventory();
  renderInventory();
}
