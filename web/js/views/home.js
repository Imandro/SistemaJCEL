/* Inicio: resumen de ventas, acciones rápidas y stock bajo. */

import { apiQuery } from "../api.js";
import { currentStore, navigate } from "../nav.js";
import { esc, fmtMoney, toast } from "../ui.js";
import { openProductSheet, openDeviceSheet } from "./inventory.js";
import { scanCode } from "../scanner.js";

let period = "day";

export async function renderHome() {
  const cards = document.getElementById("home-cards");
  if (!cards) return;
  cards.innerHTML = '<div class="empty">Cargando…</div>';

  try {
    const stats = await apiQuery("/api/stats", {
      period,
      store_id: currentStore(),
      display_currency: "NIO",
    });

    cards.innerHTML = `
      <div class="stat-card accent">
        <div class="label">Ingresos</div>
        <div class="value">${fmtMoney(stats.period_revenue)}</div>
      </div>
      <div class="stat-card">
        <div class="label">Ventas</div>
        <div class="value">${stats.period_orders}</div>
      </div>
      <div class="stat-card">
        <div class="label">Ticket promedio</div>
        <div class="value">${fmtMoney(stats.period_avg_ticket)}</div>
      </div>
      <div class="stat-card ${stats.low_stock_count ? "repair-border" : ""}">
        <div class="label">Stock bajo</div>
        <div class="value">${stats.low_stock_count}</div>
      </div>`;

    const low = document.getElementById("low-stock-list");
    if (low) {
      const items = (stats.low_stock_products || []).slice(0, 6);
      low.innerHTML = items.length
        ? items
            .map(
              (p) => `
        <button type="button" class="card-row" data-low="${esc(p.id)}">
          <div class="grow">
            <div class="title">${esc(p.name)}</div>
            <div class="sub">${esc(p.sku || p.store_id || "")}</div>
          </div>
          <span class="stock-pill ${p.stock_quantity <= 0 ? "zero" : "low"}">${p.stock_quantity}</span>
        </button>`
            )
            .join("")
        : '<div class="empty">Todo con stock suficiente OK</div>';
    }
  } catch (e) {
    cards.innerHTML = `<div class="empty">${esc(e.message || "Error al cargar el resumen")}</div>`;
  }
}

async function quickScan() {
  const code = await scanCode("Escanea para buscar producto o número");
  if (!code) return;
  try {
    const hit = await apiQuery("/api/lookup", { code });
    if (hit.product) {
      openProductSheet(hit.product.id);
    } else if (hit.device) {
      openDeviceSheet(hit.device.id);
    } else if (hit.portability) {
      navigate("portability");
      toast(`Número portado: ${hit.portability.phone_number}`, "ok");
    } else {
      toast(`Código no encontrado: ${code}`, "err");
    }
  } catch (e) {
    toast(e.message || "Error", "err");
  }
}

let wired = false;

export function wireHome() {
  if (wired) return;
  wired = true;

  document.getElementById("period-chips")?.addEventListener("click", (ev) => {
    const chip = ev.target.closest(".chip");
    if (!chip) return;
    document.querySelectorAll("#period-chips .chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    period = chip.dataset.period || "day";
    renderHome();
  });

  document.querySelector(".quick-grid")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-action]");
    if (!btn) return;
    const action = btn.getAttribute("data-action");
    if (action === "scan") quickScan();
    if (action === "sale") navigate("sales");
    if (action === "repair") {
      navigate("repairs");
      setTimeout(() => document.getElementById("repair-add-btn")?.click(), 120);
    }
    if (action === "recharge") {
      navigate("sales");
      setTimeout(() => document.querySelector('#sales-tabs [data-seg="recharge"]')?.click(), 120);
    }
    if (action === "portability") {
      navigate("portability");
      setTimeout(() => document.getElementById("port-add-btn")?.click(), 120);
    }
    if (action === "product") {
      navigate("inventory");
      setTimeout(() => document.getElementById("inv-add-btn")?.click(), 120);
    }
    if (action === "go-inventory") navigate("inventory");
  });

  document.getElementById("low-stock-list")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-low]");
    if (btn) openProductSheet(btn.getAttribute("data-low"));
  });
}

/** Render inicial de la vista Inicio. */
export function renderHomeView() {
  wireHome();
  renderHome();
}
