/* Portabilidad numérica: solicitudes, trámite y activación. */

import { apiQuery, apiPost } from "../api.js";
import { currentStore } from "../nav.js";
import {
  esc,
  fmtMoney,
  fmtDate,
  toast,
  openSheet,
  closeSheet,
  statusBadge,
  PORT_STATUS,
} from "../ui.js";

let statusFilter = "";
let searchFilter = "";

const OPERATORS = ["Tigo", "Claro", "Movistar", "Cootel", "Otro"];

export async function renderPortability() {
  const wrap = document.getElementById("port-list");
  if (!wrap) return;
  wrap.innerHTML = '<div class="empty">Cargando…</div>';
  try {
    const rows = await apiQuery("/api/portabilities", {
      store_id: currentStore(),
      status: statusFilter,
      q: searchFilter,
    });
    if (!rows.length) {
      wrap.innerHTML =
        '<div class="empty">Sin portabilidades. Toca “+ Nueva” para registrar una solicitud.</div>';
      return;
    }
    wrap.innerHTML = rows
      .map(
        (r) => `
      <button type="button" class="card-row" data-port="${esc(r.id)}">
        <div class="grow">
          <div class="title">${esc(r.customer_name)}</div>
          <div class="sub">${esc(r.phone_number)} · ${esc(r.current_operator || "?")} → ${esc(r.target_operator || "?")}</div>
        </div>
        <div class="text-end">
          <div class="amount">${r.amount ? fmtMoney(r.amount, r.currency) : ""}</div>
          ${statusBadge(r.status, PORT_STATUS)}
        </div>
      </button>`
      )
      .join("");
  } catch (e) {
    wrap.innerHTML = `<div class="empty">${esc(e.message || "Error al cargar")}</div>`;
  }
}

function operatorOptions(selected) {
  return OPERATORS.map(
    (op) => `<option ${op === selected ? "selected" : ""}>${op}</option>`
  ).join("");
}

function openPortForm(existing = null) {
  if (existing && existing instanceof Event) existing = null;
  const isEdit = !!existing;
  openSheet(
    isEdit ? "Editar portabilidad" : "Nueva portabilidad",
    `
    <form id="port-form" class="card-form">
      <div class="row g-2">
        <div class="col-12">
          <label class="form-label">Cliente *</label>
          <input class="form-control" id="pf-customer" required value="${esc(existing?.customer_name || "")}" />
        </div>
        <div class="col-6">
          <label class="form-label">Número a portar *</label>
          <input class="form-control" id="pf-phone" inputmode="tel" placeholder="8888-8888" required value="${esc(existing?.phone_number || "")}" />
        </div>
        <div class="col-6">
          <label class="form-label">Cédula</label>
          <input class="form-control" id="pf-id" inputmode="numeric" value="${esc(existing?.id_number || "")}" />
        </div>
        <div class="col-6">
          <label class="form-label">Operador actual</label>
          <select class="form-select" id="pf-current">${operatorOptions(existing?.current_operator || "Tigo")}</select>
        </div>
        <div class="col-6">
          <label class="form-label">Operador destino</label>
          <select class="form-select" id="pf-target">${operatorOptions(existing?.target_operator || "Claro")}</select>
        </div>
        <div class="col-6">
          <label class="form-label">Monto</label>
          <input class="form-control" id="pf-amount" inputmode="decimal" value="${existing?.amount ?? 0}" />
        </div>
        <div class="col-6">
          <label class="form-label">Pago</label>
          <select class="form-select" id="pf-payment">
            ${["Efectivo","Tarjeta","Transferencia"].map((p)=>`<option ${existing?.payment_method===p?"selected":""}>${p}</option>`).join("")}
          </select>
        </div>
        <div class="col-6">
          <label class="form-label">Folio / trámite</label>
          <input class="form-control" id="pf-folio" value="${esc(existing?.folio || "")}" />
        </div>
        <div class="col-6">
          <label class="form-label">Moneda</label>
          <select class="form-select" id="pf-currency">
            <option value="NIO" ${existing?.currency !== "USD" ? "selected" : ""}>Córdobas</option>
            <option value="USD" ${existing?.currency === "USD" ? "selected" : ""}>Dólares</option>
          </select>
        </div>
        <div class="col-12">
          <label class="form-label">Notas</label>
          <textarea class="form-control" id="pf-notes" rows="2">${esc(existing?.notes || "")}</textarea>
        </div>
        <div class="col-12 d-grid">
          <button type="submit" class="btn btn-primary btn-lg">${isEdit ? "Guardar cambios" : "Registrar solicitud"}</button>
        </div>
      </div>
    </form>`,
    null,
    (body) => {
      body.querySelector("#port-form")?.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const val = (id) => body.querySelector(`#${id}`)?.value ?? "";
        const payload = {
          customer_name: val("pf-customer").trim(),
          phone_number: val("pf-phone").trim(),
          id_number: val("pf-id").trim() || null,
          current_operator: val("pf-current") || null,
          target_operator: val("pf-target") || null,
          amount: Number(String(val("pf-amount")).replace(",", ".")) || 0,
          payment_method: val("pf-payment") || "Efectivo",
          folio: val("pf-folio").trim() || null,
          currency: val("pf-currency") || "NIO",
          notes: val("pf-notes").trim() || null,
          store_id: currentStore() || null,
        };
        try {
          if (isEdit) {
            await apiPut(`/api/portabilities/${existing.id}`, payload);
            toast("Portabilidad actualizada", "ok");
          } else {
            await apiPost("/api/portabilities", payload);
            toast("Portabilidad registrada", "ok");
          }
          closeSheet();
          renderPortability();
        } catch (e) {
          toast(e.message || "No se pudo guardar", "err");
        }
      });
    }
  );
}

