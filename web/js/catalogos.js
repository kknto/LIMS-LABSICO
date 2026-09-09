import { $, escapeHtml, localDateTimeValue, normalizeText } from "./dom.js";
import { updateMuestreoSummary } from "./muestreo/resumen.js";
import { rowKey } from "./records.js";
import { selectedCliente, selectedObra, selectedPersonal, selectedRemision, state } from "./shared/state.js";
import { sanitizePhoneValue, validatePhoneValue } from "./shared/ui.js";
import { catalogClientCacheKey, getDeviceId, loadCatalogQueue, saveCatalogQueue, uuid } from "./store.js";
import { notify, notifyError } from "./toast.js";
import { authHeaders } from "./api.js";

export function flattenClientCatalog(rows) {
  const clients = [];
  const obras = [];
  for (const cliente of Array.isArray(rows) ? rows : []) {
    const clientRow = { ...cliente, sync_status: cliente.sync_status || "sincronizado" };
    clients.push(clientRow);
    for (const obra of Array.isArray(cliente.obras) ? cliente.obras : []) {
      obras.push({ ...obra, cliente_id: cliente.id, sync_status: obra.sync_status || "sincronizado" });
    }
  }
  return { clients, obras };
}

export function mergeQueuedCatalog(queue, baseClients, baseObras, basePersonal = [], baseRemisiones = []) {
  const clients = [...baseClients];
  const obras = [...baseObras];
  const personal = [...basePersonal];
  const remisiones = [...baseRemisiones];
  for (const op of queue) {
    const status = op.status === "failed" ? "conflicto" : op.status || "pendiente";
    const key = op.data?.id || op.local_id;
    const row = { ...(op.data || {}), local_id: op.local_id, sync_status: status, sync_error: op.error || "" };
    if (op.entity === "clientes") upsertQueued(clients, key, row, op.action);
    if (op.entity === "obras") upsertQueued(obras, key, row, op.action);
    if (op.entity === "personal") upsertQueued(personal, key, row, op.action);
    if (op.entity === "remisiones") upsertQueued(remisiones, key, row, op.action);
  }
  return { clients, obras, personal, remisiones };
}

export function upsertQueued(rows, key, row, action) {
  const index = rows.findIndex((item) => rowKey(item) === key);
  if (action === "delete_logical" && row.sync_status !== "conflicto") {
    if (index >= 0) rows.splice(index, 1);
    return;
  }
  if (index >= 0) rows[index] = { ...rows[index], ...row };
  else rows.push(row);
}

export function mergeCatalogQueue(baseClients, baseObras, basePersonal = state.personalRows, baseRemisiones = state.remisionRows) {
  return mergeQueuedCatalog(loadCatalogQueue(), baseClients, baseObras, basePersonal, baseRemisiones);
}

export function renderCatalogStatus() {
  const cliente = selectedCliente();
  const obra = selectedObra();
  const personal = selectedPersonal();
  const remision = selectedRemision();
  const clientStatus = $("#clientSyncStatus");
  const obraStatus = $("#obraSyncStatus");
  const personalStatus = $("#personalSyncStatus");
  const remisionStatus = $("#remisionSyncStatus");
  if (clientStatus) {
    clientStatus.className = `local-status ${cliente?.sync_status || ""}`;
    clientStatus.textContent = cliente?.sync_error || cliente?.sync_status || "sin seleccion";
  }
  if (obraStatus) {
    obraStatus.className = `local-status ${obra?.sync_status || ""}`;
    obraStatus.textContent = obra?.sync_error || obra?.sync_status || "sin seleccion";
  }
  if (personalStatus) {
    personalStatus.className = `local-status ${personal?.sync_status || ""}`;
    personalStatus.textContent = personal?.sync_error || personal?.sync_status || "sin seleccion";
  }
  if (remisionStatus) {
    remisionStatus.className = `local-status ${remision?.sync_status || ""}`;
    remisionStatus.textContent = remision?.sync_error || remision?.sync_status || "sin seleccion";
  }
  updateMuestreoSummary();
}

