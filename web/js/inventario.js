import { state } from "./shared/state.js";
import { refreshServerData } from "./shared/sync.js";
import { $, escapeHtml, todayValue } from "./dom.js";
import { statusBadge } from "./shared/ui.js";
import { notify, notifyError } from "./toast.js";

export function inventoryCalibrationLabel(item) {
  if (!item?.requiere_calibracion) return "no_requiere";
  return item.calibration_status || "sin_fecha";
}

export function renderInventoryMetrics() {
  const count = (fn) => state.inventoryRows.filter(fn).length;
  $("#metricDisponible").textContent = count((item) => item.disponible_uso);
  $("#metricUso").textContent = count((item) => item.estado === "en_uso" || item.estado === "reservado_campo");
  $("#metricCurado").textContent = count((item) => item.estado === "en_curado");
  $("#metricMantenimiento").textContent = count((item) => item.estado === "mantenimiento");
  $("#metricCalVencida").textContent = count((item) => item.calibration_status === "vencida" || item.calibration_status === "sin_fecha");
  $("#metricBaja").textContent = count((item) => item.estado === "baja" || item.is_active === false);
}

export function filteredInventoryRows() {
  const text = ($("#inventorySearch").value || "").trim().toLowerCase();
  const category = $("#inventoryCategoryFilter").value;
  const estado = $("#inventoryStateFilter").value;
  const calibration = $("#inventoryCalibrationFilter").value;
  return state.inventoryRows.filter((item) => {
    if (text && !item.codigo.toLowerCase().includes(text)) return false;
    if (category && item.categoria !== category) return false;
    if (estado && item.estado !== estado) return false;
    if (calibration && item.calibration_status !== calibration) return false;
    return true;
  });
}

export function renderInventoryTable() {
  renderInventoryMetrics();
  const rows = filteredInventoryRows();
  $("#inventoryTable").innerHTML = rows.length
    ? rows
        .map(
          (item) => `
            <tr>
              <td><strong>${escapeHtml(item.codigo)}</strong><div class="muted">${escapeHtml(item.tipo_molde_codigo || "")}</div></td>
              <td>${escapeHtml(item.categoria)}</td>
              <td>${statusBadge(item.estado)}${item.disponible_uso ? '<div class="muted">Uso critico permitido</div>' : `<div class="muted">${escapeHtml(item.motivo_no_disponible || "")}</div>`}</td>
              <td>${statusBadge(item.condicion)}</td>
              <td>${statusBadge(inventoryCalibrationLabel(item))}<div class="muted">${escapeHtml(item.fecha_vencimiento_calibracion || "")}</div></td>
              <td>${escapeHtml(item.ubicacion_codigo || "")}</td>
              <td>
                <div class="row-actions">
                  <button type="button" data-action="edit" data-id="${item.id}">Editar</button>
                  <button type="button" data-action="maintenance" data-id="${item.id}">Mantenimiento</button>
                  <button type="button" data-action="calibration" data-id="${item.id}">Calibracion</button>
                  <button type="button" data-action="available" data-id="${item.id}">Disponible</button>
                  <button class="danger" type="button" data-action="delete" data-id="${item.id}">Baja</button>
                </div>
              </td>
            </tr>
          `
        )
        .join("")
    : '<tr><td colspan="7" class="muted">Sin elementos con esos filtros</td></tr>';
}

export function renderInventoryAlerts() {
  const list = $("#inventoryAlerts");
  list.innerHTML = state.inventoryAlerts.length
    ? state.inventoryAlerts.map((item) => `<li class="alert-card ${escapeHtml(item.severidad || "")}"><strong>${escapeHtml(item.tipo)}</strong><div>${escapeHtml(item.mensaje)}</div><div class="muted">${escapeHtml(item.codigo || "")}</div></li>`).join("")
    : '<li class="muted">Sin alertas de inventario</li>';
}

