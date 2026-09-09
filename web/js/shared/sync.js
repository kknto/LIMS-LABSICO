import { authHeaders, normalizeCatalogs } from "../api.js";
import { $, escapeHtml } from "../dom.js";
import { populateCatalogSelects, loadClientCatalog, loadPeopleCatalog, loadRemisionCatalog, syncCatalogPending } from "../catalogos.js";
import { refreshAllSpecimenSelects, updateWorkflowStates } from "../muestreo.js";
import { loadInventory } from "../inventario.js";
import { loadOperationSummary, renderOperationAlerts, renderOperationSummary } from "../tablero.js";
import { queueStatusLabel } from "../operacion.js";
import { state } from "./state.js";
import { setText } from "./ui.js";
import { getDeviceId, loadQueue, saveQueue } from "../store.js";
import { notifyError } from "../toast.js";
import { getEvidenceBlob, deleteEvidenceBlob } from "../offline-db.js";

let activeSync = null;

async function uploadEvidence(sampleId, evidence) {
  if (!evidence.client_local_id) throw new Error(`Evidencia ${evidence.tipo} sin identificador local`);
  const blob = await getEvidenceBlob(evidence.client_local_id);
  if (!blob) throw new Error(`Archivo local faltante: ${evidence.tipo}`);
  const form = new FormData();
  form.append("tipo", evidence.tipo);
  form.append("sha256", evidence.sha256);
  form.append("file", blob, evidence.metadata?.filename || `${evidence.tipo}.png`);
  const response = await fetch(`/api/muestras/${sampleId}/evidencias/${evidence.client_local_id}`, { method: "PUT", headers: authHeaders(), body: form });
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.detail || `No se pudo subir ${evidence.tipo}`);
  await deleteEvidenceBlob(evidence.client_local_id);
  return body;
}

export function renderQueue() {
  const queue = loadQueue();
  const pendingCount = queue.filter((x) => x.status !== "synced").length;
  $("#pendingCount").textContent = pendingCount;
  setText("#topPendingStatus", `${pendingCount} pendientes`);
  setText("#summaryQueue", `${pendingCount} pendientes`);
  $("#queueList").innerHTML = queue.length
    ? queue.map((item) => `<li class="queue-item" data-status="${escapeHtml(item.status || "pending")}"><strong>${escapeHtml(item.sample.elemento)}</strong><div class="muted">${escapeHtml(queueStatusLabel(item))}${item.folio ? ` - ${escapeHtml(item.folio)}` : ""}</div></li>`).join("")
    : '<li class="muted">Sin pendientes locales</li>';
  updateWorkflowStates();
  renderOperationSummary(state.operationSummary);
}

async function performSync() {
  const summary = { synced: [], failed: 0, conflicts: 0 };
  try {
    await syncCatalogPending();
  } catch (error) {
    const queue = loadQueue();
    queue.forEach((item) => {
      if (item.status !== "synced") {
        item.status = "failed";
        item.error = `Catalogos pendientes: ${error.message}`;
      }
    });
    saveQueue(queue);
    renderQueue();
    summary.failed = queue.filter((item) => item.status === "failed").length;
    return summary;
  }
  const queue = loadQueue();
  const pending = queue.filter((item) => item.status !== "synced");
  if (!pending.length) {
    renderQueue();
    return summary;
  }
  const deviceId = getDeviceId();
  for (const item of pending) {
    item.status = "syncing";
    renderQueue();
    try {
      const response = await fetch("/api/sync/batches", {
        method: "POST",
        headers: authHeaders({
          "Content-Type": "application/json",
          "Idempotency-Key": `${deviceId}:${item.batch_id}`,
        }),
        body: JSON.stringify({
          device_id: deviceId,
          client_clock: new Date().toISOString(),
          last_server_cursor: localStorage.getItem("lims.serverCursor"),
          operations: [
            {
              op_id: item.op_id,
              entity: "muestras_campo",
              action: "upsert",
              local_id: item.sample.local_id,
              base_version: 1,
              data: item.sample,
            },
          ],
        }),
      });
      const body = await response.json();
      if (!response.ok || body.conflicts?.length) {
        const conflict = body.conflicts?.[0];
        const inventoryConflict = conflict?.conflicts?.[0];
        throw new Error(inventoryConflict ? `${inventoryConflict.error}: ${inventoryConflict.inventario_item_codigo}` : body.detail || conflict?.error || "sync_failed");
      }
      item.server_id = body.results[0]?.server_id;
      item.folio = body.results[0]?.folio;
      item.uploaded_evidence = Array.isArray(item.uploaded_evidence) ? item.uploaded_evidence : [];
      for (const evidence of item.sample.evidencias || []) {
        if (item.uploaded_evidence.includes(evidence.client_local_id)) continue;
        await uploadEvidence(item.server_id, evidence);
        item.uploaded_evidence.push(evidence.client_local_id);
        saveQueue(queue);
      }
      item.status = "synced";
      localStorage.setItem("lims.serverCursor", body.server_cursor);
      summary.synced.push({
        op_id: item.op_id,
        local_id: item.sample.local_id,
        server_id: body.results[0]?.server_id,
        folio: body.results[0]?.folio,
        codigo_muestra: body.results[0]?.codigo_muestra,
      });
    } catch (error) {
      item.status = "failed";
      item.error = error.message;
      if (/conflict|conflicto/i.test(error.message)) {
        item.conflict = true;
        summary.conflicts += 1;
      } else {
        summary.failed += 1;
      }
    }
    saveQueue(queue);
  }
  renderQueue();
  await refreshServerData();
  return summary;
}

export async function syncPending() {
  if (activeSync) return activeSync;
  const run = () => performSync();
  activeSync = navigator.locks?.request ? navigator.locks.request("lims-sync", run) : run();
  try { return await activeSync; } finally { activeSync = null; }
}

