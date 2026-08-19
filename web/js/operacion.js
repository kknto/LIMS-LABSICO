import { escapeHtml } from "./dom.js";

export function queueStatusLabel(item) {
  if (!item) return "pendiente";
  return item.error || item.status || "pending";
}
