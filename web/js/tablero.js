import { state } from "./shared/state.js";
import { refreshServerData } from "./shared/sync.js";
import { fetchJson } from "./api.js";
import { $, escapeHtml, todayValue } from "./dom.js";
import { setText } from "./shared/ui.js";
import { loadQueue } from "./store.js";
import { notify } from "./toast.js";

export function dashboardTargetTab(action) {
  if (action === "inventario") return "inventario";
  if (action === "offline" || action === "muestras") return "dashboard";
  return "rupturas";
}

export function renderOperationSummary(summary = state.operationSummary) {
  const pendingCount = loadQueue().filter((item) => item.status !== "synced").length;
  setText("#dashboardSamplesToday", summary?.muestras_hoy || 0);
  setText("#dashboardOfflinePending", pendingCount);
  setText("#dashboardToReceive", summary?.especimenes_por_recibir || 0);
  setText("#dashboardToBreak", summary?.especimenes_a_ensayar || 0);
  setText("#dashboardOverdue", summary?.especimenes_vencidos || 0);
  setText("#dashboardInventoryCritical", summary?.inventario_critico || 0);
}

export async function loadOperationSummary() {
  const fecha = $("#dailyBreakDate")?.value || todayValue();
  state.operationSummary = await fetchJson(`/api/operacion/resumen?fecha=${encodeURIComponent(fecha)}`);
  renderOperationSummary(state.operationSummary);
}

export function renderOperationAlerts(alerts = state.operationAlerts) {
  const list = $("#operationAlerts");
  if (!list) return;
  list.innerHTML = alerts.length
    ? alerts
        .map(
          (item) => `
            <li class="alert-card ${escapeHtml(item.severidad || "")}">
              <strong>${escapeHtml(item.tipo)}</strong>
              <div>${escapeHtml(item.mensaje)}</div>
              <div class="muted">${escapeHtml(item.estado || "")}</div>
              <div class="row-actions">
                ${item.especimen_id ? `<button type="button" data-trace-especimen="${escapeHtml(item.especimen_id)}">Ver especimen</button>` : ""}
                <button type="button" data-ack-alert="${escapeHtml(item.id)}">Reconocer</button>
                <button type="button" data-resolve-alert="${escapeHtml(item.id)}">Resolver</button>
              </div>
            </li>
          `,
        )
        .join("")
    : '<li class="muted">Sin alertas operativas</li>';
}

export async function changeAlertState(alertId, action) {
  await fetchJson(`/api/alertas/${encodeURIComponent(alertId)}/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
    body: JSON.stringify({ reason: action === "resolver" ? "Resuelta desde Operacion" : "Reconocida desde Operacion" }),
  });
  notify(action === "resolver" ? "Alerta resuelta." : "Alerta reconocida.", "success");
  await refreshServerData();
}
