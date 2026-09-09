<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Frontend (PWA)

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Frontend (PWA)

Módulos JS: **27** | `app.js`: **240** líneas | SW cache: **lims-concreto-v24** (51 assets)

### `web/js/admin.js` (222 líneas)

| Función | Argumentos |
|---|---|
| `rolLabel` | `rol` |
| `loadUsers` | `` |
| `renderUsers` | `` |
| `createUser` | `event` |
| `resetPassword` | `event` |
| `toggleUser` | `userId` |
| `loadSettings` | `` |
| `saveSettings` | `event` |
| `loadAudit` | `` |
| `bindAdminUi` | `` |
| `loadAdmin` | `` |

- importa `state` de `./shared/state.js`
- importa `fetchJson` de `./api.js`
- importa `$, escapeHtml` de `./dom.js`
- importa `notify, notifyError` de `./toast.js`

- Llamadas API: `/api/auditoria`, `/api/personal`, `/api/settings`

### `web/js/api.js` (48 líneas)

| Función | Argumentos |
|---|---|
| `fetchJson` | `url, options = {}` |
| `authHeaders` | `extra = {}` |
| `normalizeCatalogs` | `data` |

- importa `getToken, handleUnauthorized` de `./auth.js`
- importa `saveOfflineSnapshot, getOfflineSnapshot` de `./offline-db.js`

### `web/js/auth.js` (216 líneas)

| Función | Argumentos |
|---|---|
| `getSession` | `` |
| `getUser` | `` |
| `getToken` | `` |
| `setSession` | `payload` |
| `clearSession` | `` |
| `updateUserBadge` | `` |
| `showLogin` | `` |
| `hideLogin` | `` |
| `login` | `email, password` |
| `logout` | `` |
| `changePassword` | `currentPassword, newPassword` |
| `requireAuth` | `` |
| `handleUnauthorized` | `` |
| `bindAuthUi` | `` |

- importa `$` de `./dom.js`
- importa `notify, notifyError` de `./toast.js`

### `web/js/catalogos.js` (704 líneas)

| Función | Argumentos |
|---|---|
| `flattenClientCatalog` | `rows` |
| `mergeQueuedCatalog` | `queue, baseClients, baseObras, basePersonal = [], baseRemisiones = []` |
| `upsertQueued` | `rows, key, row, action` |
| `mergeCatalogQueue` | `baseClients, baseObras, basePersonal = state.personalRows, baseRemisiones = state.remisionRows` |
| `renderCatalogStatus` | `` |
| `renderClienteSelect` | `` |
| `renderObraSelect` | `` |
| `renderPersonalSelect` | `` |
| `renderRemisionSelect` | `` |
| `setSelectedCliente` | `key` |
| `setSelectedObra` | `key` |
| `setSelectedPersonal` | `key` |
| `setSelectedRemision` | `key` |
| `findRemisionDuplicate` | `numero, cliente, obra, options = {}` |
| `loadClientCatalog` | `` |
| `loadPeopleCatalog` | `` |
| `loadRemisionCatalog` | `` |
| `enqueueCatalogMutation` | `entity, action, data` |
| `resetClienteForm` | `row = null` |
| `resetObraForm` | `row = null` |
| `resetPersonalForm` | `row = null` |
| `resetRemisionForm` | `row = null` |
| `saveClienteForm` | `event` |
| `saveObraForm` | `event` |
| `savePersonalForm` | `event` |
| `saveRemisionForm` | `event` |
| `syncCatalogPending` | `` |
| `bindCatalogUi` | `` |
| `populateCatalogSelects` | `` |

- importa `$, escapeHtml, localDateTimeValue, normalizeText` de `./dom.js`
- importa `updateMuestreoSummary` de `./muestreo/resumen.js`
- importa `rowKey` de `./records.js`
- importa `selectedCliente, selectedObra, selectedPersonal, selectedRemision, state` de `./shared/state.js`
- importa `sanitizePhoneValue, validatePhoneValue` de `./shared/ui.js`
- importa `catalogClientCacheKey, getDeviceId, loadCatalogQueue, saveCatalogQueue, uuid` de `./store.js`
- importa `notify, notifyError` de `./toast.js`
- importa `authHeaders` de `./api.js`

