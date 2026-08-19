import { $, escapeHtml } from "../dom.js";

export function sanitizePhoneValue(value) {
  return String(value || "").replace(/[^0-9+()\s.-]/g, "").slice(0, 30);
}

export function validatePhoneValue(value) {
  const phone = String(value || "").trim();
  if (!phone) return true;
  const digits = phone.replace(/\D/g, "");
  return /^[0-9+()\s.-]{7,30}$/.test(phone) && digits.length >= 7 && digits.length <= 15;
}

export function setText(id, value) {
  const element = $(id);
  if (element) element.textContent = value;
}

export function setSectionState(id, ready, labelReady = "Completo", labelPending = "Incompleto") {
  const panel = $(id);
  if (!panel) return;
  panel.dataset.state = ready ? "ready" : "pending";
  const badge = panel.querySelector(".section-state");
  if (badge) badge.textContent = ready ? labelReady : labelPending;
}

export function statusBadge(status) {
  const bad = ["vencida", "sin_fecha", "baja", "danado"].includes(status);
  const warn = ["por_vencer", "requiere_revision", "mantenimiento", "en_limpieza"].includes(status);
  const good = ["vigente", "disponible", "bueno", "no_requiere"].includes(status);
  return `<span class="badge ${bad ? "bad" : warn ? "warn" : good ? "good" : ""}">${escapeHtml(status || "sin dato")}</span>`;
}
