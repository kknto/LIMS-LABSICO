import { authHeaders, normalizeCatalogs } from "./js/api.js";
import { bindAuthUi, requireAuth } from "./js/auth.js";
import { bindAdminUi, loadAdmin } from "./js/admin.js";
import { $, $$, escapeHtml, localDateTimeValue, todayValue } from "./js/dom.js";
import { bindCatalogUi, loadClientCatalog, loadPeopleCatalog, loadRemisionCatalog, populateCatalogSelects } from "./js/catalogos.js";
import { addSpecimen, bindDraftAutoSave, bindMuestreoUi, buildSample, clearDraft, hideLastSampleConfirmation, resetMuestreoForm, restoreDraft, setupEvidenceUi, showLastSampleConfirmation, updateMuestreoSummary } from "./js/muestreo.js";
import { bindInventoryUi, loadInventory, resetInventoryForm } from "./js/inventario.js";
import { bindDailyBreakReportUi, loadDailyBreakReport } from "./js/rupturas.js";
import { bindEnsayeUi, loadEnsayeReports } from "./js/ensayes.js";
import { analyzeCsvImport, downloadCsvErrors, executeCsvImport, previewCsvImport, renderCsvImport } from "./js/migracion.js";
import { changeAlertState, dashboardTargetTab, loadOperationSummary, renderOperationSummary } from "./js/tablero.js";
import { openRemisionTrace, searchTraceability, receiveTraceSpecimen, releaseTraceSpecimen, readyTraceSpecimen } from "./js/trazabilidad.js";
import { state } from "./js/shared/state.js";
import { setText } from "./js/shared/ui.js";
import { getDeviceId, hydrateOfflineState, loadQueue, saveQueue, uuid } from "./js/store.js";
import { notify, notifyError } from "./js/toast.js";
import { printSampleLabels, refreshServerData, renderQueue, setNetworkStatus, syncPending, updateInventoryNotice } from "./js/shared/sync.js";

function setupTabs() {
  $$(".tab-btn").forEach((button) => {
    button.addEventListener("click", () => {
      activateTab(button.dataset.tab);
    });
  });
}

function activateTab(tab) {
  const button = document.querySelector(`.tab-btn[data-tab="${tab}"]`);
  if (!button) return;
  $$(".tab-btn").forEach((item) => item.classList.toggle("active", item === button));
  $$(".tab-panel").forEach((panel) => panel.classList.toggle("active", panel.id === `tab-${tab}`));
  if (tab === "dashboard") {
    loadOperationSummary().catch(() => renderOperationSummary(state.operationSummary));
  }
  if (tab === "inventario") {
    loadInventory().catch(notifyError);
  }
  if (tab === "ensayes") {
    loadEnsayeReports().catch(notifyError);
  }
  if (tab === "admin") {
    loadAdmin().catch(notifyError);
  }
}