### `web/js/dom.js` (29 líneas)

| Función | Argumentos |
|---|---|
| `escapeHtml` | `value` |
| `normalizeText` | `value` |
| `localDateTimeValue` | `date = new Date(` |
| `toIsoLocal` | `value` |
| `todayValue` | `` |
| `$` | `` |
| `$$` | `` |

### `web/js/ensayes.js` (301 líneas)

| Función | Argumentos |
|---|---|
| `canManageInformes` | `` |
| `jsonHeaders` | `` |
| `loadEnsayeReports` | `` |
| `renderEnsayeReports` | `` |
| `openEnsayeReport` | `reportId` |
| `renderEnsayeDetail` | `report` |
| `renderEnsayeRows` | `specimens` |
| `bindEnsayeDetailActions` | `reportId` |
| `approveResult` | `resultId, reportId` |
| `rectifyResult` | `resultId, reportId` |
| `closeEnsayeDetail` | `` |
| `saveEnsayeResult` | `` |
| `emitEnsayeReport` | `reportId` |
| `rectifyEnsayeReport` | `reportId` |
| `annulEnsayeReport` | `reportId` |
| `loadMuestrasSinReporte` | `` |
| `createEnsayeReport` | `` |
| `formatDate` | `value` |
| `formatDateTime` | `value` |
| `bindEnsayeUi` | `` |

- importa `state` de `./shared/state.js`
- importa `fetchJson` de `./api.js`
- importa `getUser` de `./auth.js`
- importa `$, escapeHtml, localDateTimeValue` de `./dom.js`
- importa `notify, notifyError` de `./toast.js`

- Llamadas API: `/api/ensayes/muestras-sin-reporte`, `/api/ensayes/reportes`

### `web/js/inventario.js` (248 líneas)

| Función | Argumentos |
|---|---|
| `inventoryCalibrationLabel` | `item` |
| `renderInventoryMetrics` | `` |
| `filteredInventoryRows` | `` |
| `renderInventoryTable` | `` |
| `renderInventoryAlerts` | `` |
| `renderMaintenanceItemOptions` | `` |
| `loadInventory` | `` |
| `resetInventoryForm` | `` |
| `fillInventoryForm` | `item` |
| `inventoryPayloadFromForm` | `form` |
| `saveInventory` | `event` |
| `moveInventory` | `id, estado, motivo = ""` |
| `deleteInventory` | `id` |
| `tableAction` | `event` |
| `saveMaintenance` | `event` |
| `bindInventoryUi` | `` |

- importa `state` de `./shared/state.js`
- importa `refreshServerData` de `./shared/sync.js`
- importa `$, escapeHtml, todayValue` de `./dom.js`
- importa `statusBadge` de `./shared/ui.js`
- importa `notify, notifyError` de `./toast.js`
- importa `authHeaders` de `./api.js`

### `web/js/migracion.js` (130 líneas)

| Función | Argumentos |
|---|---|
| `csvImportStatusClass` | `importacion` |
| `csvImportStatusText` | `importacion` |
| `renderCsvImport` | `importacion = state.csvImportState, preview = null` |
| `analyzeCsvImport` | `` |
| `previewCsvImport` | `` |
| `executeCsvImport` | `` |
| `downloadCsvErrors` | `` |

- importa `state` de `./shared/state.js`
- importa `refreshServerData` de `./shared/sync.js`
- importa `authHeaders, fetchJson` de `./api.js`
- importa `$, escapeHtml` de `./dom.js`
- importa `setText` de `./shared/ui.js`
- importa `notify, notifyError` de `./toast.js`
- importa `traceGrid` de `./trazabilidad.js`