export function renderMaintenanceItemOptions() {
  const select = $("#maintenanceForm [name='inventario_item_id']");
  if (!select) return;
  select.innerHTML = state.inventoryRows.map((item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.codigo)}</option>`).join("");
}

export async function loadInventory() {
  const [inventoryRes, alertsRes] = await Promise.all([fetch("/api/inventario"), fetch("/api/inventario/alertas")]);
  const inventoryPayload = await inventoryRes.json();
  const alertsPayload = await alertsRes.json();
  state.inventoryRows = Array.isArray(inventoryPayload) ? inventoryPayload : [];
  state.inventoryAlerts = Array.isArray(alertsPayload) ? alertsPayload : [];
  renderInventoryTable();
  renderMaintenanceItemOptions();
  renderInventoryAlerts();
  $("#alertCount").textContent = state.inventoryAlerts.length;
}

export function resetInventoryForm() {
  $("#inventoryForm").reset();
  $("#inventoryForm [name='id']").value = "";
  $("#inventoryForm [name='estado']").value = "disponible";
  $("#inventoryForm [name='condicion']").value = "bueno";
}

export function fillInventoryForm(item) {
  const form = $("#inventoryForm");
  form.elements.id.value = item.id;
  form.elements.codigo.value = item.codigo || "";
  form.elements.categoria.value = item.categoria || "herramienta";
  form.elements.tipo_molde_codigo.value = item.tipo_molde_codigo || "";
  form.elements.ubicacion_codigo.value = item.ubicacion_codigo || "";
  form.elements.estado.value = item.estado || "disponible";
  form.elements.condicion.value = item.condicion || "bueno";
  form.elements.requiere_calibracion.checked = Boolean(item.requiere_calibracion);
  form.elements.fecha_ultima_calibracion.value = item.fecha_ultima_calibracion || "";
  form.elements.fecha_vencimiento_calibracion.value = item.fecha_vencimiento_calibracion || "";
  form.elements.intervalo_calibracion_dias.value = item.intervalo_calibracion_dias || "";
  form.elements.proveedor_calibracion.value = item.proveedor_calibracion || "";
  form.elements.certificado_url.value = item.certificado_url || "";
  form.elements.observaciones.value = item.observaciones || "";
  form.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function inventoryPayloadFromForm(form) {
  const data = Object.fromEntries(new FormData(form).entries());
  data.requiere_calibracion = form.elements.requiere_calibracion.checked;
  for (const key of ["fecha_ultima_calibracion", "fecha_vencimiento_calibracion", "intervalo_calibracion_dias", "tipo_molde_codigo", "ubicacion_codigo"]) {
    if (data[key] === "") data[key] = null;
  }
  return data;
}

export async function saveInventory(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = inventoryPayloadFromForm(form);
  const id = payload.id;
  delete payload.id;
  const response = await fetch(id ? `/api/inventario/${id}` : "/api/inventario", {
    method: id ? "PATCH" : "POST",
    headers: { "Content-Type": "application/json", "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error((await response.json()).detail || "No se pudo guardar inventario");
  resetInventoryForm();
  await refreshServerData();
  notify("Inventario guardado correctamente.", "success", "Inventario");
}

export async function moveInventory(id, estado, motivo = "") {
  const response = await fetch(`/api/inventario/${id}/movimientos`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
    body: JSON.stringify({ estado, motivo }),
  });
  if (!response.ok) throw new Error((await response.json()).detail || "No se pudo cambiar estado");
  await refreshServerData();
  notify(`Estado actualizado a ${estado}.`, "success", "Inventario");
}

export async function deleteInventory(id) {
  const response = await fetch(`/api/inventario/${id}`, {
    method: "DELETE",
    headers: { "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
  });
  if (!response.ok) throw new Error((await response.json()).detail || "No se pudo dar de baja");
  await refreshServerData();
  notify("Equipo dado de baja.", "success", "Inventario");
}

export async function tableAction(event) {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const item = state.inventoryRows.find((row) => row.id === button.dataset.id);
  if (!item) return;
  try {
    if (button.dataset.action === "edit") fillInventoryForm(item);
    if (button.dataset.action === "maintenance") {
      $("#maintenanceForm [name='inventario_item_id']").value = item.id;
      $("#maintenanceForm [name='tipo']").value = "preventivo";
      $("#maintenanceForm [name='fecha_programada']").value = todayValue();
      await moveInventory(item.id, "mantenimiento", "Envio a mantenimiento");
    }
    if (button.dataset.action === "calibration") {
      $("#maintenanceForm [name='inventario_item_id']").value = item.id;
      $("#maintenanceForm [name='tipo']").value = "calibracion";
      $("#maintenanceForm [name='fecha_programada']").value = todayValue();
      $("#maintenanceForm [name='cerrar_ahora']").checked = true;
      $("#maintenanceForm [name='fecha_vencimiento_calibracion']").focus();
    }
    if (button.dataset.action === "available") await moveInventory(item.id, "disponible", "Disponible despues de revision");
    if (button.dataset.action === "delete") await deleteInventory(item.id);
  } catch (error) {
    notifyError(error);
  }
}

export async function saveMaintenance(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  const closeNow = form.elements.cerrar_ahora.checked;
  const itemId = data.inventario_item_id;
  const createPayload = {
    tipo: data.tipo,
    estado: closeNow ? "en_proceso" : "programado",
    fecha_programada: data.fecha_programada || todayValue(),
    proveedor: data.proveedor,
    certificado_url: data.certificado_url,
    observaciones: data.observaciones,
  };
  const created = await fetch(`/api/inventario/${itemId}/mantenimientos`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
    body: JSON.stringify(createPayload),
  });
  if (!created.ok) throw new Error((await created.json()).detail || "No se pudo crear mantenimiento");
  const row = await created.json();
  if (closeNow) {
    const closePayload = {
      proveedor: data.proveedor,
      certificado_url: data.certificado_url,
      observaciones: data.observaciones,
      resultado: data.observaciones,
      estado_inventario: data.estado_inventario || "disponible",
      fecha_vencimiento_calibracion: data.fecha_vencimiento_calibracion || null,
    };
    const closed = await fetch(`/api/mantenimientos/${row.id}/cerrar`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local" },
      body: JSON.stringify(closePayload),
    });
    if (!closed.ok) throw new Error((await closed.json()).detail || "No se pudo cerrar mantenimiento");
  }
  form.reset();
  await refreshServerData();
  notify(closeNow ? "Mantenimiento registrado y cerrado." : "Mantenimiento programado.", "success", "Mantenimiento");
}

export function bindInventoryUi() {
  $("#inventoryForm").addEventListener("submit", (event) => {
    saveInventory(event).catch(notifyError);
  });
  $("#maintenanceForm").addEventListener("submit", (event) => {
    saveMaintenance(event).catch(notifyError);
  });
  $("#newInventoryBtn").addEventListener("click", resetInventoryForm);
  $("#cancelInventoryEditBtn").addEventListener("click", resetInventoryForm);
  $("#inventoryTable").addEventListener("click", tableAction);
  ["#inventorySearch", "#inventoryCategoryFilter", "#inventoryStateFilter", "#inventoryCalibrationFilter"].forEach((selector) => {
    $(selector).addEventListener("input", renderInventoryTable);
    $(selector).addEventListener("change", renderInventoryTable);
  });
}
