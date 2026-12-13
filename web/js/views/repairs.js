/* Taller: ingreso de equipos, listado y cambio de estados. */

import { apiQuery, apiPost, apiDelete } from "../api.js";
import { currentStore } from "../nav.js";
import {
  esc,
  fmtMoney,
  fmtDate,
  toast,
  openSheet,
  closeSheet,
  statusBadge,
  ORDER_STATUS,
} from "../ui.js";
import { pickProduct } from "./inventory.js";
import { getUser } from "../auth.js";

let statusFilter = "";
let searchFilter = "";

export async function renderRepairs() {
  const wrap = document.getElementById("repairs-list");
  const status = document.getElementById("repairs-status");
  if (!wrap) return;
  wrap.innerHTML = '<div class="empty">Cargando…</div>';
  if (status) status.textContent = "";
  try {
    const rows = await apiQuery("/api/repairs", {
      store_id: currentStore(),
      status: statusFilter,
      q: searchFilter,
    });
    if (status) status.textContent = `${rows.length} órdenes`;
    if (!rows.length) {
      wrap.innerHTML = '<div class="empty">Sin reparaciones. Toca “+ Equipo” para ingresar uno.</div>';
      return;
    }
    wrap.innerHTML = rows
      .map((o) => {
        const device = o.items?.[0];
        return `
      <button type="button" class="card-row" data-repair="${esc(o.id)}">
        <div class="grow">
          <div class="title">${esc(o.customer_name)}</div>
          <div class="sub">${fmtDate(o.created_at)} · ${esc(device?.custom_name || "Equipo")}${device?.imei_serial ? " · " + esc(device.imei_serial) : ""}</div>
        </div>
        <div class="text-end">
          <div class="amount">${fmtMoney(o.total_amount, o.currency)}</div>
          ${statusBadge(o.status, ORDER_STATUS)}
        </div>
      </button>`;
      })
      .join("");
  } catch (e) {
    wrap.innerHTML = `<div class="empty">${esc(e.message || "Error al cargar")}</div>`;
    if (status) status.textContent = "";
  }
}

function openRepairForm() {
  let picked = null;

  openSheet(
    "Ingresar equipo",
    `
    <form id="repair-form" class="card-form">
      <div class="row g-2">
        <div class="col-12">
          <label class="form-label">Cliente *</label>
          <input class="form-control" id="rf-customer" required />
        </div>
        <div class="col-12">
          <label class="form-label">Equipo / producto</label>
          <button type="button" class="form-control text-start" id="rf-pick">
            <span id="rf-pick-label">Toca para buscar o escanear…</span>
          </button>
        </div>
        <div class="col-12">
          <label class="form-label">Falla descrita *</label>
          <textarea class="form-control" id="rf-fault" rows="2" required></textarea>
        </div>
        <div class="col-6">
          <label class="form-label">Precio</label>
          <input class="form-control" id="rf-price" inputmode="decimal" value="0" />
        </div>
        <div class="col-6">
          <label class="form-label">Anticipo</label>
          <input class="form-control" id="rf-advance" inputmode="decimal" value="0" />
        </div>
        <div class="col-6">
          <label class="form-label">IMEI / Serie</label>
          <input class="form-control" id="rf-imei" inputmode="numeric" />
        </div>
        <div class="col-6">
          <label class="form-label">Contraseña</label>
          <input class="form-control" id="rf-pass" />
        </div>
        <div class="col-6">
          <label class="form-label">Color</label>
          <input class="form-control" id="rf-color" />
        </div>
        <div class="col-6">
          <label class="form-label">Almacenamiento</label>
          <input class="form-control" id="rf-storage" placeholder="128GB" />
        </div>
        <div class="col-6">
          <label class="form-label">Entrega estimada</label>
          <input class="form-control" id="rf-delivery" type="date" />
        </div>
        <div class="col-6">
          <label class="form-label">Pago</label>
          <select class="form-select" id="rf-payment">
            <option>Efectivo</option><option>Tarjeta</option><option>Transferencia</option>
          </select>
        </div>
        <div class="col-12">
          <label class="form-label">Accesorios</label>
          <input class="form-control" id="rf-accessories" placeholder="Cargador, funda…" />
        </div>
        <div class="col-12 d-grid">
          <button type="submit" class="btn btn-primary btn-lg">Ingresar al taller</button>
        </div>
      </div>
    </form>`,
    null,
    (body) => {
      body.querySelector("#rf-pick")?.addEventListener("click", async () => {
        const p = await pickProduct();
        if (p) {
          picked = p;
          const label = body.querySelector("#rf-pick-label");
          if (label) label.textContent = `${p.name} (stock ${p.stock_quantity})`;
          const price = body.querySelector("#rf-price");
          if (price && !price.value) price.value = p.price ?? 0;
        }
      });

      body.querySelector("#repair-form")?.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const val = (id) => body.querySelector(`#${id}`)?.value ?? "";
        const customer = val("rf-customer").trim();
        const fault = val("rf-fault").trim();
        if (!customer || !fault) {
          toast("Cliente y falla son obligatorios", "err");
          return;
        }
        if (!picked) {
          toast("Selecciona el equipo (producto)", "err");
          return;
        }
        const price = Number(String(val("rf-price")).replace(",", ".")) || 0;
        const payload = {
          customer_name: customer,
          is_repair: true,
          status: "pending",
          payment_method: val("rf-payment") || "Efectivo",
          advance_payment: Number(String(val("rf-advance")).replace(",", ".")) || 0,
          expected_delivery: val("rf-delivery") || null,
          currency: "NIO",
          store_id: currentStore() || null,
          items: [
            {
              product_id: picked.id,
              quantity: 1,
              unit_price: price,
              fault,
              imei_serial: val("rf-imei") || null,
              passcode: val("rf-pass") || null,
              color: val("rf-color") || null,
              storage: val("rf-storage") || null,
              accessories: val("rf-accessories") || null,
              product_name_custom: picked.name,
            },
          ],
        };
        try {
          await apiPost("/api/orders", payload);
          toast("Equipo ingresado al taller", "ok");
          closeSheet();
          renderRepairs();
        } catch (e) {
          toast(e.message || "No se pudo crear la orden", "err");
        }
      });
    }
  );
}