### `web/js/muestreo.js` (7 líneas)

### `web/js/muestreo/build.js` (184 líneas)

| Función | Argumentos |
|---|---|
| `numOrNull` | `value` |
| `clientePayloadForSample` | `cliente` |
| `obraPayloadForSample` | `obra, cliente` |
| `personalPayloadForSample` | `personal` |
| `remisionPayloadForSample` | `remision` |
| `ensureClientSelection` | `` |
| `ensureObraSelection` | `cliente` |
| `ensurePersonalSelection` | `` |
| `ensureRemisionSelection` | `cliente, obra, data` |
| `buildSample` | `form` |

- importa `$, localDateTimeValue, toIsoLocal` de `../dom.js`
- importa `selectedCliente, selectedObra, selectedPersonal, selectedRemision, state` de `../shared/state.js`
- importa `rowKey` de `../records.js`
- importa `uuid` de `../store.js`
- importa `enqueueCatalogMutation, findRemisionDuplicate, loadClientCatalog, loadPeopleCatalog, loadRemisionCatalog` de `../catalogos.js`
- importa `validateBeforeClose` de `./validacion.js`
- importa `readSpecimens` de `./especimenes.js`
- importa `hashText` de `./evidencia.js`

### `web/js/muestreo/draft.js` (138 líneas)

| Función | Argumentos |
|---|---|
| `sha256` | `value` |
| `updateEvidenceStatus` | `type, status, label` |
| `serializeDraft` | `` |
| `saveDraft` | `` |
| `bindDraftAutoSave` | `` |
| `clearDraft` | `` |
| `restoreSignature` | `type, canvasSelector, evidence` |
| `restoreDraft` | `` |

- importa `$, $$` de `../dom.js`
- importa `state` de `../shared/state.js`
- importa `addSpecimen` de `./especimenes.js`
- importa `idbPut, idbDelete, getEvidenceBlob` de `../offline-db.js`

### `web/js/muestreo/especimenes.js` (121 líneas)

| Función | Argumentos |
|---|---|
| `specimenCompleteness` | `rows` |
| `currentSpecimenDrafts` | `` |
| `inventoryOptions` | `mold, selected = ""` |
| `refreshInventorySelect` | `row` |
| `syncAgeChip` | `row` |
| `refreshAllSpecimenSelects` | `` |
| `addSpecimen` | `days = 28, mold = "E-15x30", inventoryCode = ""` |
| `readSpecimens` | `` |

- importa `$, $$, escapeHtml` de `../dom.js`
- importa `state` de `../shared/state.js`
- importa `renderQueue` de `../shared/sync.js`
- importa `updateMuestreoSummary` de `./resumen.js`

### `web/js/muestreo/evidencia.js` (138 líneas)

| Función | Argumentos |
|---|---|
| `hashText` | `value` |
| `hashBuffer` | `buffer` |
| `setEvidenceStatus` | `type, status, label` |
| `handlePhotoFile` | `file` |
| `setupSignaturePad` | `canvasSelector, clearSelector, type` |
| `setupEvidenceUi` | `` |

- importa `$, $$` de `../dom.js`
- importa `state` de `../shared/state.js`
- importa `notifyError` de `../toast.js`
- importa `renderCloseChecklist` de `./validacion.js`
- importa `saveDraft` de `./draft.js`
- importa `saveEvidenceBlob, deleteEvidenceBlob` de `../offline-db.js`
- importa `uuid` de `../store.js`

### `web/js/muestreo/reset.js` (81 líneas)

| Función | Argumentos |
|---|---|
| `resetMuestreoForm` | `` |
| `showLastSampleConfirmation` | `folio, codigo` |
| `hideLastSampleConfirmation` | `` |

