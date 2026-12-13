import { apiGet } from "./api.js";

/**
 * @param {object} user
 * @param {HTMLElement} container
 * @param {HTMLElement} statusEl
 * @param {HTMLSelectElement} storeFilter
 */
export async function loadRepairs(user, container, statusEl, storeFilter) {
  statusEl.textContent = "Cargando…";
  container.innerHTML = "";

  const params = new URLSearchParams();
  if (storeFilter.value) params.set("store_id", storeFilter.value);

  const path = `/api/repairs${params.toString() ? `?${params}` : ""}`;
  try {
    const repairs = await apiGet(path);
    statusEl.textContent = `${repairs.length} órdenes`;

    const body = repairs
      .map((r) => {
        const itemsSummary = r.items
          .map((i) => esc(i.custom_name || "Ítem"))
          .join(", ");
        return `
        <tr role="button" tabindex="0" data-repair-id="${escAttr(r.id)}">
          <td>${fmtDate(r)}</td>
          <td>${esc(r.customer_name)}</td>
          <td><span class="badge text-bg-secondary">${esc(r.status)}</span></td>
          <td>${esc(r.store_id)}</td>
          <td class="text-end">${fmtMoney(r.total_amount, r.currency)}</td>
          <td class="small text-muted">${esc(itemsSummary || "—")}</td>
        </tr>`;
      })
      .join("");

    container.innerHTML = `
      <div class="table-responsive">
        <table class="table table-sm table-hover align-middle mb-0">
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Cliente</th>
              <th>Estado</th>
              <th>Sucursal</th>
              <th class="text-end">Total</th>
              <th>Detalle</th>
            </tr>
          </thead>
          <tbody>${body}</tbody>
        </table>
      </div>`;

    container.querySelectorAll("tbody tr[data-repair-id]").forEach((row) => {
      const id = row.getAttribute("data-repair-id");
      const r = repairs.find((x) => x.id === id);
      const open = () => r && showRepairModal(r);
      row.addEventListener("click", open);
      row.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || acode(ev.key) === " ") {
          ev.preventDefault();
          open();
        }
      });
    });

    if (!repairs.length) {
      container.innerHTML =
        '<p class="text-muted mb-0">No hay reparaciones registradas con los filtros actuales.</p>';
    }
  } catch (e) {
    statusEl.textContent = "";
    container.innerHTML = `<div class="alert alert-danger">${esc(e.message)}</div>`;
  }
}

function showRepairModal(r) {
  const el = document.getElementById("repairModal");
  const title = document.getElementById("repairModalTitle");
  const body = document.getElementById("repairModalBody");
  if (!el || !title || !body) return;
  title.textContent = `Reparación — ${r.customer_name}`;
  body.innerHTML = `
    <dl class="row small mb-0">
      <dt class="col-sm-4">Estado</dt><dd class="col-sm-8">${esc(r.status)}</dd>
      <dt class="col-sm-4">Sucursal</dt><dd class="col-sm-8">${esc(r.store_id)}</dd>
      <dt class="col-sm-4">Pago</dt><dd class="col-sm-8">${esc(r.payment_method)}</dd>
      <dt class="col-sm-4">Total</dt><dd class="col-sm-8">${fmtMoney(r.total_amount, r.currency)}</dd>
      <dt class="col-sm-4">Abono</dt><dd class="col-sm-8">${fmtMoney(r.advance_payment, r.currency)}</dd>
    </dl>
    <h6 class="mt-3">Ítems</h6>
    <ul class="list-group list-group-flush">
      ${r.items
        .map(
          (i) => `
        <li class="list-group-item px-0">
          <strong>${esc(i.custom_name || "Ítem")}</strong>
          <div class="small text-muted">
            ${i.fault ? `Falla: ${esc(i.fault)}` : ""}
            ${i.imei_serial ? ` · IMEI/Serial: ${esc(i.imei_serial)}` : ""}
          </div>
        </li>`
        )
        .join("")}
    </ul>`;
  // @ts-ignore bootstrap
  const Modal = window.bootstrap?.Modal;
  if (Modal) new Modal(el).show();
}

function fmtDate(r) {
  const raw = r.created_at;
  if (!raw) return "—";
  return String(raw).replace("T", " ").slice(0, 16);
}

function fmtMoney(n, cur) {
  const locale = cur === "USD" ? "en-US" : "es-NI";
  const num = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n);
  return cur ? `${num} ${cur}` : num;
}

function esc(s) {
  const d = document.createElement("div");
  d.textContent = s == null ? "" : String(s);
  return d.innerHTML;
}

function escAttr(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;");
}

function acode(k) {
  return k === "Spacebar" ? " " : k;
}

/**
 * @param {object} user
 * @param {HTMLSelectElement} storeFilter
 */
export function setupRepairFilters(user, storeFilter) {
  storeFilter.innerHTML = "";
  if (user.role === "admin") {
    storeFilter.append(new Option("Todas las sucursales", ""));
    for (const id of ["JCEL", "JCEL 2", "JCEL 3"]) {
      storeFilter.append(new Option(id, id));
    }
  } else {
    storeFilter.append(new Option(user.store_id, user.store_id));
    storeFilter.disabled = true;
  }
}
