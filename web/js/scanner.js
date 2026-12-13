/* Escáner de código de barras / QR con la cámara del teléfono.

 Usa html5-qrcode (CDN) como motor único para QR y barras, con la cámara
 trasera por defecto. Requiere contexto seguro (HTTPS o localhost): si el
 navegador bloquea la cámara se avisa claro en pantalla.
 */

import { toast } from "./ui.js";

const CDN_URL = "https://unpkg.com/html5-qrcode@2.3.8/html5-qrcode.min.js";
const DEBOUNCE_MS = 1800;

let engine = null; // instancia Html5Qrcode
let active = false;
let settle = null; // resolver de la promesa abierta
let lastCode = null;
let lastAt = 0;

function modal() {
  return document.getElementById("scanner-modal");
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    if (typeof window.Html5Qrcode !== "undefined") {
      resolve();
      return;
    }
    const existing = document.querySelector(`script[data-scanner-lib]`);
    if (existing) {
      existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () => reject(new Error("No se pudo cargar el escáner")));
      return;
    }
    const s = document.createElement("script");
    s.src = src;
    s.async = true;
    s.dataset.scannerLib = "1";
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("No se pudo cargar el escáner (¿sin internet?)"));
    document.head.appendChild(s);
  });
}

/**
 * Abre el escáner a pantalla completa.
 * @param {string} [hint] mensaje bajo la ventana
 * @returns {Promise<string|null>} código escaneado o null si se cerró
 */
export function scanCode(hint = "Apunta al código de barras o QR") {
  if (active) return Promise.resolve(null);

  if (!window.isSecureContext) {
    toast("La cámara necesita HTTPS (o localhost). Puedes escribir el código a mano.", "err");
    return Promise.resolve(null);
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    toast("Este navegador no permite usar la cámara.", "err");
    return Promise.resolve(null);
  }

  const m = modal();
  const hintEl = document.getElementById("scanner-hint");
  if (hintEl) hintEl.textContent = hint;
  m?.classList.remove("d-none");
  active = true;

  return new Promise((resolve) => {
    settle = (value) => {
      if (!settle) return;
      const done = settle;
      settle = null;
      closeScanner().finally(() => done(value));
    };

    (async () => {
      try {
        await loadScript(CDN_URL);
        if (!settle) return; // cancelado mientras cargaba
        engine = new window.Html5Qrcode("scanner-reader", { verbose: false });
        await engine.start(
          { facingMode: "environment" },
          {
            fps: 10,
            qrbox: (w, h) => {
              const size = Math.floor(Math.min(w, h) * 0.78);
              return { width: size, height: size };
            },
          },
          (decoded) => handleCode(decoded),
          () => {} // errores de frame: ignorar
        );
      } catch (err) {
        toast(
          "No se pudo abrir la cámara: revisa el permiso o usa HTTPS.",
          "err"
        );
        settle(null);
      }
    })();
  });
}

function handleCode(text) {
  const now = Date.now();
  if (text === lastCode && now - lastAt < DEBOUNCE_MS) return;
  lastCode = text;
  lastAt = now;
  if (navigator.vibrate) navigator.vibrate(90);
  settle(text);
}

/** Cierra el escáner (si estaba abierto). */
export async function closeScanner() {
  const m = modal();
  m?.classList.add("d-none");
  active = false;
  lastCode = null;
  if (engine) {
    try {
      if (engine.isScanning) await engine.stop();
    } catch {
      /* ignore */
    }
    try {
      engine.clear();
    } catch {
      /* ignore */
    }
    engine = null;
  }
  const reader = document.getElementById("scanner-reader");
  if (reader) reader.innerHTML = "";
}

export function scannerIsOpen() {
  return active;
}

/** Botón "escribir código a mano" dentro del escáner. */
export function wireManualEntry() {
  document.getElementById("scanner-manual-btn")?.addEventListener("click", () => {
    const value = window.prompt("Escribe o pega el código:");
    if (value && value.trim() && settle) {
      settle(value.trim());
    } else if (!value) {
      // mantenido abierto para reintentar
    }
  });
}