function bindOperationUi() {
  $("#refreshOperationSummaryBtn")?.addEventListener("click", () => loadOperationSummary().catch(notifyError));
  $("#operationSyncBtn")?.addEventListener("click", syncPending);
  $("#traceSearchBtn")?.addEventListener("click", () => searchTraceability().catch(notifyError));
  $("#traceSearchInput")?.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      searchTraceability().catch(notifyError);
    }
  });
  $("#traceCameraBtn")?.addEventListener("click", () => {
    if (!("BarcodeDetector" in window)) {
      notify("La camara para QR no esta disponible en este navegador. Use la busqueda manual.", "error", "Escaneo no disponible");
      return;
    }
    notify("El lector de camara esta preparado para una siguiente fase; por ahora use la entrada manual.", "success", "Busqueda manual activa");
  });
  document.querySelector(".operation-dashboard")?.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-dashboard-action]");
    if (!button) return;
    const action = button.dataset.dashboardAction;
    activateTab(dashboardTargetTab(action));
    if (action === "inventario") {
      return;
    } else if (action === "offline") {
      $("#queueList")?.scrollIntoView({ behavior: "smooth", block: "center" });
    } else if (action === "muestras") {
      $("#serverSamples")?.scrollIntoView({ behavior: "smooth", block: "center" });
    } else {
      $("#dailyBreakDate").value = $("#dailyBreakDate").value || todayValue();
      if (action === "vencidos") $("#dailyBreakIncludeOverdue").checked = true;
      loadDailyBreakReport().then(() => $("#dailyBreakReportTable")?.scrollIntoView({ behavior: "smooth", block: "center" })).catch(notifyError);
    }
  });
  $("#traceResult")?.addEventListener("click", (event) => {
    const receiveButton = event.target.closest("button[data-receive-specimen]");
    if (receiveButton) return receiveTraceSpecimen(receiveButton.dataset.receiveSpecimen).catch(notifyError);
    const releaseButton = event.target.closest("button[data-release-specimen]");
    if (releaseButton) return releaseTraceSpecimen(releaseButton.dataset.releaseSpecimen).catch(notifyError);
    const readyButton = event.target.closest("button[data-ready-specimen]");
    if (readyButton) return readyTraceSpecimen(readyButton.dataset.readySpecimen).catch(notifyError);
    const remisionButton = event.target.closest("button[data-open-remision]");
    const labelButton = event.target.closest("button[data-print-trace-label]");
    const sampleLabelButton = event.target.closest("button[data-print-sample-from-trace]");
    if (remisionButton) openRemisionTrace(remisionButton.dataset.openRemision).catch(notifyError);
    if (sampleLabelButton) printSampleLabels(sampleLabelButton.dataset.printSampleFromTrace);
    if (labelButton && state.traceabilityResult?.tipo === "especimen") {
      const sampleId = state.traceabilityResult.resumen?.muestra?.id;
      if (sampleId) printSampleLabels(sampleId);
    }
  });
  $("#operationAlerts")?.addEventListener("click", (event) => {
    const ack = event.target.closest("button[data-ack-alert]");
    const resolve = event.target.closest("button[data-resolve-alert]");
    const trace = event.target.closest("button[data-trace-especimen]");
    if (ack) changeAlertState(ack.dataset.ackAlert, "ack").catch(notifyError);
    if (resolve) changeAlertState(resolve.dataset.resolveAlert, "resolver").catch(notifyError);
    if (trace) {
      activateTab("trazabilidad");
      $("#traceSearchInput").value = trace.dataset.traceEspecimen;
      searchTraceability().catch(notifyError);
      $("#traceResult")?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  });
  $("#analyzeCsvBtn")?.addEventListener("click", () => analyzeCsvImport().catch(notifyError));
  $("#previewCsvBtn")?.addEventListener("click", () => previewCsvImport().catch(notifyError));
  $("#executeCsvBtn")?.addEventListener("click", () => executeCsvImport().catch(notifyError));
  $("#downloadCsvErrorsBtn")?.addEventListener("click", downloadCsvErrors);
  renderCsvImport(null);
}