export function renderClienteSelect() {
  const select = $("#clienteSelect");
  if (!select) return;
  const search = normalizeText($("#clienteSearch").value);
  const rows = state.clienteRows
    .filter((item) => item.is_active !== false)
    .filter((item) => !search || normalizeText(`${item.codigo || ""} ${item.razon_social || ""}`).includes(search))
    .sort((a, b) => String(a.razon_social || "").localeCompare(String(b.razon_social || "")));
  select.innerHTML = ['<option value="">Seleccione cliente</option>']
    .concat(rows.map((item) => `<option value="${escapeHtml(rowKey(item))}">${escapeHtml(item.razon_social || item.codigo || "Cliente local")}</option>`))
    .join("");
  if (state.selectedClienteKey && rows.some((item) => rowKey(item) === state.selectedClienteKey)) select.value = state.selectedClienteKey;
  else if (state.selectedClienteKey) state.selectedClienteKey = "";
  renderObraSelect();
  renderCatalogStatus();
}

export function renderObraSelect() {
  const select = $("#obraSelect");
  if (!select) return;
  const search = normalizeText($("#obraSearch").value);
  const cliente = selectedCliente();
  const clienteKey = rowKey(cliente);
  const rows = state.obraRows
    .filter((item) => item.is_active !== false)
    .filter((item) => {
      if (!cliente) return false;
      return item.cliente_id === cliente.id || item.cliente_local_id === cliente.local_id || item.cliente_local_id === clienteKey;
    })
    .filter((item) => !search || normalizeText(`${item.codigo || ""} ${item.nombre || ""}`).includes(search))
    .sort((a, b) => String(a.nombre || "").localeCompare(String(b.nombre || "")));
  select.innerHTML = ['<option value="">Seleccione obra</option>']
    .concat(rows.map((item) => `<option value="${escapeHtml(rowKey(item))}">${escapeHtml(item.nombre || item.codigo || "Obra local")}</option>`))
    .join("");
  if (state.selectedObraKey && rows.some((item) => rowKey(item) === state.selectedObraKey)) select.value = state.selectedObraKey;
  else if (state.selectedObraKey) state.selectedObraKey = "";
  renderCatalogStatus();
}

export function renderPersonalSelect() {
  const select = $("#personalSelect");
  if (!select) return;
  const search = normalizeText($("#personalSearch").value);
  const rows = state.personalRows
    .filter((item) => item.is_active !== false)
    .filter((item) => ["laboratorista_campo", "tecnico_laboratorio"].includes(item.rol))
    .filter((item) => !search || normalizeText(`${item.nombre || ""} ${item.email || ""} ${item.numero_acreditacion || ""}`).includes(search))
    .sort((a, b) => String(a.nombre || "").localeCompare(String(b.nombre || "")));
  select.innerHTML = ['<option value="">Seleccione tecnico</option>']
    .concat(rows.map((item) => `<option value="${escapeHtml(rowKey(item))}">${escapeHtml(item.nombre || item.email || "Empleado local")}</option>`))
    .join("");
  if (state.selectedPersonalKey && rows.some((item) => rowKey(item) === state.selectedPersonalKey)) select.value = state.selectedPersonalKey;
  else if (state.selectedPersonalKey) state.selectedPersonalKey = "";
  renderCatalogStatus();
}

export function renderRemisionSelect() {
  const select = $("#remisionSelect");
  if (!select) return;
  const search = normalizeText($("#remisionSearch").value);
  const cliente = selectedCliente();
  const obra = selectedObra();
  const rows = state.remisionRows
    .filter((item) => item.is_active !== false && item.estado !== "anulada")
    .filter((item) => !cliente || item.cliente_id === cliente.id || item.cliente_local_id === cliente.local_id)
    .filter((item) => !obra || item.obra_id === obra.id || item.obra_local_id === obra.local_id)
    .filter((item) => !search || normalizeText(`${item.folio_interno || ""} ${item.numero_remision || ""} ${item.concretera || ""}`).includes(search))
    .sort((a, b) => String(b.fecha_colado || "").localeCompare(String(a.fecha_colado || "")));
  select.innerHTML = ['<option value="">Seleccione remision</option>']
    .concat(rows.map((item) => `<option value="${escapeHtml(rowKey(item))}">${escapeHtml(`${item.folio_interno || "Remision local"}${item.numero_remision ? ` - ${item.numero_remision}` : ""}`)}</option>`))
    .join("");
  if (state.selectedRemisionKey && rows.some((item) => rowKey(item) === state.selectedRemisionKey)) select.value = state.selectedRemisionKey;
  else if (state.selectedRemisionKey) state.selectedRemisionKey = "";
  renderCatalogStatus();
}

