import { state } from "./shared/state.js";
import { fetchJson } from "./api.js";
import { $, escapeHtml } from "./dom.js";
import { notify, notifyError } from "./toast.js";
import { getUser } from "./auth.js";

export function traceEmptyMessage() {
  return "Capture o escanee un codigo para consultar su trazabilidad.";
}

export function traceGrid(items) {
  return `<div class="trace-grid">${items
    .map(([label, value]) => `<div><span>${escapeHtml(label)}</span><strong>${escapeHtml(value || "-")}</strong></div>`)
    .join("")}</div>`;
}

export function lifecycleHtml(steps = []) {
  if (!Array.isArray(steps) || !steps.length) return "";
  return `<div class="lifecycle">${steps.map((step) => `<span class="lifecycle-step ${escapeHtml(step.status)}">${escapeHtml(step.label)}</span>`).join("")}</div>`;
}

export function renderTraceResult(result = state.traceabilityResult) {
  const host = $("#traceResult");
  if (!host) return;
  if (!result) {
    host.className = "trace-result empty-state";
    host.textContent = traceEmptyMessage();
    return;
  }
  host.className = "trace-result";
  const payload = result.resumen || {};
  if (result.tipo === "especimen") {
    const canOperate = ["administrador", "jefatura_laboratorio", "tecnico_laboratorio"].includes(getUser()?.rol);
    host.innerHTML = `
      <div class="trace-card">
        <div class="trace-head">
          <div><span class="eyebrow">Especimen</span><h3>${escapeHtml(payload.codigo || payload.codigo_especimen)}</h3></div>
          <span class="badge good">${escapeHtml(payload.estado)}</span>
        </div>
        ${traceGrid([
          ["Cliente", payload.cliente?.razon_social],
          ["Obra", payload.obra?.nombre],
          ["Remision", payload.remision?.numero_remision || payload.remision?.folio_interno],
          ["Muestra", payload.muestra?.codigo_muestra || payload.muestra?.folio],
          ["Edad", payload.edad_programada_dias ? `${payload.edad_programada_dias} dias` : ""],
          ["Molde fisico", payload.molde_fisico?.codigo],
          ["Ubicacion", payload.ubicacion?.codigo],
          ["Ruptura", formatTraceDate(payload.fecha_ruptura_programada)],
        ])}
        ${lifecycleHtml(payload.lifecycle)}
        <div class="row-actions">
          ${payload.verify_url ? `<a href="${escapeHtml(payload.verify_url)}" target="_blank">Ver QR publico</a>` : ""}
          ${payload.remision?.id ? `<button type="button" data-open-remision="${escapeHtml(payload.remision.id)}">Expediente remision</button>` : ""}
          <button type="button" data-print-trace-label>Etiqueta</button>
          ${canOperate && ["creado_campo", "en_transito"].includes(payload.estado) ? `<button type="button" data-receive-specimen="${escapeHtml(payload.id)}">Recibir en curado</button>` : ""}
          ${canOperate && payload.molde_fisico?.codigo ? `<button type="button" data-release-specimen="${escapeHtml(payload.id)}">Liberar molde</button>` : ""}
          ${canOperate && payload.estado === "recibido_curado" ? `<button type="button" data-ready-specimen="${escapeHtml(payload.id)}">Mover a ruptura</button>` : ""}
        </div>
      </div>
    `;
    return;
  }
  if (result.tipo === "remision") {
    const muestras = Array.isArray(payload.muestras) ? payload.muestras : [];
    host.innerHTML = `
      <div class="trace-card">
        <div class="trace-head">
          <div><span class="eyebrow">Remision</span><h3>${escapeHtml(payload.numero_remision || payload.folio_interno)}</h3></div>
          <span class="badge good">${escapeHtml(payload.estado)}</span>
        </div>
        ${traceGrid([
          ["Cliente", payload.cliente],
          ["Obra", payload.obra],
          ["Concretera", payload.concretera],
          ["Muestras", muestras.length],
        ])}
        <ul>${muestras.map((sample) => `<li><strong>${escapeHtml(sample.codigo_muestra || sample.folio)}</strong><div class="muted">${escapeHtml(sample.elemento || "")}</div><div class="muted">${(sample.especimenes || []).map((e) => e.codigo_especimen || e.codigo_fisico).join(", ")}</div></li>`).join("") || '<li class="muted">Sin muestras</li>'}</ul>
      </div>
    `;
    return;
  }
  if (result.tipo === "muestra") {
    const specimens = Array.isArray(payload.especimenes) ? payload.especimenes : [];
    host.innerHTML = `
      <div class="trace-card">
        <div class="trace-head">
          <div><span class="eyebrow">Muestra</span><h3>${escapeHtml(payload.codigo_muestra || payload.folio)}</h3></div>
          <span class="badge good">${escapeHtml(payload.estado)}</span>
        </div>
        ${traceGrid([
          ["Cliente", payload.cliente],
          ["Obra", payload.obra],
          ["Remision", payload.numero_remision || payload.remision_folio],
          ["Especimenes", specimens.length],
        ])}
        <div class="row-actions"><button type="button" data-print-sample-from-trace="${escapeHtml(payload.id)}">Etiquetas QR</button>${payload.remision_id ? `<button type="button" data-open-remision="${escapeHtml(payload.remision_id)}">Expediente remision</button>` : ""}</div>
      </div>
    `;
    return;
  }
  const item = payload.item || {};
  const specimen = payload.asignacion_activa?.especimen;
  host.innerHTML = `
    <div class="trace-card">
      <div class="trace-head">
        <div><span class="eyebrow">Inventario</span><h3>${escapeHtml(item.codigo)}</h3></div>
        <span class="badge ${item.disponible_uso ? "good" : "warn"}">${escapeHtml(item.estado)}</span>
      </div>
      ${traceGrid([
        ["Categoria", item.categoria],
        ["Tipo molde", item.tipo_molde_codigo],
        ["Ubicacion", item.ubicacion_codigo],
        ["Calibracion", item.calibration_status],
      ])}
      ${specimen ? `<div class="notice">Asignado a ${escapeHtml(specimen.codigo_especimen || specimen.codigo_fisico)} - ${escapeHtml(specimen.estado)}</div>` : ""}
    </div>
  `;
}