let appStarted = false;
async function startApp() {
  if (appStarted) return;
  appStarted = true;
  getDeviceId();
  await hydrateOfflineState();
  try {
    const response = await fetch("/api/catalogs/bootstrap", { headers: authHeaders() });
    state.catalogCache = normalizeCatalogs(await response.json());
  } catch {
    state.catalogCache = normalizeCatalogs({});
  }
  populateCatalogSelects();
  await loadClientCatalog();
  await loadPeopleCatalog();
  await loadRemisionCatalog();
  updateInventoryNotice();
  const restored = restoreDraft();
  if (!$("input[name='fecha_muestreo']").value) {
    $("input[name='fecha_muestreo']").value = localDateTimeValue();
  }
  if (!restored) {
    const inventory = Array.isArray(state.catalogCache.inventario_disponible) ? state.catalogCache.inventario_disponible : [];
    const defaults = inventory.filter((item) => item.tipo_molde_codigo === "E-15x30").slice(0, 4);
    addSpecimen(7, "E-15x30", defaults[0]?.codigo || "");
    addSpecimen(14, "E-15x30", defaults[1]?.codigo || "");
    addSpecimen(28, "E-15x30", defaults[2]?.codigo || "");
    addSpecimen(28, "E-15x30", defaults[3]?.codigo || "");
  }
  bindDraftAutoSave();
  $("#addSpecimenBtn").addEventListener("click", () => addSpecimen(28));
  $("#syncBtn").addEventListener("click", syncPending);
  $("#serverSamples").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-print-labels]");
    if (button) printSampleLabels(button.dataset.printLabels);
  });
  $("#printLastSampleLabels")?.addEventListener("click", () => {
    if (state.lastClosedSampleId) printSampleLabels(state.lastClosedSampleId);
  });
  $("#dismissLastSampleBtn")?.addEventListener("click", hideLastSampleConfirmation);
  $("#sampleForm").addEventListener("input", updateMuestreoSummary);
  $("#sampleForm").addEventListener("change", updateMuestreoSummary);
  $("#sampleForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (state.isSubmittingSample) return;
    const submitBtn = event.currentTarget.querySelector('button[type="submit"]');
    state.isSubmittingSample = true;
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Guardando...";
    }
    try {
      const sample = await buildSample(event.currentTarget);
      const remisionReused = state.lastSampleRemisionReused;
      const queue = loadQueue();
      const currentOpId = uuid();
      queue.unshift({ batch_id: uuid(), op_id: currentOpId, sample, status: "pending", created_at: new Date().toISOString() });
      saveQueue(queue);
      clearDraft();
      renderQueue();
      const syncResult = await syncPending();
      resetMuestreoForm();
      const synced = (syncResult?.synced || []).find((item) => item.op_id === currentOpId && item.local_id === sample.local_id);
      const failed = Number(syncResult?.failed || 0);
      const conflicts = Number(syncResult?.conflicts || 0);
      if (synced) {
        state.lastClosedSampleId = synced.server_id || null;
        showLastSampleConfirmation(synced.folio, synced.codigo_muestra);
        notify(`Muestra guardada y sincronizada${synced.folio ? ` · folio ${synced.folio}` : ""}.${remisionReused ? " Remision existente reutilizada." : ""}`, "success", "Muestra cerrada");
      } else if (conflicts) {
        showLastSampleConfirmation();
        notify(`Muestra guardada en cola local con ${conflicts} conflicto(s) por revisar.`, "info", "Conflicto en sync");
      } else if (failed) {
        showLastSampleConfirmation();
        notify(`Muestra guardada en cola local (${failed} pendientes). Se sincronizará al reconectar.`, "info", "Sin conexión");
      } else {
        showLastSampleConfirmation();
        notify("Muestra guardada en cola local.", "info", "Muestra en cola");
      }
    } catch (error) {
      notifyError(error);
    } finally {
      state.isSubmittingSample = false;
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Cerrar muestra local";
      }
    }
  });
  window.addEventListener("online", () => {
    setNetworkStatus();
    syncPending();
  });
  window.addEventListener("offline", setNetworkStatus);
  if ("serviceWorker" in navigator && location.search.includes("e2e=")) {
    navigator.serviceWorker.getRegistrations().then((registrations) => registrations.forEach((registration) => registration.unregister()));
  } else if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js");
  }
  setNetworkStatus();
  renderQueue();
  resetInventoryForm();
  await refreshServerData();
}

async function init() {
  setupTabs();
  bindCatalogUi();
  bindInventoryUi();
  bindDailyBreakReportUi();
  bindEnsayeUi();
  bindOperationUi();
  setupEvidenceUi();
  bindMuestreoUi();
  bindAuthUi();
  bindAdminUi();
  const authenticated = await requireAuth();
  if (authenticated) {
    await startApp();
  }
  window.addEventListener("lims:authenticated", () => startApp().catch(notifyError));
}

init();
