import { $, escapeHtml } from "./dom.js";

export function notify(message, type = "error", title = "") {
  const host = $("#toastHost");
  if (!host) return;
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.setAttribute("role", type === "error" ? "alert" : "status");
  const label = title || (type === "success" ? "Operacion realizada" : "Revise la captura");
  toast.innerHTML = `
    <div>
      <strong>${escapeHtml(label)}</strong>
      <p>${escapeHtml(message)}</p>
    </div>
    <button type="button" title="Cerrar aviso">x</button>
  `;
  const close = () => toast.remove();
  toast.querySelector("button").addEventListener("click", close);
  host.appendChild(toast);
  setTimeout(close, 6500);
}

export function notifyError(errorOrMessage) {
  notify(errorOrMessage?.message || errorOrMessage || "No se pudo completar la accion.", "error");
}
