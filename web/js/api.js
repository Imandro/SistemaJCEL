/**
 * @param {string} path
 * @param {RequestInit} [init]
 */
async function request(path, init = {}) {
  const r = await fetch(path, {
    credentials: "same-origin",
    ...init,
    headers: {
      Accept: "application/json",
      ...(init.body && typeof init.body === "string"
        ? { "Content-Type": "application/json" }
        : {}),
      ...init.headers,
    },
  });
  if (r.status === 401) {
    const err = new Error("No autenticado");
    err.status = 401;
    throw err;
  }
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const j = await r.json();
      if (j.detail) msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      try {
        msg = await r.text();
      } catch {
        /* ignore */
      }
    }
    const err = new Error(msg);
    err.status = r.status;
    throw err;
  }
  if (r.status === 204) return null;
  return r.json();
}

/**
 * @param {string} path
 */
export function apiGet(path) {
  return request(path, { method: "GET" });
}

/**
 * @param {string} path
 * @param {object} body
 */
export function apiPost(path, body) {
  return request(path, { method: "POST", body: JSON.stringify(body) });
}

/**
 * @param {string} path
 */
export function apiPostEmpty(path) {
  return request(path, { method: "POST" });
}

/**
 * @param {string} path
 * @param {object} body
 */
export function apiPut(path, body) {
  return request(path, { method: "PUT", body: JSON.stringify(body) });
}

/**
 * @param {string} path
 * @param {object} body
 */
export function apiPatch(path, body) {
  return request(path, { method: "PATCH", body: JSON.stringify(body) });
}

/**
 * @param {string} path
 */
export function apiDelete(path) {
  return request(path, { method: "DELETE" });
}

/**
 * @param {string} path
 * @param {object} [params]
 */
export function apiQuery(path, params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
  });
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return request(`${path}${suffix}`, { method: "GET" });
}
