import { $, localDateTimeValue, toIsoLocal } from "../dom.js";
import { selectedCliente, selectedObra, selectedPersonal, selectedRemision, state } from "../shared/state.js";
import { rowKey } from "../records.js";
import { uuid } from "../store.js";
import { enqueueCatalogMutation, findRemisionDuplicate, loadClientCatalog, loadPeopleCatalog, loadRemisionCatalog } from "../catalogos.js";
import { validateBeforeClose } from "./validacion.js";
import { readSpecimens } from "./especimenes.js";
import { hashText } from "./evidencia.js";

function numOrNull(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) && value !== "" ? parsed : null;
}

export function clientePayloadForSample(cliente) {
  return cliente.id
    ? { id: cliente.id, razon_social: cliente.razon_social, codigo: cliente.codigo }
    : { local_id: cliente.local_id, razon_social: cliente.razon_social, codigo: cliente.codigo };
}

export function obraPayloadForSample(obra, cliente) {
  return obra.id
    ? { id: obra.id, nombre: obra.nombre, localizacion: obra.localizacion, codigo: obra.codigo }
    : { local_id: obra.local_id, cliente_local_id: cliente.local_id, nombre: obra.nombre, localizacion: obra.localizacion, codigo: obra.codigo };
}

export function personalPayloadForSample(personal) {
  return personal.id
    ? { id: personal.id, nombre: personal.nombre, rol: personal.rol, email: personal.email }
    : { local_id: personal.local_id, nombre: personal.nombre, rol: personal.rol || "laboratorista_campo", email: personal.email };
}

export function remisionPayloadForSample(remision) {
  return remision.id
    ? { id: remision.id, numero_remision: remision.numero_remision, folio_interno: remision.folio_interno }
    : { local_id: remision.local_id, numero_remision: remision.numero_remision, cliente_local_id: remision.cliente_local_id, obra_local_id: remision.obra_local_id };
}

export async function ensureClientSelection() {
  let cliente = selectedCliente();
  if (cliente) return cliente;
  const razonSocial = $("#clienteSearch").value.trim();
  if (!razonSocial) throw new Error("Seleccione o escriba un cliente.");
  const op = enqueueCatalogMutation("clientes", "create", { razon_social: razonSocial });
  state.selectedClienteKey = op.local_id;
  await loadClientCatalog();
  return selectedCliente();
}

export async function ensureObraSelection(cliente) {
  let obra = selectedObra();
  if (obra) return obra;
  const nombre = $("#obraSearch").value.trim();
  if (!nombre) throw new Error("Seleccione o escriba una obra.");
  const op = enqueueCatalogMutation("obras", "create", {
    nombre,
    localizacion: $("input[name='localizacion']").value,
    cliente_id: cliente.id || null,
    cliente_local_id: cliente.local_id || null,
  });
  state.selectedObraKey = op.local_id;
  await loadClientCatalog();
  return selectedObra();
}

export async function ensurePersonalSelection() {
  let personal = selectedPersonal();
  if (personal) return personal;
  const nombre = $("#personalSearch").value.trim();
  if (!nombre) throw new Error("Seleccione o escriba el laboratorista que realiza el trabajo.");
  const op = enqueueCatalogMutation("personal", "create", { nombre, rol: "laboratorista_campo" });
  state.selectedPersonalKey = op.local_id;
  await loadPeopleCatalog();
  return selectedPersonal();
}

export async function ensureRemisionSelection(cliente, obra, data) {
  let remision = selectedRemision();
  if (remision) return remision;
  const numero = $("#remisionSearch").value.trim();
  if (!numero) throw new Error("Capture o seleccione el numero de remision antes de cerrar la muestra.");
  const duplicate = findRemisionDuplicate(numero, cliente, obra, { concretera: data.concretera, fecha_colado: data.fecha_muestreo || localDateTimeValue() });
  if (duplicate) {
    state.selectedRemisionKey = rowKey(duplicate);
    state.lastSampleRemisionReused = true;
    await loadRemisionCatalog();
    return selectedRemision();
  }
  const payload = {
    numero_remision: numero,
    fecha_colado: data.fecha_muestreo || localDateTimeValue(),
    concretera_nombre: data.concretera || null,
    camion: data.camion || null,
    volumen_m3: numOrNull(data.volumen_m3),
    cliente_id: cliente.id || null,
    cliente_local_id: cliente.local_id || null,
    obra_id: obra.id || null,
    obra_local_id: obra.local_id || null,
  };
  const op = enqueueCatalogMutation("remisiones", "create", payload);
  state.selectedRemisionKey = op.local_id;
  await loadRemisionCatalog();
  return selectedRemision();
}