export function setSelectedCliente(key) {
  state.selectedClienteKey = key || "";
  const cliente = selectedCliente();
  if (cliente) $("#clienteSearch").value = cliente.razon_social || cliente.codigo || "";
  state.selectedObraKey = "";
  state.selectedRemisionKey = "";
  $("#obraSearch").value = "";
  $("#remisionSearch").value = "";
  renderClienteSelect();
  renderRemisionSelect();
}

export function setSelectedObra(key) {
  state.selectedObraKey = key || "";
  state.selectedRemisionKey = "";
  const obra = selectedObra();
  if (obra) {
    $("#obraSearch").value = obra.nombre || obra.codigo || "";
    const localizacion = $("input[name='localizacion']");
    if (obra.localizacion && !state.localizacionTouched) localizacion.value = obra.localizacion;
  }
  $("#remisionSearch").value = "";
  renderObraSelect();
  renderRemisionSelect();
}

export function setSelectedPersonal(key) {
  state.selectedPersonalKey = key || "";
  const personal = selectedPersonal();
  if (personal) $("#personalSearch").value = personal.nombre || personal.email || "";
  renderPersonalSelect();
}

export function setSelectedRemision(key) {
  state.selectedRemisionKey = key || "";
  const remision = selectedRemision();
  if (remision) {
    $("#remisionSearch").value = remision.numero_remision || remision.folio_interno || "";
    const concretera = $("input[name='concretera']");
    const camion = $("input[name='camion']");
    const volumen = $("input[name='volumen_m3']");
    if (remision.concretera && concretera) concretera.value = remision.concretera;
    if (remision.camion && camion) camion.value = remision.camion;
    if (remision.volumen_m3 && volumen) volumen.value = remision.volumen_m3;
  }
  renderRemisionSelect();
}

export function findRemisionDuplicate(numero, cliente, obra, options = {}) {
  const normalized = normalizeText(numero || "");
  if (!normalized || !obra) return null;
  const date = options.fecha_colado ? String(options.fecha_colado).slice(0, 10) : "";
  const concretera = normalizeText(options.concretera || "");
  for (const item of state.remisionRows) {
    if (item.is_active === false || item.estado === "anulada") continue;
    if (normalizeText(item.numero_remision || "") !== normalized) continue;
    const obraKeys = [obra.id, obra.local_id, rowKey(obra)].filter(Boolean);
    const clienteKeys = cliente ? [cliente.id, cliente.local_id, rowKey(cliente)].filter(Boolean) : [];
    const obraMatch = [item.obra_id, item.obra_local_id].filter(Boolean).some((key) => obraKeys.includes(key));
    const clienteMatch = [item.cliente_id, item.cliente_local_id].filter(Boolean).some((key) => clienteKeys.includes(key));
    if (!obraMatch || !clienteMatch) continue;
    const itemConcretera = normalizeText(item.concretera || item.concretera_nombre || "");
    if (concretera && itemConcretera && itemConcretera !== concretera) continue;
    const itemDate = item.fecha_colado ? String(item.fecha_colado).slice(0, 10) : "";
    if (date && itemDate && itemDate !== date) continue;
    return item;
  }
  return null;
}

