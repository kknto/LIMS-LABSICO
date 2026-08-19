import { $, $$, localDateTimeValue } from "../dom.js";
import { selectedCliente, selectedObra, selectedPersonal, selectedRemision, state } from "../shared/state.js";
import { setSectionState, setText } from "../shared/ui.js";
import { loadQueue } from "../store.js";
import { currentSpecimenDrafts, specimenCompleteness } from "./especimenes.js";
import { renderCloseChecklist } from "./validacion.js";

export function updateMuestreoSummary() {
  const cliente = selectedCliente();
  const obra = selectedObra();
  const personal = selectedPersonal();
  const remision = selectedRemision();
  const specimens = specimenCompleteness(currentSpecimenDrafts());
  const queue = loadQueue();
  const pendingCount = queue.filter((item) => item.status !== "synced").length;

  setText("#summaryCliente", cliente?.razon_social || $("#clienteSearch")?.value || "Sin cliente");
  setText("#summaryObra", obra?.nombre || $("#obraSearch")?.value || "Sin obra");
  setText("#summaryRemision", remision?.numero_remision || remision?.folio_interno || $("#remisionSearch")?.value || "Sin remision");
  setText("#summarySpecimens", `${specimens.total}`);
  setText("#summaryMolds", `${specimens.assigned} asignados`);
  setText("#summaryQueue", `${pendingCount}`);

  updateWorkflowStates();
  renderCloseChecklist();
}

export function updateWorkflowStates() {
  const clienteReady = Boolean(selectedCliente() || $("#clienteSearch")?.value.trim());
  const obraReady = Boolean(selectedObra() || $("#obraSearch")?.value.trim());
  const personalReady = Boolean(selectedPersonal() || $("#personalSearch")?.value.trim());
  const remisionReady = Boolean(selectedRemision() || $("#remisionSearch")?.value.trim());
  const fechaReady = Boolean($("input[name='fecha_muestreo']")?.value);
  const specimens = specimenCompleteness(currentSpecimenDrafts());
  const observation = $("textarea[name='observaciones']")?.value.trim();
  const specimenRuleReady = specimens.complete && (specimens.defaultCount || Boolean(observation));

  setSectionState("#section-identidad", clienteReady && obraReady && personalReady);
  setSectionState("#section-remision", remisionReady && fechaReady);
  setSectionState("#section-fresco", true, "Completo", "Completo");
  setSectionState("#section-tiempos", true, "Opcional", "Opcional");
  setSectionState("#section-especimenes", specimenRuleReady);
  setSectionState("#section-evidencia", true, "Listo", "Listo");

  state.muestreoReadiness = {
    "section-identidad": clienteReady && obraReady && personalReady,
    "section-remision": remisionReady && fechaReady,
    "section-fresco": true,
    "section-tiempos": true,
    "section-especimenes": specimenRuleReady,
    "section-evidencia": true,
  };
  renderStepper();

  const allReady = clienteReady && obraReady && personalReady && remisionReady && fechaReady && specimenRuleReady;
  const status = $("#muestreoStatus");
  const close = $("#closeReadiness");
  if (status) {
    status.className = `status-pill ${allReady ? "good" : "warn"}`;
    status.textContent = allReady ? "Listo para cierre" : "Captura incompleta";
  }
  if (close) {
    close.className = `status-pill ${allReady ? "good" : "warn"}`;
    close.textContent = allReady ? "Listo para cerrar" : "Revise datos pendientes";
  }
}

export function renderStepper() {
  const readiness = state.muestreoReadiness || {};
  const steps = $$("#muestreoStepper .step");
  let completed = 0;
  steps.forEach((step) => {
    const ready = readiness[step.dataset.step];
    const isCurrent = step.classList.contains("is-current");
    step.classList.toggle("is-done", ready && !isCurrent);
    step.classList.toggle("is-error", ready === false && !isCurrent);
    if (ready || isCurrent) completed += 1;
  });
  const pct = Math.round((completed / Math.max(steps.length, 1)) * 100);
  const progress = $("#stepperProgress");
  if (progress) progress.style.width = `${Math.max(pct, 4)}%`;
}

