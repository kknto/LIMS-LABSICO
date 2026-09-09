import { $, $$ } from "../dom.js";
import { state } from "../shared/state.js";
import { addSpecimen } from "./especimenes.js";
import { idbPut, idbDelete, getEvidenceBlob } from "../offline-db.js";

const draftKey = "lims.muestreoDraft";
const statusIds = { foto: "#photoStatus", firma_residente: "#residentSignatureStatus", firma_laboratorista: "#labSignatureStatus" };
let saveTimer = null;

async function sha256(value) {
  const bytes = new TextEncoder().encode(value);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function updateEvidenceStatus(type, status, label) {
  const statusEl = $(statusIds[type]);
  if (statusEl) {
    statusEl.className = `local-status ${status}`;
    statusEl.textContent = label;
  }
}

export function serializeDraft() {
  const form = $("#sampleForm");
  if (!form) return null;
  const data = Object.fromEntries(new FormData(form).entries());
  return {
    saved_at: new Date().toISOString(),
    fields: data,
    specimens: $$(".specimen-row").map((row) => ({
      tipo_molde_codigo: row.querySelector('[name="tipo_molde_codigo"]')?.value || "",
      inventario_item_codigo: row.querySelector('[name="inventario_item_codigo"]')?.value || "",
      edad_programada_dias: Number(row.querySelector('[name="edad_programada_dias"]')?.value || 0),
    })),
    evidence: {
      foto: state.evidenceState.foto || null,
      firma_residente: state.evidenceState.firma_residente || null,
      firma_laboratorista: state.evidenceState.firma_laboratorista || null,
    },
  };
}

export function saveDraft() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    const draft = serializeDraft();
    if (!draft) return;
    localStorage.setItem(draftKey, JSON.stringify(draft));
    idbPut("drafts", "muestreo", draft).catch(() => {});
  }, 600);
}

export function bindDraftAutoSave() {
  $("#sampleForm")?.addEventListener("input", saveDraft);
  $("#sampleForm")?.addEventListener("change", saveDraft);
}

export function clearDraft() {
  localStorage.removeItem(draftKey);
  idbDelete("drafts", "muestreo").catch(() => {});
  const banner = $("#draftBanner");
  if (banner) banner.hidden = true;
}

function restoreSignature(type, canvasSelector, evidence) {
  if (!evidence) return;
  const canvas = $(canvasSelector);
  if (!canvas) return;
  const payload = evidence.metadata?.payload;
  if (!payload) return;
  const img = new Image();
  img.onload = () => {
    const context = canvas.getContext("2d");
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.drawImage(img, 0, 0, canvas.width, canvas.height);
    state.evidenceState[type] = evidence;
    updateEvidenceStatus(type, "pending", "restaurada del borrador");
  };
  img.src = payload;
}

export function restoreDraft() {
  let raw = null;
  try {
    raw = localStorage.getItem(draftKey);
  } catch {
    return false;
  }
  if (!raw) return false;
  let draft;
  try {
    draft = JSON.parse(raw);
  } catch {
    return false;
  }
  const form = $("#sampleForm");
  if (!form) return false;
  const fields = draft.fields || {};
  for (const element of form.elements) {
    if (!element.name) continue;
    const value = fields[element.name];
    if (value === undefined || value === null) continue;
    element.value = value;
  }
  const container = $("#specimens");
  if (container) container.innerHTML = "";
  for (const spec of Array.isArray(draft.specimens) ? draft.specimens : []) {
    addSpecimen(spec.edad_programada_dias || 28, spec.tipo_molde_codigo || "E-15x30", spec.inventario_item_codigo || "");
  }
  restoreSignature("firma_residente", "#residentSignatureCanvas", draft.evidence?.firma_residente);
  restoreSignature("firma_laboratorista", "#labSignatureCanvas", draft.evidence?.firma_laboratorista);
  if (draft.evidence?.foto) {
    state.evidenceState.foto = draft.evidence.foto;
    const preview = $("#photoPreview");
    getEvidenceBlob(draft.evidence.foto.client_local_id).then((blob) => {
      if (blob && preview) preview.innerHTML = `<img alt="Foto de campo" src="${URL.createObjectURL(blob)}" />`;
      updateEvidenceStatus("foto", blob ? "pending" : "bad", blob ? "restaurada del borrador" : "archivo local faltante");
    }).catch(() => updateEvidenceStatus("foto", "bad", "archivo local faltante"));
  }
  const banner = $("#draftBanner");
  if (banner) {
    banner.hidden = false;
    const dateEl = $("#draftBannerDate");
    if (dateEl) dateEl.textContent = new Date(draft.saved_at).toLocaleString();
  }
  $("#discardDraftBtn")?.addEventListener("click", () => {
    clearDraft();
    state.evidenceState = { foto: null, firma_residente: null, firma_laboratorista: null };
    const preview = $("#photoPreview");
    if (preview) preview.textContent = "Sin foto";
    updateEvidenceStatus("foto", "", "pendiente");
    updateEvidenceStatus("firma_residente", "", "pendiente");
    updateEvidenceStatus("firma_laboratorista", "", "pendiente");
    window.location.reload();
  });
  return true;
}
