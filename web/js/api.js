import { getToken, handleUnauthorized } from "./auth.js";

export async function fetchJson(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(url, { ...options, headers });
  if (response.status === 401 && !url.startsWith("/api/auth/")) {
    handleUnauthorized();
    throw new Error("Sesión expirada");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.detail || data?.error || `HTTP ${response.status}`);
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