export function openSection(id) {
  const panel = $(`#${id}`);
  if (!panel) return;
  const toggle = panel.querySelector(".panel-toggle");
  const wasCollapsed = toggle?.getAttribute("aria-expanded") === "false";
  $$(".panel-toggle").forEach((button) => button.setAttribute("aria-expanded", "false"));
  if (toggle) toggle.setAttribute("aria-expanded", "true");
  $$("#muestreoStepper .step").forEach((step) => step.classList.toggle("is-current", step.dataset.step === id));
  renderStepper();
  if (wasCollapsed) panel.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function formatDuration(ms) {
  if (!Number.isFinite(ms) || ms < 0) return "-";
  const minutes = Math.round(ms / 60000);
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return hours ? `${hours}h ${rest}m` : `${rest}m`;
}

export function updateTiemposSummary() {
  const host = $("#tiemposSummary");
  if (!host) return;
  const salida = $("input[name='salida_planta']")?.value;
  const llegada = $("input[name='llegada_obra']")?.value;
  const inicio = $("input[name='inicio_descarga']")?.value;
  const fin = $("input[name='fin_descarga']")?.value;
  const parts = [];
  if (salida && llegada) parts.push(`Traslado: <span class="duration">${formatDuration(new Date(llegada) - new Date(salida))}</span>`);
  if (inicio && fin) parts.push(`Descarga: <span class="duration">${formatDuration(new Date(fin) - new Date(inicio))}</span>`);
  if (salida && fin) {
    const total = new Date(fin) - new Date(salida);
    const over = total > 120 * 60000;
    parts.push(`Total: <span class="${over ? "over" : "duration"}">${formatDuration(total)}</span>`);
    if (over) parts.push('<span class="over">Supera 120 minutos.</span>');
  }
  host.innerHTML = parts.length ? parts.join(" &middot; ") : "Registre los tiempos para calcular duraciones.";
}

export function updateFrescoAlert() {
  const host = $("#frescoAlert");
  if (!host) return;
  const nominal = Number($("input[name='revenimiento_nominal_cm']")?.value);
  const tolerancia = Number($("input[name='revenimiento_tolerancia_cm']")?.value);
  const obtenido = Number($("input[name='revenimiento_obtenido_cm']")?.value);
  if (!nominal || !tolerancia || !obtenido) {
    host.hidden = true;
    host.textContent = "";
    host.className = "field-alert";
    return;
  }
  const diff = Math.abs(obtenido - nominal);
  if (diff > tolerancia) {
    host.hidden = false;
    host.className = "field-alert";
    host.textContent = `Revenimiento obtenido ${obtenido} cm fuera de tolerancia (${nominal} +/- ${tolerancia} cm). Se generara una alerta de calidad.`;
  } else {
    host.hidden = false;
    host.className = "field-alert warn";
    host.textContent = `Revenimiento dentro de tolerancia (${nominal} +/- ${tolerancia} cm).`;
  }
}

export function bindMuestreoUi() {
  $$(".panel-toggle").forEach((button) => {
    button.addEventListener("click", () => {
      const panel = button.closest(".workflow-panel");
      if (!panel) return;
      const target = panel.id;
      const isOpen = button.getAttribute("aria-expanded") === "true";
      $$(".panel-toggle").forEach((toggle) => toggle.setAttribute("aria-expanded", "false"));
      if (!isOpen) button.setAttribute("aria-expanded", "true");
      $$("#muestreoStepper .step").forEach((step) => step.classList.toggle("is-current", step.dataset.step === target));
      renderStepper();
    });
  });
  $$("#muestreoStepper .step").forEach((step) => {
    step.addEventListener("click", () => openSection(step.dataset.step));
  });
  $$(".now-btn").forEach((button) => {
    button.addEventListener("click", () => {
      const input = $(`input[name="${button.dataset.now}"]`);
      if (input) input.value = localDateTimeValue();
      updateMuestreoSummary();
      updateTiemposSummary();
    });
  });
  $$("input[name='salida_planta'], input[name='llegada_obra'], input[name='inicio_descarga'], input[name='fin_descarga']").forEach((input) => {
    input.addEventListener("change", updateTiemposSummary);
  });
  $$("input[name='revenimiento_obtenido_cm'], input[name='revenimiento_nominal_cm'], input[name='revenimiento_tolerancia_cm']").forEach((input) => {
    input.addEventListener("input", updateFrescoAlert);
  });
  updateTiemposSummary();
  updateFrescoAlert();
}