export async function loadClientCatalog() {
  let payload = null;
  try {
    const response = await fetch("/api/clientes?include_obras=true", { headers: authHeaders() });
    if (!response.ok) throw new Error("catalog_unavailable");
    payload = await response.json();
    localStorage.setItem(catalogClientCacheKey, JSON.stringify(payload));
  } catch {
    try {
      payload = JSON.parse(localStorage.getItem(catalogClientCacheKey) || "[]");
    } catch {
      payload = [];
    }
  }
  const flattened = flattenClientCatalog(payload);
  const merged = mergeCatalogQueue(flattened.clients, flattened.obras);
  state.clienteRows = merged.clients;
  state.obraRows = merged.obras;
  state.personalRows = merged.personal;
  state.remisionRows = merged.remisiones;
  renderClienteSelect();
}

export async function loadPeopleCatalog() {
  let payload = null;
  try {
    const response = await fetch("/api/personal?rol=laboratorista_campo,tecnico_laboratorio", { headers: authHeaders() });
    if (!response.ok) throw new Error("personal_unavailable");
    payload = await response.json();
  } catch {
    payload = state.personalRows;
  }
  state.personalRows = (Array.isArray(payload) ? payload : []).map((item) => ({ ...item, sync_status: item.sync_status || "sincronizado" }));
  const merged = mergeCatalogQueue(state.clienteRows, state.obraRows);
  state.personalRows = merged.personal;
  renderPersonalSelect();
}

export async function loadRemisionCatalog() {
  let payload = null;
  try {
    const response = await fetch("/api/remisiones", { headers: authHeaders() });
    if (!response.ok) throw new Error("remisiones_unavailable");
    payload = await response.json();
  } catch {
    payload = state.remisionRows;
  }
  const baseRemisiones = (Array.isArray(payload) ? payload : []).map((item) => ({ ...item, sync_status: item.sync_status || "sincronizado" }));
  const merged = mergeCatalogQueue(state.clienteRows, state.obraRows, state.personalRows, baseRemisiones);
  state.remisionRows = merged.remisiones;
  renderRemisionSelect();
}

export function enqueueCatalogMutation(entity, action, data) {
  const queue = loadCatalogQueue();
  const localId = data.local_id || data.id || `local-${uuid()}`;
  const op = {
    queue_id: uuid(),
    op_id: uuid(),
    entity,
    action,
    local_id: localId,
    base_version: data.sync_version || 1,
    data: { ...data, local_id: localId },
    status: "pending",
    created_at: new Date().toISOString(),
  };
  queue.push(op);
  saveCatalogQueue(queue);
  loadClientCatalog();
  return op;
}

export function resetClienteForm(row = null) {
  const form = $("#clienteForm");
  form.reset();
  form.elements.id.value = row?.id || "";
  form.elements.local_id.value = row?.local_id || "";
  form.elements.codigo.value = row?.codigo || "";
  form.elements.razon_social.value = row?.razon_social || $("#clienteSearch").value || "";
  form.elements.rfc.value = row?.rfc || "";
  form.elements.contacto_nombre.value = row?.contacto_nombre || "";
  form.elements.contacto_telefono.value = row?.contacto_telefono || "";
  form.elements.contacto_email.value = row?.contacto_email || "";
  form.elements.direccion.value = row?.direccion || "";
}

export function resetObraForm(row = null) {
  const form = $("#obraForm");
  form.reset();
  form.elements.id.value = row?.id || "";
  form.elements.local_id.value = row?.local_id || "";
  form.elements.codigo.value = row?.codigo || "";
  form.elements.nombre.value = row?.nombre || $("#obraSearch").value || "";
  form.elements.localizacion.value = row?.localizacion || $("input[name='localizacion']").value || "";
  form.elements.procedencia_default.value = row?.procedencia_default || "";
}

export function resetPersonalForm(row = null) {
  const form = $("#personalForm");
  form.reset();
  form.elements.id.value = row?.id || "";
  form.elements.local_id.value = row?.local_id || "";
  form.elements.nombre.value = row?.nombre || $("#personalSearch").value || "";
  form.elements.rol.value = row?.rol || "laboratorista_campo";
  form.elements.email.value = row?.email || "";
  form.elements.telefono.value = row?.telefono || "";
  form.elements.numero_acreditacion.value = row?.numero_acreditacion || "";
  form.elements.empresa.value = row?.empresa || "";
}

