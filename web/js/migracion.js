import { state } from "./shared/state.js";
import { refreshServerData } from "./shared/sync.js";
import { fetchJson } from "./api.js";
import { $, escapeHtml } from "./dom.js";
import { setText } from "./shared/ui.js";
import { notify, notifyError } from "./toast.js";
import { traceGrid } from "./trazabilidad.js";

export function csvImportStatusClass(importacion) {
  if (!importacion) return "warn";
  return importacion.filas_error ? "warn" : "good";
}

export function csvImportStatusText(importacion) {
  return importacion ? `${importacion.estado} - ${importacion.nombre_original}` : "Sin archivo analizado";
}

export function renderCsvImport(importacion = state.csvImportState, preview = null) {
  const status = $("#csvImportStatus");
  const summary = $("#csvImportSummary");
  const mappingTable = $("#csvMappingTable");
  const rowsTable = $("#csvRowsTable");
  const canPreview = Boolean(importacion?.id);
  const canExecute = Boolean(importacion?.id && (importacion.filas_validas || preview?.summary?.filas_validas));
  $("#previewCsvBtn").disabled = !canPreview;
  $("#executeCsvBtn").disabled = !canExecute;
  $("#downloadCsvErrorsBtn").disabled = !canPreview;
  setText("#csvRowsTotal", importacion?.total_filas || 0);
  setText("#csvRowsValid", importacion?.filas_validas || 0);
  setText("#csvRowsError", importacion?.filas_error || 0);
  setText("#csvSamplesPreview", preview?.summary?.muestras_estimadas || importacion?.resumen?.muestras_estimadas || 0);
  if (status) {
    status.className = `status-pill ${csvImportStatusClass(importacion)}`;
    status.textContent = csvImportStatusText(importacion);
  }
  const mapped = importacion?.mapeo?.mapped || {};
  if (mappingTable) {
    const entries = Object.entries(mapped);
    mappingTable.innerHTML = entries.length
      ? entries.map(([field, header]) => `<tr><td>${escapeHtml(field)}</td><td>${escapeHtml(header)}</td></tr>`).join("")
      : '<tr><td colspan="2" class="muted">Sin columnas mapeadas</td></tr>';
  }
  if (rowsTable) {
    const rows = Array.isArray(importacion?.filas) ? importacion.filas.slice(0, 80) : [];
    rowsTable.innerHTML = rows.length
      ? rows
          .map((row) => {
            const normalized = row.normalized || {};
            const errors = Array.isArray(row.errores) ? row.errores.join("; ") : "";
            return `<tr>
              <td>${escapeHtml(row.row_number)}</td>
              <td><span class="badge ${row.estado === "error_validacion" ? "bad" : "good"}">${escapeHtml(row.estado)}</span></td>
              <td>${escapeHtml(normalized.cliente || "")}</td>
              <td>${escapeHtml(normalized.obra || "")}</td>
              <td>${escapeHtml(normalized.numero_remision || "")}</td>
              <td>${escapeHtml(normalized.codigo_muestra || "")}</td>
              <td>${escapeHtml(errors)}</td>
            </tr>`;
          })
          .join("")
      : '<tr><td colspan="7" class="muted">Sin filas analizadas</td></tr>';
  }
  if (summary) {
    const resumen = preview?.summary || importacion?.resumen || {};
    const missing = importacion?.mapeo?.missing_required || [];
    summary.className = "trace-result";
    summary.innerHTML = importacion
      ? `${traceGrid([
          ["Encoding", importacion.encoding],
          ["Separador", importacion.delimiter === "\t" ? "Tab" : importacion.delimiter],
          ["Clientes", resumen.clientes_estimados],
          ["Obras", resumen.obras_estimadas],
          ["Remisiones", resumen.remisiones_estimadas],
          ["Muestras", resumen.muestras_estimadas],
          ["Especimenes", resumen.especimenes_estimados],
          ["Resultados", resumen.resultados_estimados],
        ])}${missing.length ? `<div class="notice">Faltan columnas requeridas: ${escapeHtml(missing.join(", "))}</div>` : ""}`
      : "Seleccione un CSV para analizar columnas, errores y datos a importar.";
  }
}

export async function analyzeCsvImport() {
  const file = $("#csvImportFile")?.files?.[0];
  if (!file) return notifyError("Seleccione un archivo CSV para analizar.");
  const form = new FormData();
  form.append("file", file);
  const response = await fetch("/api/importaciones/csv/analizar", {
    method: "POST",
    headers: { "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
    body: form,
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error(payload?.detail || "No se pudo analizar el CSV");
  state.csvImportState = payload;
  renderCsvImport(state.csvImportState);
  notify("CSV analizado. Revise el preview antes de ejecutar.", "success");
}

export async function previewCsvImport() {
  if (!state.csvImportState?.id) return notifyError("Analice primero un CSV.");
  const result = await fetchJson(`/api/importaciones/${encodeURIComponent(state.csvImportState.id)}/previsualizar`, {
    method: "POST",
    headers: { "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
  });
  state.csvImportState = result.importacion;
  renderCsvImport(state.csvImportState, result);
  notify("Previsualizacion generada.", "success");
}

export async function executeCsvImport() {
  if (!state.csvImportState?.id) return notifyError("Analice primero un CSV.");
  const result = await fetchJson(`/api/importaciones/${encodeURIComponent(state.csvImportState.id)}/ejecutar`, {
    method: "POST",
    headers: { "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
  });
  state.csvImportState = await fetchJson(`/api/importaciones/${encodeURIComponent(state.csvImportState.id)}`);
  renderCsvImport(state.csvImportState, result);
  notify("Migracion ejecutada. Revise el resumen y los errores.", result.summary?.filas_error ? "error" : "success");
  await refreshServerData();
}

export function downloadCsvErrors() {
  if (!state.csvImportState?.id) return notifyError("Analice primero un CSV.");
  const link = document.createElement("a");
  link.href = `/api/importaciones/${encodeURIComponent(state.csvImportState.id)}/errores.csv`;
  link.download = `errores-importacion-${state.csvImportState.id}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
}
