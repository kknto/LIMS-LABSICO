import { rowKey } from "../records.js";

export const state = {
  catalogCache: { inventario_disponible: [], tipos_molde: [], ubicaciones: [] },
  clienteRows: [],
  obraRows: [],
  personalRows: [],
  remisionRows: [],
  inventoryRows: [],
  inventoryAlerts: [],
  operationAlerts: [],
  serverSamplesRows: [],
  dailyBreakReport: null,
  ensayeReports: [],
  ensayeReport: null,
  ensayeSamplesWithoutReport: [],
  operationSummary: null,
  traceabilityResult: null,
  csvImportState: null,
  adminUsers: [],
  labSettings: null,
  auditRows: [],
  selectedClienteKey: "",
  selectedObraKey: "",
  selectedPersonalKey: "",
  selectedRemisionKey: "",
  localizacionTouched: false,
  evidenceState: { foto: null, firma_residente: null, firma_laboratorista: null },
  muestreoReadiness: {},
  lastClosedSampleId: null,
  lastSampleRemisionReused: false,
  isSubmittingSample: false,
};

export function selectedCliente() {
  return state.clienteRows.find((item) => rowKey(item) === state.selectedClienteKey) || null;
}

export function selectedObra() {
  return state.obraRows.find((item) => rowKey(item) === state.selectedObraKey) || null;
}

export function selectedPersonal() {
  return state.personalRows.find((item) => rowKey(item) === state.selectedPersonalKey) || null;
}

export function selectedRemision() {
  return state.remisionRows.find((item) => rowKey(item) === state.selectedRemisionKey) || null;
}