function openRepairSheet(orderId) {
  apiQuery("/api/repairs", { kind: "all", store_id: currentStore() })
    .catch(() => apiQuery("/api/repairs", { store_id: currentStore() }))
    .then((rows) => {
      const o = rows.find((x) => x.id === orderId);
      if (!o) {
        toast("Orden no encontrada", "err");
        return;
      }
      const device = o.items?.[0] || {};
      const user = getUser();
      const nextStatuses = [
        "pending",
        "repair_in_progress",
        "ready_to_deliver",
        "completed",
        "cancelled",
      ]
        .filter((s) => s !== o.status)
        .map(
          (s) =>
            `<button type="button" class="btn btn-outline-secondary" data-status="${s}">${ORDER_STATUS[s].label}</button>`
        )
        .join("");

      const balance = Math.max(0, Number(o.total_amount || 0) - Number(o.advance_payment || 0));
      openSheet(
        `Orden ${o.id.slice(0, 8).toUpperCase()}`,
        `
        <div class="detail-grid">
          <div><div class="k">Cliente</div><div class="v">${esc(o.customer_name)}</div></div>
          <div><div class="k">Estado</div><div class="v">${statusBadge(o.status, ORDER_STATUS)}</div></div>
          <div><div class="k">Ingreso</div><div class="v">${fmtDate(o.created_at)}</div></div>
          <div><div class="k">Total</div><div class="v">${fmtMoney(o.total_amount, o.currency)}</div></div>
          <div><div class="k">Anticipo / saldo</div><div class="v">${fmtMoney(o.advance_payment || 0, o.currency)} / <strong>${fmtMoney(balance, o.currency)}</strong></div></div>
          <div><div class="k">Pago</div><div class="v">${esc(o.payment_method || "—")}</div></div>
          <div><div class="k">IMEI / Serie</div><div class="v">${esc(device.imei_serial || "—")}</div></div>
          <div><div class="k">Equipo</div><div class="v">${esc(device.custom_name || "—")}</div></div>
        </div>
        <div class="k small text-muted text-uppercase">Falla</div>
        <p>${esc(device.fault || "—")}</p>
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
        <div class="section-title">Cambiar estado</div>
        <div class="action-row">${nextStatuses}</div>
        ${
          user?.role === "admin"
            ? `<div class="action-row"><button type="button" class="btn btn-outline-danger" data-delete>Eliminar orden</button></div>`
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
              renderRepairs();
            } catch (e) { toast(e.message || "Error", "err"); }
          });
          body.querySelectorAll("[data-status]").forEach((btn) => {
            btn.addEventListener("click", async () => {
              try {
                await apiPost(`/api/orders/${o.id}/status`, { status: btn.dataset.status });
                toast("Estado actualizado", "ok");
                closeSheet();
                renderRepairs();
              } catch (e) {
                toast(e.message || "Error", "err");
              }
            });
          });
          body.querySelector("[data-delete]")?.addEventListener("click", async () => {
            if (!window.confirm("¿Eliminar esta orden? El stock volverá al inventario.")) return;
            try {
              await apiDelete(`/api/orders/${o.id}`);
              toast("Orden eliminada", "ok");
              closeSheet();
              renderRepairs();
            } catch (e) {
              toast(e.message || "Error", "err");
            }
          });
        }
      );
    })
    .catch((e) => toast(e.message || "Error", "err"));
}

function wireExport() {
  document.getElementById("export-repairs-btn")?.addEventListener("click", () => {
    const params = new URLSearchParams();
    const store = document.getElementById("store-filter")?.value || "";
    if (store) params.set("store_id", store);
    const base = "/api/export/orders.csv?kind=repairs";
    window.location.href = base + (base.includes("?") ? "&" : "?") + params.toString();
  });
}

let wired = false;

export function wireRepairs() {
  if (wired) return;
  wired = true;
  wireExport();

  document.getElementById("repair-add-btn")?.addEventListener("click", openRepairForm);
  const search = /** @type {HTMLInputElement} */ (document.getElementById("repair-search"));
  search?.addEventListener("input", () => { searchFilter = search.value.trim(); renderRepairs(); });

  document.getElementById("repair-filter-chips")?.addEventListener("click", (ev) => {
    const chip = ev.target.closest(".chip");
    if (!chip) return;
    document
      .querySelectorAll("#repair-filter-chips .chip")
      .forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    statusFilter = chip.dataset.status || "";
    renderRepairs();
  });

  document.getElementById("repairs-list")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-repair]");
    if (btn) openRepairSheet(btn.getAttribute("data-repair"));
  });
}

/** Render inicial de la vista Taller. */
export function renderRepairsView() {
  wireRepairs();
  renderRepairs();
}
