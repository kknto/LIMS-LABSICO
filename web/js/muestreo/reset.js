import { $, localDateTimeValue } from "../dom.js";
import { selectedCliente, selectedObra, selectedPersonal, selectedRemision, state } from "../shared/state.js";
import { renderClienteSelect, renderObraSelect, renderPersonalSelect, renderRemisionSelect } from "../catalogos.js";
import { addSpecimen } from "./especimenes.js";
import { openSection, updateFrescoAlert, updateMuestreoSummary, updateTiemposSummary } from "./resumen.js";

export function resetMuestreoForm() {
  const form = $("#sampleForm");
  if (!form) return;
  const cliente = selectedCliente();
  const obra = selectedObra();
  const personal = selectedPersonal();
  const remision = selectedRemision();
  form.reset();

  if (cliente) $("#clienteSearch").value = cliente.razon_social || cliente.codigo || "";
  if (obra) $("#obraSearch").value = obra.nombre || obra.codigo || "";
  if (personal) $("#personalSearch").value = personal.nombre || personal.email || "";
  if (remision) {
    $("#remisionSearch").value = remision.numero_remision || remision.folio_interno || "";
    if (remision.concretera) $("input[name='concretera']").value = remision.concretera;
    if (remision.camion) $("input[name='camion']").value = remision.camion;
    if (remision.volumen_m3) $("input[name='volumen_m3']").value = remision.volumen_m3;
  }
  renderClienteSelect();
  renderObraSelect();
  renderPersonalSelect();
  renderRemisionSelect();

  $("input[name='fecha_muestreo']").value = localDateTimeValue();

  const container = $("#specimens");
  if (container) container.innerHTML = "";
  const inventory = Array.isArray(state.catalogCache.inventario_disponible) ? state.catalogCache.inventario_disponible : [];
  const defaults = inventory.filter((item) => item.tipo_molde_codigo === "E-15x30").slice(0, 4);
  addSpecimen(7, "E-15x30", defaults[0]?.codigo || "");
  addSpecimen(14, "E-15x30", defaults[1]?.codigo || "");
  addSpecimen(28, "E-15x30", defaults[2]?.codigo || "");
  addSpecimen(28, "E-15x30", defaults[3]?.codigo || "");

  state.evidenceState = { foto: null, firma_residente: null, firma_laboratorista: null };
  const photoPreview = $("#photoPreview");
  if (photoPreview) photoPreview.textContent = "Sin foto";
  const photoInput = $("#photoInput");
  if (photoInput) photoInput.value = "";
  ["foto", "firma_residente", "firma_laboratorista"].forEach((type) => {
    const hidden = $(`input[name='${type}']`);
    if (hidden) hidden.value = "";
  });
  ["#residentSignatureCanvas", "#labSignatureCanvas"].forEach((selector) => {
    const canvas = $(selector);
    if (canvas) canvas.getContext("2d")?.clearRect(0, 0, canvas.width, canvas.height);
  });
  [["#photoStatus", "pendiente"], ["#residentSignatureStatus", "pendiente"], ["#labSignatureStatus", "pendiente"]].forEach(([selector, label]) => {
    const el = $(selector);
    if (el) {
      el.className = "local-status";
      el.textContent = label;
    }
  });

  updateTiemposSummary();
  updateFrescoAlert();
  updateMuestreoSummary();
  openSection("section-identidad");
  state.lastSampleRemisionReused = false;
}

export function showLastSampleConfirmation(folio, codigo) {
  const banner = $("#lastSampleConfirmation");
  if (!banner) return;
  $("#lastSampleFolio").textContent = folio ? `Folio ${folio}` : "Muestra en cola local";
  $("#lastSampleCodigo").textContent = codigo || "";
  banner.hidden = false;
}

export function hideLastSampleConfirmation() {
  const banner = $("#lastSampleConfirmation");
  if (banner) banner.hidden = true;
  state.lastClosedSampleId = null;
}