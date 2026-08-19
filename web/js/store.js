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
}
