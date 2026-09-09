const DB_NAME = "lims-offline-v1";
const DB_VERSION = 1;

function scope() {
  let user = "anonymous";
  try { user = JSON.parse(localStorage.getItem("lims.session") || "null")?.user?.id || user; } catch {}
  return `${user}:${localStorage.getItem("lims.deviceId") || "pending"}`;
}

function openDb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      for (const name of ["operations", "drafts", "blobs", "snapshots", "meta"]) {
        if (!db.objectStoreNames.contains(name)) db.createObjectStore(name);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export async function idbPut(store, key, value) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(store, "readwrite");
    tx.objectStore(store).put(value, `${scope()}:${key}`);
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => { db.close(); reject(tx.error); };
  });
}

export async function idbGet(store, key) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(store, "readonly");
    const request = tx.objectStore(store).get(`${scope()}:${key}`);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
    tx.oncomplete = () => db.close();
  });
}

export async function idbDelete(store, key) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(store, "readwrite");
    tx.objectStore(store).delete(`${scope()}:${key}`);
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => { db.close(); reject(tx.error); };
  });
}

export const saveEvidenceBlob = (id, blob) => idbPut("blobs", id, blob);
export const getEvidenceBlob = (id) => idbGet("blobs", id);
export const deleteEvidenceBlob = (id) => idbDelete("blobs", id);
export const saveOfflineSnapshot = (key, value) => idbPut("snapshots", key, { saved_at: new Date().toISOString(), value });
export const getOfflineSnapshot = (key) => idbGet("snapshots", key);
