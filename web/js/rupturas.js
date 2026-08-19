import { state } from "./shared/state.js";
import { fetchJson } from "./api.js";
import { $, escapeHtml, todayValue } from "./dom.js";
import { setText } from "./shared/ui.js";
import { notifyError } from "./toast.js";

export function renderDailyBreakReport(report = state.dailyBreakReport) {
  state.dailyBreakReport = report;
  const metrics = dailyBreakMetrics(report);
  setText("#dailyBreakTotal", metrics.total);
  setText("#dailyBreakOverdue", metrics.vencidos);
  setText("#dailyBreakReady", metrics.listos);
  setText("#dailyBreakCuring", metrics.curado);
  setText("#dailyBreakTested", metrics.ensayados);
  const table = $("#dailyBreakReportTable");
  if (table) table.innerHTML = renderDailyBreakRows(report);
}

export async function loadDailyBreakReport() {
  const dateInput = $("#dailyBreakDate");
  const endDateInput = $("#dailyBreakEndDate");
  const fecha = dateInput?.value || todayValue();
  if (dateInput && !dateInput.value) dateInput.value = fecha;
  if (endDateInput && endDateInput.value && endDateInput.value < fecha) {
    endDateInput.value = fecha;
  }
  state.dailyBreakReport = await fetchJson(dailyBreakQuery(fecha, $("#dailyBreakIncludeOverdue").checked, $("#dailyBreakIncludeTested").checked, endDateInput?.value || ""));
  renderDailyBreakReport(state.dailyBreakReport);
}

export function printDailyBreakReport() {
  if (!state.dailyBreakReport) return notifyError("Consulte primero el reporte diario.");
  const win = window.open("", "_blank");
  if (!win) return notifyError("El navegador bloqueo la ventana de impresion.");
  win.document.write(printableDailyBreakHtml(state.dailyBreakReport));
  win.document.close();
  win.focus();
  win.print();
}

