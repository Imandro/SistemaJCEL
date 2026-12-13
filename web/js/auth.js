import { apiGet, apiPost, apiPostEmpty } from "./api.js";

/** @type {object | null} */
let currentUser = null;

export function getUser() {
  return currentUser;
}

export function setUser(u) {
  currentUser = u;
}

export async function trySession() {
  try {
    const me = await apiGet("/api/me");
    currentUser = me;
    return me;
  } catch (e) {
    if (e.status === 401) {
      currentUser = null;
      return null;
    }
    throw e;
  }
}

/**
 * @param {string} username
 * @param {string} password
 */
export async function login(username, password) {
  const data = await apiPost("/api/auth/login", { username, password });
  currentUser = data.user;
  return data.user;
}

export async function logout() {
  await apiPostEmpty("/api/auth/logout");
  currentUser = null;
}
