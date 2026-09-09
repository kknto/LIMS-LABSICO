import { state } from "./shared/state.js";
import { fetchJson } from "./api.js";
import { getUser } from "./auth.js";
import { $, escapeHtml, localDateTimeValue } from "./dom.js";
import { notify, notifyError } from "./toast.js";

const FALLA_OPTIONS = ["Cono", "Corte", "Cono y corte", "Hendidura", "Horizontal", "Otro"];
const ESTADO_BADGES = { emitido: "good", rectificado: "warn", borrador: "", anulado: "bad" };

function canManageInformes() {
  return ["administrador", "jefatura_laboratorio"].includes(getUser()?.rol);
}

function jsonHeaders() {
  return { "Content-Type": "application/json" };
}

export async function loadEnsayeReports() {
  state.ensayeReports = await fetchJson("/api/ensayes/reportes");
  renderEnsayeReports();
}

export function renderEnsayeReports() {
  const list = $("#ensayesList");
  if (!list) return;
  const reports = state.ensayeReports || [];
  if (!reports.length) {
    list.classList.add("empty-state");
    list.innerHTML = "Sin reportes de ensaye registrados.";
    return;
  }
  list.classList.remove("empty-state");
  list.innerHTML = reports
    .map((r) => {
      const avance = r.avance || {};
      return `
        <article class="ensaye-card" data-report-card="${escapeHtml(r.id)}">
          <div class="ensaye-card-head">
            <div>
              <strong>${escapeHtml(r.folio)}</strong>
              <span class="muted">${escapeHtml(r.muestra?.codigo_muestra || "")} · ${escapeHtml(r.cliente?.razon_social || "")} · ${escapeHtml(r.obra?.nombre || "")}</span>
            </div>
            <span class="badge ${ESTADO_BADGES[r.estado] || ""}">${escapeHtml(r.estado)}</span>
          </div>
          <div class="ensaye-card-meta">
            <span>Colado ${escapeHtml(formatDate(r.fecha_colado))}</span>
            <span>f'c ${escapeHtml(r.fc_diseno_kg_cm2 ?? "s/d")} kg/cm2</span>
            <span>Edad max ${escapeHtml(r.edad_maxima_dias ?? "s/d")} dias</span>
            <span>${avance.ensayados || 0}/${avance.total || 0} ensayados</span>
          </div>
          <div class="row-actions">
            <button type="button" data-open-report="${escapeHtml(r.id)}">Ver detalle</button>
          </div>
        </article>
      `;
    })
    .join("");
}

export async function openEnsayeReport(reportId) {
  state.ensayeReport = await fetchJson(`/api/ensayes/reportes/${reportId}`);
  renderEnsayeDetail(state.ensayeReport);
}

