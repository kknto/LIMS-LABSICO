import { getToken, handleUnauthorized } from "./auth.js";
import { saveOfflineSnapshot, getOfflineSnapshot } from "./offline-db.js";

export async function fetchJson(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  let response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch (error) {
    if ((options.method || "GET").toUpperCase() === "GET" && !url.startsWith("/api/auth/")) {
      const cached = await getOfflineSnapshot(url).catch(() => null);
      if (cached) return cached.value;
    }
    throw error;
  }
  if (response.status === 401 && !url.startsWith("/api/auth/")) {
    handleUnauthorized();
    throw new Error("Sesión expirada");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.detail || data?.error || `HTTP ${response.status}`);
  }
  if ((options.method || "GET").toUpperCase() === "GET" && !url.startsWith("/api/auth/")) {
    saveOfflineSnapshot(url, data).catch(() => {});
  }
  return data;
}

export function authHeaders(extra = {}) {
  const headers = { ...extra };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

export function normalizeCatalogs(data) {
  return {
    ...(data || {}),
    inventario_disponible: Array.isArray(data?.inventario_disponible) ? data.inventario_disponible : [],
    tipos_molde: Array.isArray(data?.tipos_molde) ? data.tipos_molde : [],
    ubicaciones: Array.isArray(data?.ubicaciones) ? data.ubicaciones : [],
  };
}