export async function buildSample(form) {
  validateBeforeClose(true);
  const data = Object.fromEntries(new FormData(form).entries());
  const cliente = await ensureClientSelection();
  const obra = await ensureObraSelection(cliente);
  const personal = await ensurePersonalSelection();
  const remision = await ensureRemisionSelection(cliente, obra, data);
  const specimens = readSpecimens();
  const localId = uuid();
  const nowIso = new Date().toISOString();
  const evidencias = [];
  for (const [tipo, value] of [
    ["foto", data.foto],
    ["firma_residente", data.firma_residente],
    ["firma_laboratorista", data.firma_laboratorista],
  ]) {
    const captured = state.evidenceState[tipo];
    if (captured) {
      evidencias.push({
        client_local_id: captured.client_local_id,
        tipo,
        storage_key: `offline/${localId}/${tipo}`,
        mime_type: captured.mime_type,
        sha256: captured.sha256,
        captured_at: captured.captured_at,
        metadata: captured.metadata,
      });
    } else if (value) {
      evidencias.push({
        tipo,
        storage_key: `offline/${localId}/${tipo}`,
        mime_type: tipo === "foto" ? "image/jpeg" : "application/json",
        sha256: await hashText(value),
        metadata: tipo.startsWith("firma") ? { schema: "lims-signature-v1", value } : { filename: value },
      });
    }
  }
  return {
    local_id: localId,
    estado: "cerrada_en_campo",
    fecha_muestreo: toIsoLocal(data.fecha_muestreo),
    localizacion: data.localizacion,
    elemento: data.elemento,
    observaciones: data.observaciones,
    client_created_at: nowIso,
    client_updated_at: nowIso,
    cliente: clientePayloadForSample(cliente),
    obra: obraPayloadForSample(obra, cliente),
    remision: remisionPayloadForSample(remision),
    remision_id: remision.id || null,
    remision_local_id: remision.local_id || null,
    laboratorista: personalPayloadForSample(personal),
    residente: data.residente ? { nombre: data.residente, rol: "residente_obra" } : null,
    tiempos: {
      salida_planta: toIsoLocal(data.salida_planta),
      llegada_obra: toIsoLocal(data.llegada_obra),
      inicio_descarga: toIsoLocal(data.inicio_descarga),
      fin_descarga: toIsoLocal(data.fin_descarga),
    },
    mezcla: {
      concretera: data.concretera ? { nombre: data.concretera } : null,
      remision: remision.numero_remision || $("#remisionSearch").value,
      camion: data.camion,
      volumen_m3: numOrNull(data.volumen_m3),
      cemento: data.cemento || null,
      tipo_concreto: data.tipo_concreto || null,
      resistencia_diseno_kg_cm2: Number(data.resistencia_diseno_kg_cm2) || 250,
      tma_mm: numOrNull(data.tma_mm),
      revenimiento_nominal_cm: numOrNull(data.revenimiento_nominal_cm),
      revenimiento_tolerancia_cm: numOrNull(data.revenimiento_tolerancia_cm),
      revenimiento_obtenido_cm: numOrNull(data.revenimiento_obtenido_cm),
      contenido_aire_pct: numOrNull(data.contenido_aire_pct),
      temperatura_ambiente_c: numOrNull(data.temperatura_ambiente_c),
      temperatura_concreto_c: numOrNull(data.temperatura_concreto_c),
    },
    especimenes: specimens,
    evidencias,
  };
}