export function resetRemisionForm(row = null) {
  const form = $("#remisionForm");
  form.reset();
  form.elements.id.value = row?.id || "";
  form.elements.local_id.value = row?.local_id || "";
  form.elements.numero_remision.value = row?.numero_remision || $("#remisionSearch").value || "";
  form.elements.fecha_colado.value = row?.fecha_colado ? row.fecha_colado.slice(0, 16) : $("input[name='fecha_muestreo']").value || localDateTimeValue();
  form.elements.concretera_nombre.value = row?.concretera || $("input[name='concretera']").value || "";
  form.elements.camion.value = row?.camion || $("input[name='camion']").value || "";
  form.elements.volumen_m3.value = row?.volumen_m3 || $("input[name='volumen_m3']").value || "";
  form.elements.estado.value = row?.estado || "abierta";
  form.elements.observaciones.value = row?.observaciones || "";
}

export async function saveClienteForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  data.contacto_telefono = sanitizePhoneValue(data.contacto_telefono);
  form.elements.contacto_telefono.value = data.contacto_telefono || "";
  if (!validatePhoneValue(data.contacto_telefono)) {
    throw new Error("El telefono solo acepta digitos y separadores (+, espacio, guion y parentesis), con 7 a 15 digitos.");
  }
  for (const key of Object.keys(data)) {
    if (data[key] === "") data[key] = null;
  }
  if (data.local_id && !data.id) {
    const queue = loadCatalogQueue();
    const queued = queue.find((item) => item.entity === "clientes" && item.local_id === data.local_id && item.action === "create");
    if (queued) {
      queued.data = { ...queued.data, ...data };
      queued.status = "pending";
      saveCatalogQueue(queue);
      state.selectedClienteKey = data.local_id;
      $("#clienteDialog").close();
      await syncCatalogPending().catch(() => {});
      await loadClientCatalog();
      notify("Cliente guardado.", "success", "Catalogo");
      return;
    }
  }
  const action = data.id ? "update" : "create";
  const op = enqueueCatalogMutation("clientes", action, data);
  state.selectedClienteKey = data.id || op.local_id;
  $("#clienteDialog").close();
  await syncCatalogPending().catch(() => {});
  await loadClientCatalog();
  renderClienteSelect();
  notify("Cliente guardado.", "success", "Catalogo");
}

export async function saveObraForm(event) {
  event.preventDefault();
  const cliente = selectedCliente();
  if (!cliente) throw new Error("Seleccione o cree un cliente antes de registrar la obra.");
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  for (const key of Object.keys(data)) {
    if (data[key] === "") data[key] = null;
  }
  data.cliente_id = cliente.id || null;
  data.cliente_local_id = cliente.local_id || null;
  if (data.local_id && !data.id) {
    const queue = loadCatalogQueue();
    const queued = queue.find((item) => item.entity === "obras" && item.local_id === data.local_id && item.action === "create");
    if (queued) {
      queued.data = { ...queued.data, ...data };
      queued.status = "pending";
      saveCatalogQueue(queue);
      state.selectedObraKey = data.local_id;
      $("#obraDialog").close();
      await syncCatalogPending().catch(() => {});
      await loadClientCatalog();
      notify("Obra guardada.", "success", "Catalogo");
      return;
    }
  }
  const action = data.id ? "update" : "create";
  const op = enqueueCatalogMutation("obras", action, data);
  state.selectedObraKey = data.id || op.local_id;
  $("#obraDialog").close();
  await syncCatalogPending().catch(() => {});
  await loadClientCatalog();
  renderObraSelect();
  notify("Obra guardada.", "success", "Catalogo");
}