export function printSampleLabels(sampleId) {
  const sample = state.serverSamplesRows.find((item) => item.id === sampleId);
  if (!sample) return notifyError("Muestra no encontrada para imprimir etiquetas.");
  const labels = (sample.especimenes || [])
    .map(
      (specimen) => `
        <section class="label">
          <strong>LABSICO</strong>
          <h2>${escapeHtml(specimen.codigo_especimen || specimen.codigo_fisico)}</h2>
          <img src="/api/qr/especimen/${escapeHtml(specimen.id)}.svg" />
          <p>Cliente: ${escapeHtml(sample.cliente || "")}</p>
          <p>Obra: ${escapeHtml(sample.obra || "")}</p>
          <p>Remision: ${escapeHtml(sample.numero_remision || sample.remision_folio || "")}</p>
          <p>Edad: ${escapeHtml(specimen.edad_programada_dias)} dias</p>
          <p>Molde: ${escapeHtml(specimen.molde_fisico_codigo || "")}</p>
        </section>
      `
    )
    .join("");
  const win = window.open("", "_blank");
  if (!win) return notifyError("El navegador bloqueo la ventana de impresion.");
  win.document.write(`
    <html><head><title>Etiquetas ${escapeHtml(sample.codigo_muestra || sample.folio)}</title>
    <style>
      body{font-family:Arial,sans-serif;margin:12px;display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
      .label{border:1px solid #111;padding:10px;min-height:260px;break-inside:avoid}
      h2{font-size:18px;margin:6px 0} img{width:112px;height:112px} p{font-size:12px;margin:3px 0}
      @media print{button{display:none}}
    </style></head><body>${labels}</body></html>
  `);
  win.document.close();
  win.focus();
  win.print();
}

export async function refreshServerData() {
  try {
    const [samplesRes, alertsRes, catalogsRes] = await Promise.all([fetch("/api/muestras", { headers: authHeaders() }), fetch("/api/alertas", { headers: authHeaders() }), fetch("/api/catalogs/bootstrap", { headers: authHeaders() })]);
    const samplesPayload = await samplesRes.json();
    const alertsPayload = await alertsRes.json();
    const samples = Array.isArray(samplesPayload) ? samplesPayload : [];
    state.serverSamplesRows = samples;
    const alerts = Array.isArray(alertsPayload) ? alertsPayload : [];
    state.catalogCache = normalizeCatalogs(await catalogsRes.json());
    populateCatalogSelects();
    await loadClientCatalog();
    await loadPeopleCatalog();
    await loadRemisionCatalog();
    updateInventoryNotice();
    refreshAllSpecimenSelects();
    $("#sampleCount").textContent = samples.length;
    $("#alertCount").textContent = alerts.length;
    state.operationAlerts = alerts;
    renderOperationAlerts(state.operationAlerts);
    $("#serverSamples").innerHTML = samples.length
      ? samples
          .map((sample) => {
            const specimens = Array.isArray(sample.especimenes) ? sample.especimenes : [];
            const specimenCodes = specimens.map((e) => e.codigo_especimen || e.codigo_fisico).filter(Boolean).join(", ");
            const moldCodes = specimens.map((e) => e.molde_fisico_codigo).filter(Boolean).join(", ");
            return `<li><strong>${escapeHtml(sample.codigo_muestra || sample.folio || "Sin folio")}</strong><div>${escapeHtml(sample.cliente || "Sin cliente")} - ${escapeHtml(sample.obra || "Sin obra")}</div><div class="muted">${escapeHtml(sample.remision_folio || "")}${sample.numero_remision ? ` - ${escapeHtml(sample.numero_remision)}` : ""}</div><div class="muted">${specimens.length} especimenes - ${escapeHtml(sample.estado || "sin_estado")}</div><div class="muted">${escapeHtml(specimenCodes)}</div><div class="muted">${escapeHtml(moldCodes)}</div><div class="row-actions"><a href="${escapeHtml(sample.verify_url || "#")}" target="_blank">Ver QR muestra</a><button type="button" data-print-labels="${escapeHtml(sample.id)}">Etiquetas QR</button></div></li>`;
          })
          .join("")
      : '<li class="muted">Sin muestras en servidor</li>';
    await loadInventory();
    $("#alertCount").textContent = alerts.length + state.inventoryAlerts.length;
    if ($("#tab-dashboard")?.classList.contains("active")) {
      await loadOperationSummary().catch(() => renderOperationSummary(state.operationSummary));
    } else {
      renderOperationSummary(state.operationSummary);
    }
  } catch {
    $("#serverSamples").innerHTML = '<li class="muted">Servidor no disponible</li>';
    $("#inventoryAlerts").innerHTML = '<li class="muted">Servidor no disponible</li>';
    $("#operationAlerts").innerHTML = '<li class="muted">Servidor no disponible</li>';
  }
}

export function setNetworkStatus() {
  const status = $("#netStatus");
  status.textContent = navigator.onLine ? "Con red" : "Sin red";
  status.className = `status-pill ${navigator.onLine ? "good" : "bad"}`;
}

export function updateInventoryNotice() {
  const notice = $("#inventoryNotice");
  if (!notice) return;
  const inventory = Array.isArray(state.catalogCache.inventario_disponible) ? state.catalogCache.inventario_disponible : [];
  const available = inventory.filter((item) => item.tipo_molde_codigo === "E-15x30");
  if (available.length) {
    notice.hidden = true;
    notice.textContent = "";
    return;
  }
  notice.hidden = false;
  notice.textContent = "No hay cilindros fisicos disponibles. Revise la pestana Inventario para liberar, calibrar o dar de alta moldes.";
}
