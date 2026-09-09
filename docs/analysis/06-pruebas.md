<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Pruebas

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Pruebas

Tests backend: **69** | Tests UI (Playwright): **31**

### Backend

| Test | Archivo | Endpoints cubiertos |
|---|---|---|
| `test_login_admin_con_password_inicial` | `tests/test_auth_settings.py` | `—` |
| `test_login_credenciales_invalidas` | `tests/test_auth_settings.py` | `—` |
| `test_me_requiere_token_y_devuelve_usuario` | `tests/test_auth_settings.py` | `GET /api/auth/me` |
| `test_cambio_de_password_y_relogin` | `tests/test_auth_settings.py` | `POST /api/auth/change-password` |
| `test_change_password_valida_actual_y_longitud` | `tests/test_auth_settings.py` | `POST /api/auth/change-password` |
| `test_logout_invalida_sesion` | `tests/test_auth_settings.py` | `GET /api/auth/me; POST /api/auth/logout` |
| `test_endpoint_protegido_sin_token_devuelve_401` | `tests/test_auth_settings.py` | `POST /api/clientes` |
| `test_sync_requiere_autenticacion` | `tests/test_auth_settings.py` | `POST /api/sync/batches` |
| `test_reset_password_admin` | `tests/test_auth_settings.py` | `POST /api/personal` |
| `test_reset_password_solo_administrador` | `tests/test_auth_settings.py` | `POST /api/personal` |
| `test_settings_lectura_y_edicion_por_admin` | `tests/test_auth_settings.py` | `GET /api/settings; PATCH /api/settings` |
| `test_settings_solo_administrador` | `tests/test_auth_settings.py` | `PATCH /api/settings` |
| `test_ensaye_report_create_and_headers` | `tests/test_ensayes.py` | `POST /api/ensayes/reportes` |
| `test_ensaye_report_requiere_rol` | `tests/test_ensayes.py` | `POST /api/ensayes/reportes` |
| `test_ensaye_report_refleja_resultados` | `tests/test_ensayes.py` | `POST /api/ensayes/reportes; POST /api/jobs/mark-ready` |
| `test_muestras_sin_reporte` | `tests/test_ensayes.py` | `GET /api/ensayes/muestras-sin-reporte; POST /api/ensayes/reportes` |
| `test_ensaye_audit_registra_creacion` | `tests/test_ensayes.py` | `POST /api/ensayes/reportes` |
| `test_ensaye_report_emitido_descarga_archivo` | `tests/test_ensayes.py` | `POST /api/ensayes/reportes` |
| `test_informe_anular_y_verificacion_publica` | `tests/test_ensayes.py` | `GET /api/ensayes/reportes; POST /api/ensayes/reportes` |
| `test_informe_rectificar_versiona_pdf` | `tests/test_ensayes.py` | `POST /api/ensayes/reportes` |
| `test_sync_batch_is_idempotent_and_creates_specimens` | `tests/test_lims_flow.py` | `GET /api/muestras; POST /api/sync/batches` |
| `test_cliente_crud_logical_delete_and_audit` | `tests/test_lims_flow.py` | `GET /api/clientes; POST /api/clientes` |
| `test_obra_crud_logical_delete_and_audit` | `tests/test_lims_flow.py` | `POST /api/clientes` |
| `test_cliente_rejects_duplicate_by_code_or_normalized_name` | `tests/test_lims_flow.py` | `POST /api/clientes` |
| `test_cliente_rejects_invalid_phone_and_email` | `tests/test_lims_flow.py` | `POST /api/clientes` |
| `test_personal_crud_logical_delete_validation_and_audit` | `tests/test_lims_flow.py` | `GET /api/personal; POST /api/personal` |
| `test_personal_delete_rejects_when_active_samples_exist` | `tests/test_lims_flow.py` | `GET /api/personal; POST /api/sync/batches` |
| `test_sync_batch_creates_personal_and_sample_with_local_id` | `tests/test_lims_flow.py` | `POST /api/sync/batches` |
| `test_cliente_delete_rejects_when_active_samples_exist` | `tests/test_lims_flow.py` | `GET /api/clientes; POST /api/sync/batches` |
| `test_sync_batch_creates_cliente_obra_and_sample_with_local_ids` | `tests/test_lims_flow.py` | `POST /api/sync/batches` |
| `test_remision_crud_trace_and_qr_verification` | `tests/test_lims_flow.py` | `POST /api/remisiones` |
| `test_remision_accepts_multiple_samples_and_generates_codes` | `tests/test_lims_flow.py` | `POST /api/remisiones` |
| `test_sync_batch_creates_remision_and_sample_with_local_id` | `tests/test_lims_flow.py` | `POST /api/sync/batches` |
| `test_midnight_sampling_keeps_local_expected_test_date` | `tests/test_lims_flow.py` | `POST /api/sync/batches` |
| `test_daily_break_report_lists_scheduled_specimens_with_traceability` | `tests/test_lims_flow.py` | `GET /api/reportes/rupturas-diarias; POST /api/sync/batches` |
| `test_daily_break_report_includes_overdue_pending_separately` | `tests/test_lims_flow.py` | `GET /api/reportes/rupturas-diarias; POST /api/sync/batches` |
| `test_daily_break_report_can_query_future_date_range` | `tests/test_lims_flow.py` | `GET /api/reportes/rupturas-diarias; POST /api/sync/batches` |
| `test_daily_break_report_excludes_tested_by_default_and_can_include_them` | `tests/test_lims_flow.py` | `GET /api/reportes/rupturas-diarias; POST /api/sync/batches` |
| `test_operation_summary_counts_today_breaks_and_inventory_alerts` | `tests/test_lims_flow.py` | `GET /api/operacion/resumen; POST /api/sync/batches` |
| `test_traceability_search_finds_specimen_sample_remision_and_inventory` | `tests/test_lims_flow.py` | `GET /api/trazabilidad/buscar; POST /api/sync/batches` |
| `test_remision_expediente_and_alert_actions_are_audited` | `tests/test_lims_flow.py` | `GET /api/alertas; GET /api/remisiones; POST /api/sync/batches` |
| `test_csv_import_analyzes_bom_preview_and_executes_idempotently` | `tests/test_lims_flow.py` | `GET /api/trazabilidad/buscar; POST /api/importaciones/csv/analizar` |
| `test_csv_import_accepts_appsheet_sample_rows_and_releases_legacy_molds` | `tests/test_lims_flow.py` | `GET /api/trazabilidad/buscar; POST /api/importaciones/csv/analizar` |
| `test_csv_import_marks_invalid_logistics_order_before_execute` | `tests/test_lims_flow.py` | `POST /api/importaciones/csv/analizar` |
| `test_csv_import_marks_invalid_mixture_values_before_execute` | `tests/test_lims_flow.py` | `POST /api/importaciones/csv/analizar` |
| `test_csv_import_appsheet_duplicate_legacy_ids_get_unique_sample_codes` | `tests/test_lims_flow.py` | `POST /api/importaciones/csv/analizar` |
| `test_csv_import_detects_missing_required_and_exports_errors` | `tests/test_lims_flow.py` | `POST /api/importaciones/csv/analizar` |
| `test_receiving_specimen_creates_physical_trace` | `tests/test_lims_flow.py` | `POST /api/sync/batches` |
| `test_expired_calibration_blocks_critical_result` | `tests/test_lims_flow.py` | `GET /api/alertas; POST /api/sync/batches` |
| `test_approved_result_is_immutable_and_report_is_verifiable` | `tests/test_lims_flow.py` | `POST /api/informes; POST /api/sync/batches` |
| `test_bootstrap_includes_available_physical_mold_inventory` | `tests/test_lims_flow.py` | `GET /api/catalogs/bootstrap` |
| `test_seeded_inventory_series_are_loaded` | `tests/test_lims_flow.py` | `GET /api/inventario` |
| `test_sync_assigns_four_distinct_physical_molds` | `tests/test_lims_flow.py` | `GET /api/inventario; POST /api/sync/batches` |
| `test_duplicate_physical_mold_in_same_sample_returns_sync_conflict` | `tests/test_lims_flow.py` | `GET /api/muestras; POST /api/sync/batches` |
| `test_second_device_cannot_reuse_active_physical_mold` | `tests/test_lims_flow.py` | `POST /api/sync/batches` |
| `test_releasing_mold_makes_it_available_and_keeps_history` | `tests/test_lims_flow.py` | `GET /api/inventario; POST /api/sync/batches` |
| `test_maintenance_or_inactive_molds_are_not_available` | `tests/test_lims_flow.py` | `GET /api/catalogs/bootstrap; GET /api/inventario` |
| `test_inventory_crud_rejects_duplicate_normalized_code` | `tests/test_lims_flow.py` | `POST /api/inventario` |
| `test_cannot_logically_delete_mold_with_active_assignment` | `tests/test_lims_flow.py` | `GET /api/inventario; POST /api/sync/batches` |
| `test_close_calibration_updates_inventory_and_availability` | `tests/test_lims_flow.py` | `GET /api/inventario; POST /api/inventario` |
| `test_expired_calibrated_mold_is_excluded_from_bootstrap_and_sync` | `tests/test_lims_flow.py` | `GET /api/catalogs/bootstrap; POST /api/inventario; POST /api/sync/batches` |
| `test_inventory_alerts_include_calibration_and_overdue_maintenance` | `tests/test_lims_flow.py` | `GET /api/inventario/alertas; POST /api/inventario` |
| `test_field_user_cannot_escalate_personal_by_rest_or_sync` | `tests/test_pilot_compression.py` | `POST /api/personal; POST /api/sync/batches` |
| `test_sync_rejects_reused_op_id_with_different_payload` | `tests/test_pilot_compression.py` | `POST /api/sync/batches` |
| `test_evidence_upload_is_idempotent_and_hash_verified` | `tests/test_pilot_compression.py` | `—` |
| `test_partial_report_requires_approval_and_keeps_historical_versions` | `tests/test_pilot_compression.py` | `POST /api/ensayes/reportes` |
| `test_sync_reuses_remision_within_batch` | `tests/test_remision_reuse.py` | `GET /api/muestras; GET /api/remisiones; POST /api/sync/batches` |
| `test_sync_retry_duplicate_remision_is_reused` | `tests/test_remision_reuse.py` | `GET /api/remisiones; POST /api/sync/batches` |
| `test_duplicate_remision_endpoint_returns_409_with_existing_id` | `tests/test_remision_reuse.py` | `GET /api/remisiones; POST /api/remisiones; POST /api/sync/batches` |

