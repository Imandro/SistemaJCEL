import * as auth from "./auth.js";
import { setNavigate, navigate } from "./nav.js";
import { wireSheet, toast } from "./ui.js";
import { scanCode, wireManualEntry, closeScanner, scannerIsOpen } from "./scanner.js";
import { apiGet, apiQuery } from "./api.js";
import { renderHomeView } from "./views/home.js";
import { renderInventoryView, openProductSheet, openDeviceSheet } from "./views/inventory.js";
import { renderSales } from "./views/sales.js";
import { renderRepairsView } from "./views/repairs.js";
import { renderPortabilityView } from "./views/portability.js";

const VIEWS = {
  home: renderHomeView,
  inventory: renderInventoryView,
  sales: renderSales,
  repairs: renderRepairsView,
  portability: renderPortabilityView,
};

let currentView = "home";
let offlineTimer = null;
let offlineAlertLevel = 0; // 0=none, 1=12h warning, 2=48h block

function renderConnectionStatus(status) {
  const bar = document.getElementById("connection-status");
  if (!bar) return;
  bar.classList.remove("warning", "blocked", "d-none");
  if (!status.configured || (!status.warning && !status.blocked)) {
    bar.classList.add("d-none");
    bar.textContent = "";
    return;
  }
  if (status.blocked) {
    bar.classList.add("blocked");
    bar.textContent = "Operaciones bloqueadas. Conecte internet y sincronice el sistema.";
  } else {
    bar.classList.add("warning");
    bar.textContent = `Alerta de sincronizacion: ${status.offline_hours} horas sin conexion.`;
  }
}

async function checkOfflinePolicy() {
  try {
    const status = await apiGet("/api/status");
    renderConnectionStatus(status);
    if (status.blocked) {
      if (offlineAlertLevel < 2) {
        offlineAlertLevel = 2;
        toast("Operación bloqueada: conecte internet y sincronice.", "err");
      }
    } else if (status.warning && offlineAlertLevel < 1) {
      offlineAlertLevel = 1;
      toast(`Alerta: ${status.offline_hours} horas sin sincronizar.`, "err");
    } else if (!status.warning) {
      offlineAlertLevel = 0;
    }
  } catch {
    // La sesión o el propio servidor pueden estar reiniciándose.
  }
}

function showView(id) {
  if (!VIEWS[id]) id = "home";
  currentView = id;
  document.querySelectorAll("[data-view]").forEach((el) => {
    el.classList.toggle("d-none", el.getAttribute("data-view") !== id);
  });
  document.querySelectorAll(".bottom-nav .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-nav") === id);
  });
  window.scrollTo(0, 0);
  VIEWS[id]();
}

setNavigate(showView);

/* --------------------------- Header --------------------------- */
function setupHeader(user) {
  const who = document.getElementById("header-user");
  if (who) who.textContent = user.full_name || user.username;

  const select = /** @type {HTMLSelectElement} */ (document.getElementById("store-filter"));
  if (select) {
    if (user.role === "admin") {
      const saved = localStorage.getItem("jcel_store") || "";
      select.innerHTML =
        `<option value="">Todas</option>` +
        ["JCEL", "JCEL 2", "JCEL 3"].map((s) => `<option value="${s}">${s}</option>`).join("");
      select.value = saved;
      select.addEventListener("change", () => {
        localStorage.setItem("jcel_store", select.value);
        VIEWS[currentView]();
      });
    } else {
      select.innerHTML = `<option value="${user.store_id || "JCEL"}">${user.store_id || "JCEL"}</option>`;
      select.disabled = true;
    }
  }
}

/* --------------------------- Escáner global --------------------------- */
function wireGlobalScanner() {
  const open = async () => {
    const code = await scanCode("Escanea cualquier código");
    if (!code) return;
    try {
      const hit = await apiQuery("/api/lookup", { code });
      if (hit.product) {
        navigate("inventory");
        openProductSheet(hit.product.id);
      } else if (hit.device) {
        navigate("inventory");
        openDeviceSheet(hit.device.id);
      } else if (hit.portability) {
        navigate("portability");
        toast(`Número portado: ${hit.portability.phone_number}`, "ok");
      } else {
        navigate("inventory");
        const search = /** @type {HTMLInputElement} */ (document.getElementById("inv-search"));
        if (search) {
          search.value = code;
          search.dispatchEvent(new Event("input"));
        }
        toast(`Sin coincidencias exactas: ${code}`, "");
      }
    } catch (e) {
      toast(e.message || "Error", "err");
    }
  };

  document.getElementById("header-scan-btn")?.addEventListener("click", open);
  document.getElementById("scanner-close")?.addEventListener("click", () => {
    if (scannerIsOpen()) closeScanner();
  });
  wireManualEntry();
}

/* --------------------------- Boot --------------------------- */
async function showApp(user) {
  document.body.classList.remove("login-mode");
  document.getElementById("login-screen")?.classList.add("d-none");
  document.getElementById("app-shell")?.classList.remove("d-none");
  setupHeader(user);
  wireGlobalScanner();
  checkOfflinePolicy();
  if (offlineTimer) window.clearInterval(offlineTimer);
  offlineTimer = window.setInterval(checkOfflinePolicy, 5 * 60 * 1000);
  showView("home");
}

async function showLogin() {
  auth.setUser(null);
  document.body.classList.add("login-mode");
  document.getElementById("login-screen")?.classList.remove("d-none");
  document.getElementById("app-shell")?.classList.add("d-none");
}

function wireLogin() {
  const loginForm = document.getElementById("login-form");
  loginForm?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const u = /** @type {HTMLInputElement} */ (document.getElementById("login-user"));
    const p = /** @type {HTMLInputElement} */ (document.getElementById("login-pass"));
    const err = document.getElementById("login-error");
    const btn = /** @type {HTMLButtonElement} */ (document.getElementById("login-submit"));
    if (!u || !p) return;
    if (err) err.textContent = "";
    if (btn) btn.disabled = true;
    try {
      const user = await auth.login(u.value, p.value);
      u.value = "";
      p.value = "";
      await showApp(user);
    } catch (e) {
      if (err) err.textContent = e.message || "Error de acceso";
    } finally {
      if (btn) btn.disabled = false;
    }
  });

  document.getElementById("logout-btn")?.addEventListener("click", async () => {
    try {
      await auth.logout();
    } catch {
      /* ignore */
    }
    await showLogin();
  });
}

function wireNav() {
  document.querySelector(".bottom-nav")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-nav]");
    if (btn) showView(btn.getAttribute("data-nav"));
  });
}

async function boot() {
  wireSheet();
  wireLogin();
  wireNav();
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  try {
    const user = await auth.trySession();
    if (user) await showApp(user);
    else await showLogin();
  } catch (e) {
    const err = document.getElementById("login-error");
    if (err) err.textContent = e.message || "No se pudo conectar al servidor";
    await showLogin();
  }
}

boot();