export function exportDailyBreakReport() {
  if (!state.dailyBreakReport) return notifyError("Consulte primero el reporte diario.");
  const blob = new Blob([dailyBreakCsv(state.dailyBreakReport)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `rupturas-${reportRangeLabel(state.dailyBreakReport).replaceAll(" ", "-") || todayValue()}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function bindDailyBreakReportUi() {
  const dateInput = $("#dailyBreakDate");
  const endDateInput = $("#dailyBreakEndDate");
  if (dateInput && !dateInput.value) dateInput.value = todayValue();
  if (endDateInput && !endDateInput.value) endDateInput.value = todayValue();
  $("#loadDailyBreakReportBtn").addEventListener("click", () => loadDailyBreakReport().catch(notifyError));
  $("#printDailyBreakReportBtn").addEventListener("click", printDailyBreakReport);
  $("#exportDailyBreakReportBtn").addEventListener("click", exportDailyBreakReport);
  $("#dailyBreakNext30Btn").addEventListener("click", () => {
    const start = todayValue();
    const end = new Date(`${start}T00:00:00`);
    end.setDate(end.getDate() + 30);
    $("#dailyBreakDate").value = start;
    $("#dailyBreakEndDate").value = end.toISOString().slice(0, 10);
    loadDailyBreakReport().catch(notifyError);
  });
  ["#dailyBreakDate", "#dailyBreakEndDate", "#dailyBreakIncludeOverdue", "#dailyBreakIncludeTested"].forEach((selector) => {
    $(selector).addEventListener("change", () => loadDailyBreakReport().catch(notifyError));
  });
  renderDailyBreakReport({ especimenes: [], totales: {} });
}

export function dailyBreakQuery(fecha, includeVencidos, includeEnsayados, fechaFin = "") {
  const params = new URLSearchParams({
    fecha_inicio: fecha,
    include_vencidos: includeVencidos ? "true" : "false",
    include_ensayados: includeEnsayados ? "true" : "false",
  });
  if (fechaFin) params.set("fecha_fin", fechaFin);
  return `/api/reportes/rupturas-diarias?${params.toString()}`;
}

export function renderDailyBreakRows(report) {
  const rows = Array.isArray(report?.especimenes) ? report.especimenes : [];
  if (!rows.length) return '<tr><td colspan="13" class="empty-state">Sin cilindros programados para la fecha seleccionada</td></tr>';
  return rows
    .map((item) => {
      const muestra = item.muestra || {};
      const remision = item.remision || {};
      const cliente = item.cliente || {};
      const obra = item.obra || {};
      return `
        <tr class="${item.grupo === "vencido" ? "overdue-row" : ""}">
          <td><strong>${escapeHtml(item.codigo_especimen)}</strong><div class="muted">${escapeHtml(item.grupo)}</div></td>
          <td>${escapeHtml(remision.numero_remision || remision.folio_interno || "")}</td>
          <td>${escapeHtml(muestra.codigo_muestra || muestra.folio || "")}</td>
          <td>${escapeHtml(cliente.razon_social || "")}</td>
          <td>${escapeHtml(obra.nombre || "")}</td>
          <td>${escapeHtml(muestra.elemento || "")}</td>
          <td>${escapeHtml(item.edad_programada_dias)} dias</td>
          <td>${escapeHtml(item.molde_fisico_codigo || "")}</td>
          <td>${escapeHtml(item.ubicacion_codigo || "")}</td>
          <td>${formatDateTime(item.fecha_ruptura_programada)}</td>
          <td>${formatDateTime(item.fecha_ruptura_limite)}</td>
          <td><span class="badge ${item.grupo === "vencido" ? "bad" : "good"}">${escapeHtml(item.estado)}</span></td>
          <td class="row-actions"><a href="${escapeHtml(item.verify_url || "#")}" target="_blank">QR</a></td>
        </tr>
      `;
    })
    .join("");
}

export function dailyBreakMetrics(report) {
  const totals = report?.totales || {};
  const byState = totals.por_estado || {};
  return {
    total: totals.total || 0,
    vencidos: totals.vencidos || 0,
    listos: byState.listo_ruptura || 0,
    curado: byState.recibido_curado || 0,
    ensayados: byState.ensayado || 0,
  };
}

export function dailyBreakCsv(report) {
  const headers = ["codigo_especimen", "remision", "muestra", "cliente", "obra", "elemento", "edad_dias", "molde_fisico", "ubicacion", "fecha_programada", "fecha_limite", "estado", "grupo"];
  const rows = (report?.especimenes || []).map((item) => [
    item.codigo_especimen,
    item.remision?.numero_remision || item.remision?.folio_interno || "",
    item.muestra?.codigo_muestra || item.muestra?.folio || "",
    item.cliente?.razon_social || "",
    item.obra?.nombre || "",
    item.muestra?.elemento || "",
    item.edad_programada_dias,
    item.molde_fisico_codigo || "",
    item.ubicacion_codigo || "",
    item.fecha_ruptura_programada || "",
    item.fecha_ruptura_limite || "",
    item.estado || "",
    item.grupo || "",
  ]);
  return [headers, ...rows].map((row) => row.map(csvCell).join(",")).join("\r\n");
}

export function printableDailyBreakHtml(report) {
  const metrics = dailyBreakMetrics(report);
  const range = reportRangeLabel(report);
  const rows = (report?.especimenes || [])
    .map(
      (item) => `
        <tr>
          <td>${escapeHtml(item.codigo_especimen)}</td>
          <td>${escapeHtml(item.remision?.numero_remision || item.remision?.folio_interno || "")}</td>
          <td>${escapeHtml(item.muestra?.codigo_muestra || item.muestra?.folio || "")}</td>
          <td>${escapeHtml(item.cliente?.razon_social || "")}</td>
          <td>${escapeHtml(item.obra?.nombre || "")}</td>
          <td>${escapeHtml(item.edad_programada_dias)} dias</td>
          <td>${escapeHtml(item.molde_fisico_codigo || "")}</td>
          <td>${escapeHtml(item.ubicacion_codigo || "")}</td>
          <td>${formatDateTime(item.fecha_ruptura_programada)}</td>
          <td>${escapeHtml(item.estado || "")}</td>
        </tr>
      `,
    )
    .join("");
  return `
    <html>
      <head>
        <title>Rupturas ${escapeHtml(range)}</title>
        <style>
          body{font-family:Arial,sans-serif;margin:20px;color:#15211d}
          header{border-bottom:2px solid #155f55;margin-bottom:14px;padding-bottom:10px}
          h1{font-size:20px;margin:0 0 4px}
          .metrics{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin:12px 0}
          .metrics div{border:1px solid #d7ded8;padding:8px}
          table{border-collapse:collapse;width:100%;font-size:11px}
          th,td{border:1px solid #d7ded8;padding:5px;text-align:left;vertical-align:top}
          th{background:#f4f6f3}
          footer{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:38px}
          footer div{border-top:1px solid #15211d;padding-top:6px}
        </style>
      </head>
      <body>
        <header><strong>LABSICO</strong><h1>Reporte de cilindros a ensayar</h1><span>Periodo: ${escapeHtml(range)}</span></header>
        <section class="metrics">
          <div><strong>${metrics.total}</strong><br>Total</div>
          <div><strong>${metrics.vencidos}</strong><br>Vencidos</div>
          <div><strong>${metrics.listos}</strong><br>Listos</div>
          <div><strong>${metrics.curado}</strong><br>En curado</div>
          <div><strong>${metrics.ensayados}</strong><br>Ensayados</div>
        </section>
        <table>
          <thead><tr><th>Especimen</th><th>Remision</th><th>Muestra</th><th>Cliente</th><th>Obra</th><th>Edad</th><th>Molde</th><th>Ubicacion</th><th>Programada</th><th>Estado</th></tr></thead>
          <tbody>${rows || '<tr><td colspan="10">Sin cilindros programados</td></tr>'}</tbody>
        </table>
        <footer><div>Responsable de laboratorio</div><div>Observaciones</div></footer>
      </body>
    </html>
  `;
}

export function csvCell(value) {
  const text = String(value ?? "");
  return `"${text.replaceAll('"', '""')}"`;
}

export function reportRangeLabel(report) {
  if (!report) return "";
  const start = report.fecha_inicio || report.fecha || "";
  const end = report.fecha_fin || start;
  return start === end ? start : `${start} a ${end}`;
}

export function formatDateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" });
}