### UI

- `boton agregar especimen agrega una fila visible` (`tests/ui_add_specimen.spec.js`)
- `init no se rompe si una muestra viene sin especimenes` (`tests/ui_add_specimen.spec.js`)
- `pestanas conservan datos y permiten crear inventario` (`tests/ui_add_specimen.spec.js`)
- `muestreo permite crear cliente y obra desde selectores` (`tests/ui_add_specimen.spec.js`)
- `validacion de obra usa aviso interno y no alerta nativa` (`tests/ui_add_specimen.spec.js`)
- `telefono de cliente filtra letras en captura` (`tests/ui_add_specimen.spec.js`)
- `muestreo permite crear empleado y usarlo como laboratorista` (`tests/ui_add_specimen.spec.js`)
- `muestreo permite crear remision desde cliente y obra seleccionados` (`tests/ui_add_specimen.spec.js`)
- `molde en mantenimiento desaparece del selector de muestreo` (`tests/ui_add_specimen.spec.js`)
- `muestreo muestra resumen operativo y bloqueo visual de cierre incompleto` (`tests/ui_add_specimen.spec.js`)
- `vista movil conserva controles principales sin traslape critico` (`tests/ui_add_specimen.spec.js`)
- `operacion consulta reporte diario de rupturas y exporta csv` (`tests/ui_add_specimen.spec.js`)
- `operacion muestra tablero y consulta trazabilidad por codigo` (`tests/ui_add_specimen.spec.js`)
- `checklist y evidencia visual se muestran en cierre de muestra` (`tests/ui_add_specimen.spec.js`)
- `operacion analiza previsualiza y ejecuta migracion csv` (`tests/ui_add_specimen.spec.js`)
- `cerrar muestra muestra confirmacion y reinicia el formulario conservando selecciones` (`tests/ui_cierre_muestra.spec.js`)
- `remision repetida se reutiliza sin crear duplicado` (`tests/ui_cierre_muestra.spec.js`)
- `doble submit en cerrar muestra no duplica el envio` (`tests/ui_cierre_muestra.spec.js`)
- `lista reportes de ensaye al abrir la pestania` (`tests/ui_ensayes.spec.js`)
- `ver detalle muestra encabezado y especimenes` (`tests/ui_ensayes.spec.js`)
- `capturar ruptura guarda masa, carga y falla del especimen` (`tests/ui_ensayes.spec.js`)
- `crear reporte desde muestras sin reporte` (`tests/ui_ensayes.spec.js`)
- `emitir reporte genera QR y cambia estado a emitido` (`tests/ui_ensayes.spec.js`)
- `acordeon colapsa y expande las secciones de muestreo` (`tests/ui_muestreo.spec.js`)
- `stepper refleja progreso y navega por secciones` (`tests/ui_muestreo.spec.js`)
- `borrador se guarda en autosave y se restaura tras recargar` (`tests/ui_muestreo.spec.js`)
- `cerrar muestra local limpia el borrador autoguardado` (`tests/ui_muestreo.spec.js`)
- `checklist de cierre se actualiza conforme se completa la captura` (`tests/ui_muestreo.spec.js`)
- `alerta de revenimiento advierte cuando el valor obtenido sale de tolerancia` (`tests/ui_muestreo.spec.js`)
- `resumen de tiempos calcula duraciones al capturar la logistica` (`tests/ui_muestreo.spec.js`)
- `fotografía y borrador sobreviven reapertura sin red con Service Worker` (`tests/ui_offline_pilot.spec.js`)