function openPortSheet(record) {
  const nextActions = {
    pending: [
      ["in_progress", "Iniciar trámite", "btn-outline-primary"],
      ["cancelled", "Cancelar", "btn-outline-secondary"],
    ],
    in_progress: [
      ["completed", "Marcar como activada", "btn-success"],
      ["cancelled", "Cancelar", "btn-outline-secondary"],
    ],
    completed: [["cancelled", "Cancelar / revertir", "btn-outline-secondary"]],
    cancelled: [
      ["pending", "Reabrir solicitud", "btn-outline-primary"],
      ["in_progress", "Reanudar trámite", "btn-outline-secondary"],
    ],
  };
  const buttons = (nextActions[record.status] || [])
    .map(
      ([status, label, cls]) =>
        `<button type="button" class="btn ${cls}" data-status="${status}">${label}</button>`
    )
    .join("");

  openSheet(
    "Portabilidad",
    `
    <div class="detail-grid">
      <div><div class="k">Cliente</div><div class="v">${esc(record.customer_name)}</div></div>
      <div><div class="k">Estado</div><div class="v">${statusBadge(record.status, PORT_STATUS)}</div></div>
      <div><div class="k">Número</div><div class="v">${esc(record.phone_number)}</div></div>
      <div><div class="k">Cédula</div><div class="v">${esc(record.id_number || "—")}</div></div>
      <div><div class="k">Origen</div><div class="v">${esc(record.current_operator || "—")}</div></div>
      <div><div class="k">Destino</div><div class="v">${esc(record.target_operator || "—")}</div></div>
      <div><div class="k">Folio</div><div class="v">${esc(record.folio || "—")}</div></div>
      <div><div class="k">Monto</div><div class="v">${record.amount ? fmtMoney(record.amount, record.currency) : "—"}</div></div>
      <div><div class="k">Pago</div><div class="v">${esc(record.payment_method || "—")}</div></div>
      <div><div class="k">Creada</div><div class="v">${fmtDate(record.created_at)}</div></div>
      <div><div class="k">Activada</div><div class="v">${fmtDate(record.completed_at)}</div></div>
      <div><div class="k">Sucursal</div><div class="v">${esc(record.store_id)}</div></div>
    </div>
    ${record.notes ? `<div class="k small text-muted text-uppercase">Notas</div><p>${esc(record.notes)}</p>` : ""}
    <div class="action-row"><button type="button" class="btn btn-outline-secondary" id="port-edit-btn">Editar</button></div>
    <div class="status-actions">${buttons}</div>`,
    null,
    (body) => {
      body.querySelector("#port-edit-btn")?.addEventListener("click", () => openPortForm(record));
      body.querySelectorAll("[data-status]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await apiPost(`/api/portabilities/${record.id}/status`, {
              status: btn.dataset.status,
            });
            toast("Estado actualizado", "ok");
            closeSheet();
            renderPortability();
          } catch (e) {
            toast(e.message || "Error", "err");
          }
        });
      });
    }
  );
}

async function openPortDetail(id) {
  try {
    const rows = await apiQuery("/api/portabilities", { store_id: currentStore() });
    const record = rows.find((r) => r.id === id);
    if (!record) {
      toast("Registro no encontrado", "err");
      return;
    }
    openPortSheet(record);
  } catch (e) {
    toast(e.message || "Error", "err");
  }
}

function wireExport() {
  document.getElementById("export-port-btn")?.addEventListener("click", () => {
    const params = new URLSearchParams();
    const store = document.getElementById("store-filter")?.value || "";
    if (store) params.set("store_id", store);
    const base = "/api/export/portabilities.csv";
    window.location.href = base + (base.includes("?") ? "&" : "?") + params.toString();
  });
}

let wired = false;

export function wirePortability() {
  if (wired) return;
  wired = true;
  wireExport();

  document.getElementById("port-add-btn")?.addEventListener("click", () => openPortForm());

  document.getElementById("port-filter-chips")?.addEventListener("click", (ev) => {
    const chip = ev.target.closest(".chip");
    if (!chip) return;
    document
      .querySelectorAll("#port-filter-chips .chip")
      .forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    statusFilter = chip.dataset.status || "";
    renderPortability();
  });

  const search = /** @type {HTMLInputElement} */ (document.getElementById("port-search"));
  search?.addEventListener("input", () => {
    searchFilter = search.value.trim();
    renderPortability();
  });

  document.getElementById("port-list")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-port]");
    if (btn) openPortDetail(btn.getAttribute("data-port"));
  });
}

/** Render inicial de la vista Portabilidad. */
export function renderPortabilityView() {
  wirePortability();
  renderPortability();
}