export async function savePersonalForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  data.telefono = sanitizePhoneValue(data.telefono);
  form.elements.telefono.value = data.telefono || "";
  if (!validatePhoneValue(data.telefono)) {
    throw new Error("El telefono solo acepta digitos y separadores (+, espacio, guion y parentesis), con 7 a 15 digitos.");
  }
  for (const key of Object.keys(data)) {
    if (data[key] === "") data[key] = null;
  }
  if (data.local_id && !data.id) {
    const queue = loadCatalogQueue();
    const queued = queue.find((item) => item.entity === "personal" && item.local_id === data.local_id && item.action === "create");
    if (queued) {
      queued.data = { ...queued.data, ...data };
      queued.status = "pending";
      saveCatalogQueue(queue);
      state.selectedPersonalKey = data.local_id;
      $("#personalDialog").close();
      await syncCatalogPending().catch(() => {});
      await loadPeopleCatalog();
      notify("Empleado guardado.", "success", "Catalogo");
      return;
    }
  }
  const action = data.id ? "update" : "create";
  const op = enqueueCatalogMutation("personal", action, data);
  state.selectedPersonalKey = data.id || op.local_id;
  $("#personalDialog").close();
  await syncCatalogPending().catch(() => {});
  await loadPeopleCatalog();
  renderPersonalSelect();
  notify("Empleado guardado.", "success", "Catalogo");
}

export async function saveRemisionForm(event) {
  event.preventDefault();
  const cliente = selectedCliente();
  const obra = selectedObra();
  if (!cliente || !obra) throw new Error("Seleccione cliente y obra antes de registrar la remision.");
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  for (const key of Object.keys(data)) {
    if (data[key] === "") data[key] = null;
  }
  data.cliente_id = cliente.id || null;
  data.cliente_local_id = cliente.local_id || null;
  data.obra_id = obra.id || null;
  data.obra_local_id = obra.local_id || null;
  const duplicate = findRemisionDuplicate(data.numero_remision, cliente, obra, { concretera: data.concretera_nombre, fecha_colado: data.fecha_colado });
  if (duplicate && !data.id && !data.local_id) {
    state.selectedRemisionKey = rowKey(duplicate);
    $("#remisionDialog").close();
    await loadRemisionCatalog();
    notify("Remision existente reutilizada para este cliente, obra y fecha.", "success", "Remision");
    return;
  }
  if (data.local_id && !data.id) {
    const queue = loadCatalogQueue();
    const queued = queue.find((item) => item.entity === "remisiones" && item.local_id === data.local_id && item.action === "create");
    if (queued) {
      queued.data = { ...queued.data, ...data };
      queued.status = "pending";
      saveCatalogQueue(queue);
      state.selectedRemisionKey = data.local_id;
      $("#remisionDialog").close();
      await syncCatalogPending().catch(() => {});
      await loadRemisionCatalog();
      notify("Remision guardada.", "success", "Catalogo");
      return;
    }
  }
  const action = data.id ? "update" : "create";
  const op = enqueueCatalogMutation("remisiones", action, data);
  state.selectedRemisionKey = data.id || op.local_id;
  $("#remisionDialog").close();
  await syncCatalogPending().catch(() => {});
  await loadRemisionCatalog();
  renderRemisionSelect();
  notify("Remision guardada.", "success", "Catalogo");
}

