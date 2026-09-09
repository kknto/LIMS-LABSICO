import { idbGet, idbPut } from "./offline-db.js";

export const deviceIdKey = "lims.deviceId";
export const queueKey = "lims.syncQueue";
export const catalogQueueKey = "lims.catalogSyncQueue";
export const catalogClientCacheKey = "lims.clientCatalogCache";

export function uuid() {
  return crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function getDeviceId() {
  let id = localStorage.getItem(deviceIdKey);
  if (!id) {
    id = uuid();
    localStorage.setItem(deviceIdKey, id);
  }
  return id;
}

export function loadQueue() {
  try {
    return JSON.parse(localStorage.getItem(queueKey) || "[]");
  } catch {
    return [];
  }
}

export function saveQueue(items) {
  localStorage.setItem(queueKey, JSON.stringify(items));
  idbPut("operations", "sample-queue", items).catch(() => {});
}

export function loadCatalogQueue() {
  try {
    return JSON.parse(localStorage.getItem(catalogQueueKey) || "[]");
  } catch {
    return [];
  }
}

export function saveCatalogQueue(items) {
  localStorage.setItem(catalogQueueKey, JSON.stringify(items));
  idbPut("operations", "catalog-queue", items).catch(() => {});
}

export async function hydrateOfflineState() {
  const entries = [
    [queueKey, "operations", "sample-queue"],
    [catalogQueueKey, "operations", "catalog-queue"],
    ["lims.muestreoDraft", "drafts", "muestreo"],
  ];
  for (const [localKey, store, idbKey] of entries) {
    if (localStorage.getItem(localKey)) continue;
    const value = await idbGet(store, idbKey).catch(() => null);
    if (value) localStorage.setItem(localKey, JSON.stringify(value));
  }
}