export function renderEnsayeDetail(report) {
  const container = $("#ensayeDetail");
  if (!container) return;
  container.hidden = false;
  const muestra = report.muestra || {};
  const manage = canManageInformes();
  const emitido = Boolean(report.file_url);
  const approved = Number(report.avance?.aprobados || 0);
  container.innerHTML = `
    <div class="ensaye-detail-head">
      <div>
        <h4>${escapeHtml(report.folio)}</h4>
        <p class="muted">${escapeHtml(muestra.codigo_muestra || "")} · ${escapeHtml(muestra.elemento || "")} · ${escapeHtml(report.cliente?.razon_social || "")} · ${escapeHtml(report.obra?.nombre || "")}</p>
      </div>
      <div class="row-actions">
        ${manage ? `<button id="emitEnsayeReportBtn" type="button" ${approved < 1 || report.estado === "anulado" ? "disabled" : ""}>Emitir ${report.avance?.total === approved ? "informe final" : "informe parcial"}</button>` : ""}
        ${emitido ? `<a class="ensaye-link" href="${escapeHtml(report.file_url)}" target="_blank" download>Ver informe</a><a class="ensaye-link secondary" href="${escapeHtml(report.public_url || report.verify_url || "#")}" target="_blank">Ver QR publico</a>` : ""}
        ${manage && report.estado !== "anulado" && emitido ? `<button id="rectifyEnsayeReportBtn" class="secondary" type="button">Rectificar</button>` : ""}
        ${manage && report.estado !== "anulado" ? `<button id="annulEnsayeReportBtn" class="danger" type="button">Anular</button>` : ""}
        <button id="closeEnsayeDetailBtn" class="secondary" type="button">Cerrar</button>
      </div>
    </div>
    <div class="metrics ensaye-detail-metrics">
      <div><strong>${escapeHtml(formatDate(report.fecha_colado))}</strong><span>Fecha de colado</span></div>
      <div><strong>${escapeHtml(report.fc_diseno_kg_cm2 ?? "s/d")}</strong><span>f'c (kg/cm2)</span></div>
      <div><strong>${escapeHtml(report.edad_maxima_dias ?? "s/d")}</strong><span>Edad max (dias)</span></div>
      <div><strong>${escapeHtml(report.tipo_molde_codigo ?? "s/d")}</strong><span>Tipo de molde</span></div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Esp</th><th>Codigo</th><th>Molde</th><th>Edad</th><th>Programada</th><th>Fecha ensaye</th><th>Masa kg</th><th>Carga kgf</th><th>Resistencia kg/cm2</th><th>Edad real</th><th>Falla</th><th>Estado</th><th></th></tr>
        </thead>
        <tbody id="ensayeSpecimensTable"></tbody>
      </table>
    </div>
    <div id="ensayeCapture" class="ensaye-capture" hidden>
      <h4>Registrar ruptura · <span id="ensayeCaptureSpecimen"></span></h4>
      <div class="grid">
        <label>Fecha <input id="ensayeFecha" type="datetime-local" /></label>
        <label>Masa (kg) <input id="ensayeMasa" type="number" step="0.001" min="0" inputmode="decimal" /></label>
        <label>Carga (kgf) <input id="ensayeCarga" type="number" step="0.01" min="0" inputmode="decimal" /></label>
        <label>Tipo de falla <select id="ensayeFalla"></select></label>
      </div>
      <label>Observaciones <input id="ensayeObservaciones" /></label>
      <div class="row-actions">
        <button id="saveEnsayeBtn" type="button">Guardar resultado</button>
        <button id="cancelEnsayeBtn" class="secondary" type="button">Cancelar</button>
      </div>
    </div>
  `;
  $("#ensayeFalla").innerHTML = FALLA_OPTIONS.map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(f)}</option>`).join("");
  $("#ensayeFecha").value = localDateTimeValue();
  renderEnsayeRows(report.especimenes || []);
  bindEnsayeDetailActions(report.id);
}

export function renderEnsayeRows(specimens) {
  const table = $("#ensayeSpecimensTable");
  if (!table) return;
  if (!specimens.length) {
    table.innerHTML = '<tr><td colspan="13" class="empty-state">Sin especimenes en la muestra</td></tr>';
    return;
  }
  table.innerHTML = specimens
    .map((e) => {
      const r = e.resultado;
      return `
        <tr>
          <td>${escapeHtml(e.numero_consecutivo)}</td>
          <td><strong>${escapeHtml(e.codigo_especimen || e.codigo_fisico)}</strong></td>
          <td>${escapeHtml(e.molde_fisico_codigo || e.tipo_molde_codigo || "")}</td>
          <td>${escapeHtml(e.edad_programada_dias)}</td>
          <td>${escapeHtml(formatDate(e.fecha_ruptura_programada))}</td>
          <td>${escapeHtml(formatDateTime(r?.fecha_ensaye))}</td>
          <td>${escapeHtml(r?.masa_kg ?? "")}</td>
          <td>${escapeHtml(r?.carga_maxima_kgf ?? "")}</td>
          <td>${escapeHtml(r?.resistencia_kg_cm2 ?? "")}</td>
          <td>${escapeHtml(r?.edad_real_dias ?? "")}</td>
          <td>${escapeHtml(r?.tipo_falla || "")}</td>
          <td><span class="badge ${r ? (r.estado === "aprobado" ? "good" : "warn") : ""}">${escapeHtml(r?.estado || e.estado)}</span></td>
          <td>${r ? `${canManageInformes() && r.estado !== "aprobado" ? `<button type="button" class="secondary" data-aprobar="${escapeHtml(r.id)}">Aprobar</button>` : ""}${canManageInformes() ? `<button type="button" class="secondary" data-rectificar-resultado="${escapeHtml(r.id)}">Rectificar</button>` : ""}` : `<button type="button" class="secondary" data-ensayar="${escapeHtml(e.id)}" data-codigo="${escapeHtml(e.codigo_especimen || e.codigo_fisico)}">Ensayar</button>`}</td>
        </tr>
      `;
    })
    .join("");
}