export async function syncCatalogPending() {
  const queue = loadCatalogQueue();
  const pending = queue.filter((item) => item.status !== "synced");
  if (!pending.length) return true;
  const deviceId = getDeviceId();
  pending.forEach((item) => {
    item.status = "syncing";
    item.error = "";
  });
  saveCatalogQueue(queue);
  await loadClientCatalog();
  await loadRemisionCatalog();
  let response;
  let body = {};
  try {
    response = await fetch("/api/sync/batches", {
      method: "POST",
      headers: authHeaders({
        "Content-Type": "application/json",
        "Idempotency-Key": `${deviceId}:catalog-${uuid()}`,
      }),
      body: JSON.stringify({
        device_id: deviceId,
        client_clock: new Date().toISOString(),
        operations: pending.map((item) => ({
          op_id: item.op_id,
          entity: item.entity,
          action: item.action,
          local_id: item.local_id,
          base_version: item.base_version || 1,
          data: item.data,
        })),
      }),
    });
    body = await response.json().catch(() => ({}));
  } catch (error) {
    pending.forEach((item) => {
      item.status = "failed";
      item.error = error.message || "sin_red";
    });
    saveCatalogQueue(queue);
    await loadClientCatalog();
    await loadPeopleCatalog();
    await loadRemisionCatalog();
    throw new Error("Catalogos sin sincronizar.");
  }
  const conflicts = Array.isArray(body.conflicts) ? body.conflicts : [];
  for (const result of body.results || []) {
    const queued = queue.find((item) => item.op_id === result.op_id);
    if (queued) {
      queued.status = "synced";
      queued.server_id = result.server_id;
      queued.error = "";
      if (queued.entity === "clientes" && state.selectedClienteKey === queued.local_id) state.selectedClienteKey = result.server_id;
      if (queued.entity === "obras" && state.selectedObraKey === queued.local_id) state.selectedObraKey = result.server_id;
      if (queued.entity === "personal" && state.selectedPersonalKey === queued.local_id) state.selectedPersonalKey = result.server_id;
      if (queued.entity === "remisiones" && state.selectedRemisionKey === queued.local_id) state.selectedRemisionKey = result.server_id;
    }
  }
  for (const conflict of conflicts) {
    const queued = queue.find((item) => item.op_id === conflict.op_id);
    if (queued) {
      queued.status = "failed";
      queued.error = conflict.error || "conflicto_catalogo";
    }
  }
  saveCatalogQueue(queue.filter((item) => item.status !== "synced"));
  await loadClientCatalog();
  await loadPeopleCatalog();
  await loadRemisionCatalog();
  if (!response.ok || conflicts.length) throw new Error(conflicts[0]?.error || body.detail || "No se pudo sincronizar catalogos.");
  return true;
}