- importa `$, localDateTimeValue` de `../dom.js`
- importa `selectedCliente, selectedObra, selectedPersonal, selectedRemision, state` de `../shared/state.js`
- importa `renderClienteSelect, renderObraSelect, renderPersonalSelect, renderRemisionSelect` de `../catalogos.js`
- importa `addSpecimen` de `./especimenes.js`
- importa `openSection, updateFrescoAlert, updateMuestreoSummary, updateTiemposSummary` de `./resumen.js`

### `web/js/muestreo/resumen.js` (179 líneas)

| Función | Argumentos |
|---|---|
| `updateMuestreoSummary` | `` |
| `updateWorkflowStates` | `` |
| `renderStepper` | `` |
| `openSection` | `id` |
| `formatDuration` | `ms` |
| `updateTiemposSummary` | `` |
| `updateFrescoAlert` | `` |
| `bindMuestreoUi` | `` |

- importa `$, $$, localDateTimeValue` de `../dom.js`
- importa `selectedCliente, selectedObra, selectedPersonal, selectedRemision, state` de `../shared/state.js`
- importa `setSectionState, setText` de `../shared/ui.js`
- importa `loadQueue` de `../store.js`
- importa `currentSpecimenDrafts, specimenCompleteness` de `./especimenes.js`
- importa `renderCloseChecklist` de `./validacion.js`

### `web/js/muestreo/validacion.js` (94 líneas)

| Función | Argumentos |
|---|---|
| `sampleChecklist` | `` |
| `renderCloseChecklist` | `` |
| `validateBeforeClose` | `focusFirst = false` |

- importa `$, $$, escapeHtml` de `../dom.js`
- importa `selectedCliente, selectedObra, selectedPersonal, selectedRemision, state` de `../shared/state.js`
- importa `currentSpecimenDrafts, specimenCompleteness` de `./especimenes.js`

### `web/js/offline-db.js` (59 líneas)

| Función | Argumentos |
|---|---|
| `scope` | `` |
| `openDb` | `` |
| `idbPut` | `store, key, value` |
| `idbGet` | `store, key` |
| `idbDelete` | `store, key` |
| `saveEvidenceBlob` | `` |
| `getEvidenceBlob` | `` |
| `deleteEvidenceBlob` | `` |
| `saveOfflineSnapshot` | `` |
| `getOfflineSnapshot` | `` |

### `web/js/operacion.js` (6 líneas)

| Función | Argumentos |
|---|---|
| `queueStatusLabel` | `item` |

- importa `escapeHtml` de `./dom.js`

### `web/js/records.js` (3 líneas)

| Función | Argumentos |
|---|---|
| `rowKey` | `row` |

### `web/js/rupturas.js` (222 líneas)

| Función | Argumentos |
|---|---|
| `renderDailyBreakReport` | `report = state.dailyBreakReport` |
| `loadDailyBreakReport` | `` |
| `printDailyBreakReport` | `` |
| `exportDailyBreakReport` | `` |
| `bindDailyBreakReportUi` | `` |
| `dailyBreakQuery` | `fecha, includeVencidos, includeEnsayados, fechaFin = ""` |
| `renderDailyBreakRows` | `report` |
| `dailyBreakMetrics` | `report` |
| `dailyBreakCsv` | `report` |
| `printableDailyBreakHtml` | `report` |
| `csvCell` | `value` |
| `reportRangeLabel` | `report` |
| `formatDateTime` | `value` |

- importa `state` de `./shared/state.js`
- importa `fetchJson` de `./api.js`
- importa `$, escapeHtml, todayValue` de `./dom.js`
- importa `setText` de `./shared/ui.js`
- importa `notifyError` de `./toast.js`

### `web/js/shared/state.js` (49 líneas)

| Función | Argumentos |
|---|---|
| `selectedCliente` | `` |
| `selectedObra` | `` |
| `selectedPersonal` | `` |
| `selectedRemision` | `` |

- importa `rowKey` de `../records.js`

### `web/js/shared/sync.js` (238 líneas)

