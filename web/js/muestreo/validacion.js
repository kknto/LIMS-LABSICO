import { $, $$, escapeHtml } from "../dom.js";
import { selectedCliente, selectedObra, selectedPersonal, selectedRemision, state } from "../shared/state.js";
import { currentSpecimenDrafts, specimenCompleteness } from "./especimenes.js";

export function sampleChecklist() {
  const specimens = specimenCompleteness(currentSpecimenDrafts());
  const observation = $("textarea[name='observaciones']")?.value.trim();
  const evidenceCaptured = Boolean(state.evidenceState.foto || state.evidenceState.firma_residente || state.evidenceState.firma_laboratorista);
  return [
    {
      key: "cliente",
      label: "Cliente seleccionado",
      ready: Boolean(selectedCliente() || $("#clienteSearch")?.value.trim()),
      message: "Seleccione o capture un cliente antes de cerrar la muestra.",
      blocking: true,
      target: "#section-identidad",
    },
    {
      key: "obra",
      label: "Obra seleccionada",
      ready: Boolean(selectedObra() || $("#obraSearch")?.value.trim()),
      message: "Seleccione o capture una obra antes de cerrar la muestra.",
      blocking: true,
      target: "#section-identidad",
    },
    {
      key: "personal",
      label: "Tecnico asignado",
      ready: Boolean(selectedPersonal() || $("#personalSearch")?.value.trim()),
      message: "Seleccione o capture el tecnico responsable antes de cerrar la muestra.",
      blocking: true,
      target: "#section-identidad",
    },
    {
      key: "remision",
      label: "Remision capturada",
      ready: Boolean(selectedRemision() || $("#remisionSearch")?.value.trim()),
      message: "Capture o seleccione el numero de remision antes de cerrar la muestra.",
      blocking: true,
      target: "#section-remision",
    },
    {
      key: "fecha",
      label: "Fecha de muestreo",
      ready: Boolean($("input[name='fecha_muestreo']")?.value),
      message: "Capture la fecha de muestreo antes de cerrar la muestra.",
      blocking: true,
      target: "#section-remision",
    },
    {
      key: "moldes",
      label: "Moldes fisicos unicos",
      ready: specimens.complete,
      message: "Cada especimen requiere un cilindro fisico unico.",
      blocking: true,
      target: "#section-especimenes",
    },
    {
      key: "cantidad",
      label: "4 especimenes o motivo",
      ready: specimens.defaultCount || Boolean(observation),
      message: "Una muestra distinta de 4 especimenes requiere observaciones.",
      blocking: true,
      target: "#section-especimenes",
    },
    {
      key: "evidencia",
      label: evidenceCaptured ? "Evidencia capturada" : "Evidencia pendiente opcional",
      ready: true,
      message: "",
      blocking: false,
      target: "#section-evidencia",
    },
  ];
}

export function renderCloseChecklist() {
  const host = $("#closeChecklist");
  if (!host) return;
  host.innerHTML = sampleChecklist()
    .map((item) => `<div class="check-item ${item.ready ? "ready" : "pending"}" data-check="${escapeHtml(item.key)}">${escapeHtml(item.label)}</div>`)
    .join("");
}

export function validateBeforeClose(focusFirst = false) {
  const failed = sampleChecklist().find((item) => item.blocking && !item.ready);
  if (!failed) return true;
  if (focusFirst && failed.target) {
    const panel = $(failed.target);
    panel?.scrollIntoView({ behavior: "smooth", block: "center" });
    panel?.setAttribute("data-state", "error");
  }
  throw new Error(failed.message);
}