export function formatTraceDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" });
}

export async function searchTraceability() {
  const q = $("#traceSearchInput")?.value.trim();
  if (!q) return notifyError("Capture un codigo o QR para buscar.");
  state.traceabilityResult = await fetchJson(`/api/trazabilidad/buscar?q=${encodeURIComponent(q)}`);
  renderTraceResult(state.traceabilityResult);
  notify("Trazabilidad encontrada.", "success", "Trazabilidad");
}

export async function openRemisionTrace(remisionId) {
  state.traceabilityResult = { tipo: "remision", resumen: await fetchJson(`/api/remisiones/${encodeURIComponent(remisionId)}/expediente`) };
  renderTraceResult(state.traceabilityResult);
  notify("Expediente de remision cargado.", "success", "Trazabilidad");
}

export async function receiveTraceSpecimen(id) {
  const ubicacion = prompt("Código de ubicación de curado:", "PILA-01")?.trim();
  if (!ubicacion) return;
  await fetchJson(`/api/especimenes/${id}/recepcion`, { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ ubicacion_codigo: ubicacion }) });
  notify("Espécimen recibido y ubicado.", "success", "Recepción");
  await searchTraceability();
}

export async function releaseTraceSpecimen(id) {
  const reason = prompt("Motivo de liberación del molde:", "Desmoldeo para curado")?.trim();
  if (!reason) return;
  await fetchJson(`/api/especimenes/${id}/liberar-molde`, { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ estado: "disponible", reason }) });
  notify("Molde liberado al inventario.", "success", "Desmoldeo");
  await searchTraceability();
}

export async function readyTraceSpecimen(id) {
  await fetchJson(`/api/especimenes/${id}/movimientos`, { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ ubicacion_codigo: "RUPTURA", estado: "listo_ruptura" }) });
  notify("Espécimen trasladado a ruptura.", "success", "Curado");
  await searchTraceability();
}
