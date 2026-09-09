import { $, $$ } from "../dom.js";
import { state } from "../shared/state.js";
import { notifyError } from "../toast.js";
import { renderCloseChecklist } from "./validacion.js";
import { saveDraft } from "./draft.js";
import { saveEvidenceBlob, deleteEvidenceBlob } from "../offline-db.js";
import { uuid } from "../store.js";

export async function hashText(value) {
  const bytes = new TextEncoder().encode(value);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function hashBuffer(buffer) {
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function setEvidenceStatus(type, status, label) {
  const statusIds = {
    foto: "#photoStatus",
    firma_residente: "#residentSignatureStatus",
    firma_laboratorista: "#labSignatureStatus",
  };
  const hidden = $(`input[name='${type}']`);
  const statusEl = $(statusIds[type]);
  if (statusEl) {
    statusEl.className = `local-status ${status}`;
    statusEl.textContent = label;
  }
  if (hidden) hidden.value = state.evidenceState[type]?.storage_label || "";
  renderCloseChecklist();
}

export async function handlePhotoFile(file) {
  if (!file) return;
  const buffer = await file.arrayBuffer();
  const sha256 = await hashBuffer(buffer);
  const clientLocalId = uuid();
  await saveEvidenceBlob(clientLocalId, file);
  const preview = $("#photoPreview");
  if (preview) {
    const url = URL.createObjectURL(file);
    preview.innerHTML = `<img alt="Foto de campo" src="${url}" />`;
  }
  state.evidenceState.foto = {
    mime_type: file.type || "image/jpeg",
    client_local_id: clientLocalId,
    sha256,
    captured_at: new Date().toISOString(),
    storage_label: `${file.name}:${sha256.slice(0, 10)}`,
    metadata: { filename: file.name, size: file.size, local_only: true, available: true },
  };
  setEvidenceStatus("foto", "pending", "capturada local");
  saveDraft();
}

export function setupSignaturePad(canvasSelector, clearSelector, type) {
  const canvas = $(canvasSelector);
  if (!canvas) return;
  const context = canvas.getContext("2d");
  context.lineWidth = 2.2;
  context.lineCap = "round";
  context.strokeStyle = "#15211d";
  let drawing = false;
  let dirty = false;

  const point = (event) => {
    const rect = canvas.getBoundingClientRect();
    const touch = event.touches?.[0];
    const clientX = touch ? touch.clientX : event.clientX;
    const clientY = touch ? touch.clientY : event.clientY;
    return {
      x: ((clientX - rect.left) / rect.width) * canvas.width,
      y: ((clientY - rect.top) / rect.height) * canvas.height,
    };
  };
  const start = (event) => {
    event.preventDefault();
    drawing = true;
    const p = point(event);
    context.beginPath();
    context.moveTo(p.x, p.y);
  };
  const move = (event) => {
    if (!drawing) return;
    event.preventDefault();
    const p = point(event);
    context.lineTo(p.x, p.y);
    context.stroke();
    dirty = true;
  };
  const finish = async () => {
    if (!drawing) return;
    drawing = false;
    if (!dirty) return;
    const payload = canvas.toDataURL("image/png");
    const blob = await (await fetch(payload)).blob();
    const sha256 = await hashBuffer(await blob.arrayBuffer());
    const clientLocalId = state.evidenceState[type]?.client_local_id || uuid();
    await saveEvidenceBlob(clientLocalId, blob);
    state.evidenceState[type] = {
      client_local_id: clientLocalId,
      mime_type: "image/png",
      sha256,
      captured_at: new Date().toISOString(),
      storage_label: `${type}:${sha256.slice(0, 10)}`,
      metadata: { schema: "lims-signature-v1", payload, local_only: true },
    };
    setEvidenceStatus(type, "pending", "capturada local");
    saveDraft();
  };
  canvas.addEventListener("pointerdown", start);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerup", finish);
  canvas.addEventListener("pointerleave", finish);
  canvas.addEventListener("touchstart", start, { passive: false });
  canvas.addEventListener("touchmove", move, { passive: false });
  canvas.addEventListener("touchend", finish);
  $(clearSelector)?.addEventListener("click", () => {
    context.clearRect(0, 0, canvas.width, canvas.height);
    dirty = false;
    const evidenceId = state.evidenceState[type]?.client_local_id;
    state.evidenceState[type] = null;
    if (evidenceId) deleteEvidenceBlob(evidenceId).catch(() => {});
    setEvidenceStatus(type, "", "pendiente");
    saveDraft();
  });
}

export function setupEvidenceUi() {
  $("#photoInput")?.addEventListener("change", (event) => {
    handlePhotoFile(event.target.files?.[0]).catch(notifyError);
  });
  setupSignaturePad("#residentSignatureCanvas", "#clearResidentSignatureBtn", "firma_residente");
  setupSignaturePad("#labSignatureCanvas", "#clearLabSignatureBtn", "firma_laboratorista");
}