function bindEnsayeDetailActions(reportId) {
  $("#emitEnsayeReportBtn")?.addEventListener("click", () => emitEnsayeReport(reportId).catch(notifyError));
  $("#rectifyEnsayeReportBtn")?.addEventListener("click", () => rectifyEnsayeReport(reportId).catch(notifyError));
  $("#annulEnsayeReportBtn")?.addEventListener("click", () => annulEnsayeReport(reportId).catch(notifyError));
  $("#closeEnsayeDetailBtn")?.addEventListener("click", closeEnsayeDetail);
  $("#saveEnsayeBtn")?.addEventListener("click", () => saveEnsayeResult().catch(notifyError));
  $("#cancelEnsayeBtn")?.addEventListener("click", () => {
    $("#ensayeCapture").hidden = true;
  });
  $("#ensayeSpecimensTable")?.addEventListener("click", (event) => {
    const approve = event.target.closest("button[data-aprobar]");
    if (approve) {
      approveResult(approve.dataset.aprobar, reportId).catch(notifyError);
      return;
    }
    const rectify = event.target.closest("button[data-rectificar-resultado]");
    if (rectify) {
      rectifyResult(rectify.dataset.rectificarResultado, reportId).catch(notifyError);
      return;
    }
    const button = event.target.closest("button[data-ensayar]");
    if (!button) return;
    $("#ensayeCaptureSpecimen").textContent = button.dataset.codigo;
    $("#ensayeCapture").dataset.specimenId = button.dataset.ensayar;
    $("#ensayeFecha").value = localDateTimeValue();
    $("#ensayeMasa").value = "";
    $("#ensayeCarga").value = "";
    $("#ensayeObservaciones").value = "";
    $("#ensayeCapture").hidden = false;
    $("#ensayeCapture").scrollIntoView({ behavior: "smooth", block: "center" });
  });
}

async function approveResult(resultId, reportId) {
  await fetchJson(`/api/resultados/${resultId}/aprobar`, { method: "POST" });
  notify("Resultado aprobado y protegido.", "success", "Aprobación");
  await openEnsayeReport(reportId);
}

async function rectifyResult(resultId, reportId) {
  const reason = prompt("Motivo de la rectificación del resultado:");
  if (!reason?.trim()) return;
  await fetchJson(`/api/resultados/${resultId}/rectificar`, { method: "POST", headers: jsonHeaders(), body: JSON.stringify({ reason: reason.trim() }) });
  notify("Se creó una nueva revisión pendiente de aprobación.", "info", "Rectificación");
  await openEnsayeReport(reportId);
}

export function closeEnsayeDetail() {
  $("#ensayeDetail").hidden = true;
  state.ensayeReport = null;
}

