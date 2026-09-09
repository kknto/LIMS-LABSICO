<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# API REST

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## API REST

Endpoints: **84** (rutas en `app/routers/auth.py`, `app/routers/catalogs.py`, `app/routers/deps.py`, `app/routers/ensayes.py`, `app/routers/evidence.py`, `app/routers/imports.py`, `app/routers/inventory.py`, `app/routers/reports.py`, `app/routers/samples.py`, `app/routers/specimen.py`, `app/routers/sync_v2.py`)

| Método | Ruta | Función | Rol | Auditoría | Sync |
|---|---|---|---|---|---|
| `GET` | `/alertas` | `list_alerts` | publico |  |  |
| `POST` | `/alertas/{alert_id}/ack` | `acknowledge_alert` | publico | sí |  |
| `POST` | `/alertas/{alert_id}/resolver` | `resolve_alert` | publico | sí |  |
| `POST` | `/auth/change-password` | `change_password` | publico | sí |  |
| `POST` | `/auth/login` | `login` | publico | sí |  |
| `POST` | `/auth/logout` | `logout` | publico |  |  |
| `GET` | `/auth/me` | `me` | publico |  |  |
| `GET` | `/catalogs/bootstrap` | `catalogs_bootstrap` | publico |  |  |
| `GET` | `/clientes` | `list_clientes` | publico |  |  |
| `POST` | `/clientes` | `create_cliente` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `DELETE` | `/clientes/{cliente_id}` | `delete_cliente` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `PATCH` | `/clientes/{cliente_id}` | `patch_cliente` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/clientes/{cliente_id}/obras` | `list_cliente_obras` | publico |  |  |
| `POST` | `/clientes/{cliente_id}/obras` | `create_obra` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/ensayes/muestras-sin-reporte` | `muestras_sin_reporte` | publico |  |  |
| `GET` | `/ensayes/reportes` | `reportes_list` | publico |  |  |
| `POST` | `/ensayes/reportes` | `reportes_create` | publico |  |  |
| `GET` | `/ensayes/reportes/{report_id}` | `reporte_detail` | publico |  |  |
| `GET` | `/ensayes/reportes/{report_id}/archivo` | `reporte_archivo` | publico |  |  |
| `POST` | `/especimenes/{specimen_id}/descartar` | `discard_specimen` | administrador, jefatura_laboratorio | sí |  |
| `POST` | `/especimenes/{specimen_id}/ensaye` | `test_specimen` | administrador, jefatura_laboratorio, tecnico_laboratorio | sí |  |
| `POST` | `/especimenes/{specimen_id}/liberar-molde` | `release_specimen_mold` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `POST` | `/especimenes/{specimen_id}/movimientos` | `specimen_move` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `POST` | `/especimenes/{specimen_id}/recepcion` | `receive_specimen` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `GET` | `/evidencias/{evidence_id}/archivo` | `download_evidence` | publico |  |  |
| `GET` | `/importaciones` | `list_csv_imports` | publico |  |  |
| `POST` | `/importaciones/csv/analizar` | `analyze_csv_upload` | administrador, jefatura_laboratorio |  |  |
| `GET` | `/importaciones/{importacion_id}` | `get_csv_import` | publico |  |  |
| `POST` | `/importaciones/{importacion_id}/ejecutar` | `execute_csv_import_endpoint` | administrador, jefatura_laboratorio |  |  |
| `GET` | `/importaciones/{importacion_id}/errores.csv` | `get_csv_import_errors` | publico |  |  |
| `POST` | `/importaciones/{importacion_id}/previsualizar` | `preview_csv_import_endpoint` | administrador, jefatura_laboratorio |  |  |
| `POST` | `/informes` | `create_report` | administrador, jefatura_laboratorio | sí |  |
| `POST` | `/informes/{report_id}/anular` | `anular_report` | publico | sí |  |
| `POST` | `/informes/{report_id}/emitir` | `emit_report` | publico | sí |  |
| `POST` | `/informes/{report_id}/rectificar` | `rectificar_report` | publico | sí |  |
| `GET` | `/inventario` | `list_inventory` | publico |  |  |
| `POST` | `/inventario` | `create_inventory_item` | administrador, jefatura_laboratorio | sí |  |
| `GET` | `/inventario/alertas` | `list_inventory_alerts` | publico |  |  |
| `DELETE` | `/inventario/{item_id}` | `delete_inventory_item` | administrador, jefatura_laboratorio | sí |  |
| `PATCH` | `/inventario/{item_id}` | `patch_inventory_item` | administrador, jefatura_laboratorio | sí |  |
| `GET` | `/inventario/{item_id}/mantenimientos` | `list_item_maintenances` | publico |  |  |
| `POST` | `/inventario/{item_id}/mantenimientos` | `create_item_maintenance` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `POST` | `/inventario/{item_id}/movimientos` | `inventory_move` | administrador, jefatura_laboratorio, tecnico_laboratorio | sí |  |
| `POST` | `/jobs/mark-ready` | `mark_ready` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `PATCH` | `/mantenimientos/{maintenance_id}` | `patch_maintenance` | administrador, jefatura_laboratorio, tecnico_laboratorio | sí |  |
| `POST` | `/mantenimientos/{maintenance_id}/cancelar` | `cancel_maintenance` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `POST` | `/mantenimientos/{maintenance_id}/cerrar` | `close_maintenance` | administrador, jefatura_laboratorio, tecnico_laboratorio |  |  |
| `GET` | `/muestras` | `list_muestras` | publico |  |  |
| `POST` | `/muestras` | `create_muestra` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/muestras/{sample_id}` | `get_muestra` | publico |  |  |
| `POST` | `/muestras/{sample_id}/anular` | `cancel_muestra` | administrador, jefatura_laboratorio | sí |  |
| `POST` | `/muestras/{sample_id}/cerrar` | `close_muestra` | publico | sí |  |
| `PUT` | `/muestras/{sample_id}/evidencias/{client_local_id}` | `upload_evidence` | publico | sí |  |
| `DELETE` | `/obras/{obra_id}` | `delete_obra` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `PATCH` | `/obras/{obra_id}` | `patch_obra` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/operacion/resumen` | `get_operation_summary` | publico |  |  |
| `GET` | `/personal` | `list_personal` | publico |  |  |
| `POST` | `/personal` | `create_personal` | jefatura_laboratorio, laboratorista_campo |  |  |
| `DELETE` | `/personal/{person_id}` | `delete_personal` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `PATCH` | `/personal/{person_id}` | `patch_personal` | administrador |  |  |
| `PATCH` | `/personal/{person_id}/password` | `reset_personal_password` | administrador | sí |  |
| `GET` | `/public/verify/especimen/{qr_token}` | `verify_especimen` | publico |  |  |
| `GET` | `/public/verify/muestra/{qr_token}` | `verify_muestra` | publico |  |  |
| `GET` | `/public/verify/remision/{qr_token}` | `verify_remision` | publico |  |  |
| `GET` | `/public/verify/{qr_token}` | `verify_report` | publico |  |  |
| `GET` | `/qr/especimen/{specimen_id}.svg` | `especimen_qr` | publico |  |  |
| `GET` | `/qr/muestra/{sample_id}.svg` | `muestra_qr` | publico |  |  |
| `GET` | `/qr/remision/{remision_id}.svg` | `remision_qr` | publico |  |  |
| `GET` | `/remisiones` | `list_remisiones` | publico |  |  |
| `POST` | `/remisiones` | `create_remision` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `DELETE` | `/remisiones/{remision_id}` | `delete_remision` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/remisiones/{remision_id}` | `get_remision` | publico |  |  |
| `PATCH` | `/remisiones/{remision_id}` | `patch_remision` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/remisiones/{remision_id}/expediente` | `get_remision_expediente` | publico |  |  |
| `POST` | `/remisiones/{remision_id}/muestras` | `create_remision_muestra` | administrador, jefatura_laboratorio, laboratorista_campo |  |  |
| `GET` | `/remisiones/{remision_id}/trazabilidad` | `get_remision_trace` | publico |  |  |
| `GET` | `/reportes/rupturas-diarias` | `get_daily_break_report` | publico |  |  |
| `PATCH` | `/resultados/{result_id}` | `patch_result` | publico | sí |  |
| `POST` | `/resultados/{result_id}/aprobar` | `approve_result` | administrador, jefatura_laboratorio | sí |  |
| `POST` | `/resultados/{result_id}/rectificar` | `rectify_result` | administrador, jefatura_laboratorio | sí |  |
| `GET` | `/settings` | `get_settings` | publico |  |  |
| `PATCH` | `/settings` | `patch_settings` | administrador |  |  |
| `POST` | `/sync/batches` | `sync_batch` | publico |  |  |
| `GET` | `/trazabilidad/buscar` | `search_traceability` | publico |  |  |
