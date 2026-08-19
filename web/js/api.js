export async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.detail || data?.error || `HTTP ${response.status}`);
  }
  return data;
}

export function normalizeCatalogs(data) {
  return {
    ...(data || {}),
    inventario_disponible: Array.isArray(data?.inventario_disponible) ? data.inventario_disponible : [],
    tipos_molde: Array.isArray(data?.tipos_molde) ? data.tipos_molde : [],
    ubicaciones: Array.isArray(data?.ubicaciones) ? data.ubicaciones : [],
  };
}