export async function saveEnsayeResult() {
  const capture = $("#ensayeCapture");
  const specimenId = capture?.dataset.specimenId;
  if (!specimenId) return notifyError("Seleccione un especimen para ensayar.");
  const payload = {
    tipo_ensaye: "compresion",
    fecha_ensaye: $("#ensayeFecha").value,
    masa_kg: $("#ensayeMasa").value,
    carga_maxima_kgf: $("#ensayeCarga").value,
    tipo_falla: $("#ensayeFalla").value,
    observaciones: $("#ensayeObservaciones").value,
  };
  await fetchJson(`/api/especimenes/${specimenId}/ensaye`, { method: "POST", headers: jsonHeaders(), body: JSON.stringify(payload) });
  notify("Resultado de ruptura guardado.", "success", "Ensaye registrado");
  capture.hidden = true;
  await loadEnsayeReports();
  await openEnsayeReport(state.ensayeReport.id);
}

export async function emitEnsayeReport(reportId) {
  const result = await fetchJson(`/api/informes/${reportId}/emitir`, { method: "POST" });
  notify(`Informe ${result.folio} emitido con QR para verificacion.`, "success", "Reporte emitido");
  await loadEnsayeReports();
  await openEnsayeReport(reportId);
}

export async function rectifyEnsayeReport(reportId) {
  const reason = prompt("Motivo de la rectificacion (obligatorio):");
  if (!reason || !reason.trim()) return;
  const result = await fetchJson(`/api/informes/${reportId}/rectificar`, { method: "POST", headers: jsonHeaders(), body: JSON.stringify({ reason: reason.trim() }) });
  notify(`Informe ${result.folio} rectificado (version ${result.version}). Reemite el PDF si hace falta.`, "success", "Informe rectificado");
  await loadEnsayeReports();
  await openEnsayeReport(reportId);
}

export async function annulEnsayeReport(reportId) {
  const reason = prompt("Motivo de la anulacion (obligatorio):");
  if (!reason || !reason.trim()) return;
  const result = await fetchJson(`/api/informes/${reportId}/anular`, { method: "POST", headers: jsonHeaders(), body: JSON.stringify({ reason: reason.trim() }) });
  notify(`Informe ${result.folio} anulado. El QR publico lo mostrara como no vigente.`, "info", "Informe anulado");
  closeEnsayeDetail();
  await loadEnsayeReports();
}

export async function loadMuestrasSinReporte() {
  state.ensayeSamplesWithoutReport = await fetchJson("/api/ensayes/muestras-sin-reporte");
  const select = $("#ensayeSampleSelect");
  if (!select) return;
  const muestras = state.ensayeSamplesWithoutReport || [];
  select.innerHTML = muestras.length
    ? muestras
        .map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.codigo_muestra || s.folio)} · ${escapeHtml(s.cliente)} · ${escapeHtml(s.obra)}</option>`)
        .join("")
    : '<option value="">No hay muestras sin reporte</option>';
}

export async function createEnsayeReport() {
  const select = $("#ensayeSampleSelect");
  const muestraId = select?.value;
  if (!muestraId) return notifyError("No hay muestra seleccionada.");
  const report = await fetchJson("/api/ensayes/reportes", { method: "POST", headers: jsonHeaders(), body: JSON.stringify({ muestra_id: muestraId }) });
  notify(`Reporte ${report.folio} creado.`, "success", "Reporte generado");
  $("#newEnsayeReportDialog")?.close();
  await loadEnsayeReports();
  await openEnsayeReport(report.id);
}

export function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("es-MX");
}

export function formatDateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" });
}

export function bindEnsayeUi() {
  $("#newEnsayeReportBtn")?.addEventListener("click", async () => {
    await loadMuestrasSinReporte().catch(notifyError);
    $("#newEnsayeReportDialog")?.showModal();
  });
  $("#newEnsayeReportForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    createEnsayeReport().catch(notifyError);
  });
  $("#cancelNewEnsayeReportBtn")?.addEventListener("click", () => $("#newEnsayeReportDialog")?.close());
  $("#refreshEnsayeReportsBtn")?.addEventListener("click", () => loadEnsayeReports().catch(notifyError));
  $("#ensayesList")?.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-open-report]");
    if (button) openEnsayeReport(button.dataset.openReport).catch(notifyError);
  });
}