| Función | Argumentos |
|---|---|
| `uploadEvidence` | `sampleId, evidence` |
| `renderQueue` | `` |
| `performSync` | `` |
| `syncPending` | `` |
| `printSampleLabels` | `sampleId` |
| `refreshServerData` | `` |
| `setNetworkStatus` | `` |
| `updateInventoryNotice` | `` |

- importa `authHeaders, normalizeCatalogs` de `../api.js`
- importa `$, escapeHtml` de `../dom.js`
- importa `populateCatalogSelects, loadClientCatalog, loadPeopleCatalog, loadRemisionCatalog, syncCatalogPending` de `../catalogos.js`
- importa `refreshAllSpecimenSelects, updateWorkflowStates` de `../muestreo.js`
- importa `loadInventory` de `../inventario.js`
- importa `loadOperationSummary, renderOperationAlerts, renderOperationSummary` de `../tablero.js`
- importa `queueStatusLabel` de `../operacion.js`
- importa `state` de `./state.js`
- importa `setText` de `./ui.js`
- importa `getDeviceId, loadQueue, saveQueue` de `../store.js`
- importa `notifyError` de `../toast.js`
- importa `getEvidenceBlob, deleteEvidenceBlob` de `../offline-db.js`

### `web/js/shared/ui.js` (32 líneas)

| Función | Argumentos |
|---|---|
| `sanitizePhoneValue` | `value` |
| `validatePhoneValue` | `value` |
| `setText` | `id, value` |
| `setSectionState` | `id, ready, labelReady = "Completo", labelPending = "Incompleto"` |
| `statusBadge` | `status` |

- importa `$, escapeHtml` de `../dom.js`

### `web/js/store.js` (58 líneas)

| Función | Argumentos |
|---|---|
| `uuid` | `` |
| `getDeviceId` | `` |
| `loadQueue` | `` |
| `saveQueue` | `items` |
| `loadCatalogQueue` | `` |
| `saveCatalogQueue` | `items` |
| `hydrateOfflineState` | `` |

- importa `idbGet, idbPut` de `./offline-db.js`

### `web/js/tablero.js` (62 líneas)

| Función | Argumentos |
|---|---|
| `dashboardTargetTab` | `action` |
| `renderOperationSummary` | `summary = state.operationSummary` |
| `loadOperationSummary` | `` |
| `renderOperationAlerts` | `alerts = state.operationAlerts` |
| `changeAlertState` | `alertId, action` |

- importa `state` de `./shared/state.js`
- importa `refreshServerData` de `./shared/sync.js`
- importa `authHeaders, fetchJson` de `./api.js`
- importa `$, escapeHtml, todayValue` de `./dom.js`
- importa `setText` de `./shared/ui.js`
- importa `loadQueue` de `./store.js`
- importa `notify` de `./toast.js`

### `web/js/toast.js` (25 líneas)

| Función | Argumentos |
|---|---|
| `notify` | `message, type = "error", title = ""` |
| `notifyError` | `errorOrMessage` |

- importa `$, escapeHtml` de `./dom.js`

### `web/js/trazabilidad.js` (161 líneas)

| Función | Argumentos |
|---|---|
| `traceEmptyMessage` | `` |
| `traceGrid` | `items` |
| `lifecycleHtml` | `steps = []` |
| `renderTraceResult` | `result = state.traceabilityResult` |
| `formatTraceDate` | `value` |
| `searchTraceability` | `` |
| `openRemisionTrace` | `remisionId` |
| `receiveTraceSpecimen` | `id` |
| `releaseTraceSpecimen` | `id` |
| `readyTraceSpecimen` | `id` |

- importa `state` de `./shared/state.js`
- importa `fetchJson` de `./api.js`
- importa `$, escapeHtml` de `./dom.js`
- importa `notify, notifyError` de `./toast.js`
- importa `getUser` de `./auth.js`

### Claves de almacenamiento local

- `lims.deviceId`
- `lims.serverCursor`
- `lims.session`

### Llamadas API desde app.js
