/* Helpers de UI compartidos (mobile-first). */

/** @param {unknown} value */
export function esc(value) {
  const d = document.createElement("div");
  d.textContent = value === null || value === undefined ? "" : String(value);
  return d.innerHTML;
}

/** @param {string} msg @param {"ok"|"err"|""} [type] */
export function toast(msg, type = "") {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.className = `toast-msg ${type}`;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => {
    el.classList.add("d-none");
  }, 2600);
}

/**
 * @param {number} value
 * @param {string} [currency]
 */
export function fmtMoney(value, currency = "NIO") {
  const n = Number(value || 0);
  const symbol = currency === "USD" ? "US$" : "C$";
  return `${symbol} ${n.toLocaleString("es", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

/** @param {string | null | undefined} iso */
export function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  const pad = (x) => String(x).padStart(2, "0");
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(
    d.getMinutes()
  )}`;
}

/** @param {string | null | undefined} iso */
export function fmtDay(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  const pad = (x) => String(x).padStart(2, "0");
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
}

export const ORDER_STATUS = {
  pending: { label: "Pendiente", cls: "warn" },
  repair_in_progress: { label: "En reparación", cls: "info" },
  ready_to_deliver: { label: "Listo para entrega", cls: "pink" },
  completed: { label: "Completado", cls: "ok" },
  cancelled: { label: "Cancelado", cls: "muted" },
};

export const PORT_STATUS = {
  pending: { label: "Solicitada", cls: "warn" },
  in_progress: { label: "En trámite", cls: "info" },
  completed: { label: "Activada", cls: "ok" },
  cancelled: { label: "Cancelada", cls: "muted" },
};

/**
 * @param {string} status
 * @param {object} map
 */
export function statusBadge(status, map) {
  const info = map[status] || { label: status || "—", cls: "muted" };
  return `<span class="badge-soft ${info.cls}">${esc(info.label)}</span>`;
}

/* --------------------------- Sheet --------------------------- */
let sheetCloseCb = null;

/**
 * @param {string} title
 * @param {string} html
 * @param {(() => void) | null} [onClose]
 * @param {(body: HTMLElement) => void} [wire]
 */
export function openSheet(title, html, onClose = null, wire = null) {
  const backdrop = document.getElementById("sheet-backdrop");
  const titleEl = document.getElementById("sheet-title");
  const bodyEl = document.getElementById("sheet-body");
  if (!backdrop || !titleEl || !bodyEl) return;
  titleEl.textContent = title;
  bodyEl.innerHTML = html;
  backdrop.classList.remove("d-none");
  sheetCloseCb = onClose;
  if (wire) wire(bodyEl);
}

export function closeSheet() {
  const backdrop = document.getElementById("sheet-backdrop");
  if (!backdrop || backdrop.classList.contains("d-none")) return;
  backdrop.classList.add("d-none");
  const bodyEl = document.getElementById("sheet-body");
  if (bodyEl) bodyEl.innerHTML = "";
  if (sheetCloseCb) {
    const cb = sheetCloseCb;
    sheetCloseCb = null;
    cb();
  }
}

export function sheetIsOpen() {
  const backdrop = document.getElementById("sheet-backdrop");
  return !!backdrop && !backdrop.classList.contains("d-none");
}

export function wireSheet() {
  document.getElementById("sheet-close")?.addEventListener("click", closeSheet);
  document.getElementById("sheet-backdrop")?.addEventListener("click", (ev) => {
    if (ev.target && ev.target.id === "sheet-backdrop") closeSheet();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeSheet();
  });
}

/**
 * Confirmación simple nativa (funciona bien en móvil).
 * @param {string} message
 */
export function confirmBox(message) {
  return window.confirm(message);
}

/**
 * @param {() => void} fn
 * @param {number} [ms]
 */
export function debounce(fn, ms = 300) {
  let t = null;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
}

/**
 * Chips seleccionables (filtro de estado/período).
 * @param {HTMLElement} container
 * @param {(value: string) => void} onPick
 */
export function wireChips(container, onPick) {
  if (!container) return;
  container.addEventListener("click", (ev) => {
    const btn = ev.target.closest(".chip");
    if (!btn) return;
    container.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    onPick(btn.dataset.status ?? btn.dataset.period ?? "");
  });
}