export function bindCatalogUi() {
  $("#clienteSearch").addEventListener("input", renderClienteSelect);
  $("#obraSearch").addEventListener("input", renderObraSelect);
  $("#personalSearch").addEventListener("input", renderPersonalSelect);
  $("#remisionSearch").addEventListener("input", renderRemisionSelect);
  $("#clienteSelect").addEventListener("change", (event) => setSelectedCliente(event.target.value));
  $("#obraSelect").addEventListener("change", (event) => setSelectedObra(event.target.value));
  $("#personalSelect").addEventListener("change", (event) => setSelectedPersonal(event.target.value));
  $("#remisionSelect").addEventListener("change", (event) => setSelectedRemision(event.target.value));
  $("input[name='localizacion']").addEventListener("input", () => {
    state.localizacionTouched = true;
  });
  $("#newClienteBtn").addEventListener("click", () => {
    resetClienteForm();
    $("#clienteDialog").showModal();
  });
  $("#editClienteBtn").addEventListener("click", () => {
    const cliente = selectedCliente();
    if (!cliente) return notifyError("Seleccione un cliente para editar.");
    resetClienteForm(cliente);
    $("#clienteDialog").showModal();
  });
  $("#deleteClienteBtn").addEventListener("click", async () => {
    const cliente = selectedCliente();
    if (!cliente) return notifyError("Seleccione un cliente para dar de baja.");
    enqueueCatalogMutation("clientes", "delete_logical", { id: cliente.id, local_id: cliente.local_id, reason: "Baja logica desde Muestreo" });
    state.selectedClienteKey = "";
    state.selectedObraKey = "";
    await syncCatalogPending().catch(notifyError);
    await loadClientCatalog();
    notify("Cliente dado de baja.", "success", "Catalogo");
  });
  $("#newObraBtn").addEventListener("click", () => {
    if (!selectedCliente()) return notifyError("Seleccione o cree un cliente antes de registrar la obra.");
    resetObraForm();
    $("#obraDialog").showModal();
  });
  $("#editObraBtn").addEventListener("click", () => {
    const obra = selectedObra();
    if (!obra) return notifyError("Seleccione una obra para editar.");
    resetObraForm(obra);
    $("#obraDialog").showModal();
  });
  $("#deleteObraBtn").addEventListener("click", async () => {
    const obra = selectedObra();
    if (!obra) return notifyError("Seleccione una obra para dar de baja.");
    enqueueCatalogMutation("obras", "delete_logical", { id: obra.id, local_id: obra.local_id, reason: "Baja logica desde Muestreo" });
    state.selectedObraKey = "";
    await syncCatalogPending().catch(notifyError);
    await loadClientCatalog();
    notify("Obra dada de baja.", "success", "Catalogo");
  });
  $("#newPersonalBtn").addEventListener("click", () => {
    resetPersonalForm();
    $("#personalDialog").showModal();
  });
  $("#editPersonalBtn").addEventListener("click", () => {
    const personal = selectedPersonal();
    if (!personal) return notifyError("Seleccione un empleado para editar.");
    resetPersonalForm(personal);
    $("#personalDialog").showModal();
  });
  $("#deletePersonalBtn").addEventListener("click", async () => {
    const personal = selectedPersonal();
    if (!personal) return notifyError("Seleccione un empleado para dar de baja.");
    enqueueCatalogMutation("personal", "delete_logical", { id: personal.id, local_id: personal.local_id, reason: "Baja logica desde Muestreo" });
    state.selectedPersonalKey = "";
    await syncCatalogPending().catch(notifyError);
    await loadPeopleCatalog();
    notify("Empleado dado de baja.", "success", "Catalogo");
  });
  $("#newRemisionBtn").addEventListener("click", () => {
    if (!selectedCliente() || !selectedObra()) return notifyError("Seleccione cliente y obra antes de registrar la remision.");
    resetRemisionForm();
    $("#remisionDialog").showModal();
  });
  $("#editRemisionBtn").addEventListener("click", () => {
    const remision = selectedRemision();
    if (!remision) return notifyError("Seleccione una remision para editar.");
    resetRemisionForm(remision);
    $("#remisionDialog").showModal();
  });
  $("#deleteRemisionBtn").addEventListener("click", async () => {
    const remision = selectedRemision();
    if (!remision) return notifyError("Seleccione una remision para anular.");
    enqueueCatalogMutation("remisiones", "delete_logical", { id: remision.id, local_id: remision.local_id, reason: "Anulacion solicitada desde Muestreo" });
    state.selectedRemisionKey = "";
    await syncCatalogPending().catch(notifyError);
    await loadRemisionCatalog();
    notify("Remision anulada.", "success", "Catalogo");
  });
  $("#clienteForm").addEventListener("submit", (event) => saveClienteForm(event).catch(notifyError));
  $("#obraForm").addEventListener("submit", (event) => saveObraForm(event).catch(notifyError));
  $("#personalForm").addEventListener("submit", (event) => savePersonalForm(event).catch(notifyError));
  $("#remisionForm").addEventListener("submit", (event) => saveRemisionForm(event).catch(notifyError));
  $("#clienteForm [name='contacto_telefono']").addEventListener("input", (event) => {
    const clean = sanitizePhoneValue(event.target.value);
    if (event.target.value !== clean) event.target.value = clean;
  });
  $("#personalForm [name='telefono']").addEventListener("input", (event) => {
    const clean = sanitizePhoneValue(event.target.value);
    if (event.target.value !== clean) event.target.value = clean;
  });
  $("#cancelClienteBtn").addEventListener("click", () => $("#clienteDialog").close());
  $("#cancelObraBtn").addEventListener("click", () => $("#obraDialog").close());
  $("#cancelPersonalBtn").addEventListener("click", () => $("#personalDialog").close());
  $("#cancelRemisionBtn").addEventListener("click", () => $("#remisionDialog").close());
}

export function populateCatalogSelects() {
  const moldOptions = ['<option value="">No aplica</option>']
    .concat(state.catalogCache.tipos_molde.map((item) => `<option value="${escapeHtml(item.codigo)}">${escapeHtml(item.codigo)}</option>`))
    .join("");
  const locationOptions = ['<option value="">Sin ubicacion</option>']
    .concat(state.catalogCache.ubicaciones.map((item) => `<option value="${escapeHtml(item.codigo)}">${escapeHtml(item.codigo)}</option>`))
    .join("");
  const moldSelect = $("#inventoryForm [name='tipo_molde_codigo']");
  const locationSelect = $("#inventoryForm [name='ubicacion_codigo']");
  if (moldSelect) moldSelect.innerHTML = moldOptions;
  if (locationSelect) locationSelect.innerHTML = locationOptions;
}
