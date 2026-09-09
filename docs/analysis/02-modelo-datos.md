<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Modelo de datos

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Modelo de datos

Tablas: **32** | Enums: **21** | Índices: **18**

### Tablas

| Clase | Tabla | Columnas | Relaciones | Constraints |
|---|---|---|---|---|
| `Cliente` | `clientes` | 11 | 0 | no |
| `Obra` | `obras` | 9 | 0 | sí |
| `Personal` | `personal` | 13 | 0 | no |
| `UserSession` | `user_sessions` | 10 | 0 | no |
| `Concretera` | `concreteras` | 4 | 0 | no |
| `Remision` | `remisiones` | 20 | 0 | sí |
| `UbicacionLaboratorio` | `ubicaciones_laboratorio` | 6 | 0 | no |
| `TipoMolde` | `tipos_molde` | 11 | 0 | sí |
| `EquipoLaboratorio` | `equipos_laboratorio` | 12 | 0 | sí |
| `InventarioItem` | `inventario_items` | 22 | 0 | sí |
| `MuestraCampo` | `muestras_campo` | 29 | 0 | sí |
| `TiemposLogistica` | `tiempos_logistica` | 6 | 0 | sí |
| `EspecificacionMezcla` | `especificaciones_mezcla` | 17 | 0 | sí |
| `Especimen` | `especimenes` | 20 | 0 | sí |
| `AsignacionMoldeEspecimen` | `asignaciones_molde_especimen` | 11 | 0 | no |
| `MovimientoInventario` | `movimientos_inventario` | 9 | 0 | no |
| `MantenimientoInventario` | `mantenimientos_inventario` | 14 | 0 | no |
| `MuestraEquipoUso` | `muestra_equipo_uso` | 8 | 0 | sí |
| `MovimientoEspecimen` | `movimientos_especimen` | 9 | 0 | no |
| `ResultadoEnsaye` | `resultados_ensaye` | 26 | 0 | sí |
| `EvidenciaDigital` | `evidencias_digitales` | 11 | 0 | sí |
| `Informe` | `informes` | 18 | 0 | no |
| `InformeVersion` | `informe_versiones` | 13 | 0 | sí |
| `FolioCounter` | `folio_counters` | 2 | 0 | no |
| `ConfiguracionLab` | `configuracion_lab` | 13 | 0 | no |
| `Alerta` | `alertas` | 13 | 0 | no |
| `AuditLog` | `audit_log` | 12 | 0 | no |
| `ReglaEdadEnsaye` | `reglas_edad_ensaye` | 7 | 0 | sí |
| `SyncOperation` | `sync_operations` | 11 | 0 | sí |
| `ImportacionCsv` | `importaciones_csv` | 20 | 0 | no |
| `ImportacionFila` | `importacion_filas` | 11 | 0 | sí |
| `ImportacionMapeoLegacy` | `importacion_mapeos_legacy` | 11 | 0 | sí |

### Enums

- **`PersonalRol`**: `administrador`, `jefatura_laboratorio`, `laboratorista_campo`, `tecnico_laboratorio`, `residente_obra`, `cliente_consulta`
- **`MuestraEstado`**: `borrador_local`, `cerrada_en_campo`, `sincronizada`, `recibida_laboratorio`, `en_proceso`, `cerrada`, `anulada`
- **`RemisionEstado`**: `abierta`, `cerrada`, `anulada`
- **`FamiliaEspecimen`**: `cilindro`, `viga`
- **`EspecimenEstado`**: `creado_campo`, `en_transito`, `recibido_curado`, `listo_ruptura`, `ensayado`, `archivado`, `descartado`, `anulado`
- **`EquipoTipo`**: `placa_revenimiento`, `cono`, `varilla`, `cucharon`, `termometro`, `carretilla`, `equipo_contenido_aire`, `prensa_compresion`, `maquina_flexion`, `bascula`, `calibrador`, `otro`
- **`UbicacionTipo`**: `recepcion`, `pila_curado`, `camara_humeda`, `mesa_ruptura`, `archivo`, `desecho`
- **`TipoEnsaye`**: `compresion`, `flexion`
- **`ResultadoEstado`**: `capturado`, `revisado`, `aprobado`, `anulado`, `rectificado`
- **`EvidenciaTipo`**: `foto`, `firma_residente`, `firma_laboratorista`, `documento`, `qr`, `otro`
- **`InformeEstado`**: `borrador`, `emitido`, `anulado`, `rectificado`
- **`AlertaTipo`**: `revenimiento_fuera_tolerancia`, `descarga_prolongada`, `espera_obra_prolongada`, `especimen_vencido`, `calibracion_vencida`, `dato_incompleto`, `conflicto_sync`
- **`AlertaEstado`**: `abierta`, `reconocida`, `resuelta`, `descartada`
- **`AlertaSeveridad`**: `baja`, `media`, `alta`, `critica`
- **`ImportacionCsvEstado`**: `analizada`, `preview_generado`, `importada`, `importada_con_errores`, `error`
- **`ImportacionFilaEstado`**: `pendiente`, `valida`, `error_validacion`, `importada`, `omitida`
- **`InventarioCategoria`**: `molde_cilindro`, `molde_viga`, `herramienta`, `equipo_auxiliar`, `consumible`
- **`InventarioEstado`**: `disponible`, `reservado_campo`, `en_uso`, `en_curado`, `en_limpieza`, `mantenimiento`, `baja`
- **`InventarioCondicion`**: `bueno`, `requiere_revision`, `danado`
- **`MantenimientoTipo`**: `preventivo`, `correctivo`, `limpieza`, `revision`, `calibracion`
- **`MantenimientoEstado`**: `programado`, `en_proceso`, `completado`, `vencido`, `cancelado`

### Índices globales

- `idx_muestras_fecha`
- `idx_muestras_estado`
- `idx_muestras_remision`
- `idx_especimen_codigo_fisico`
- `idx_especimen_codigo_especimen`
- `idx_remisiones_estado_fecha`
- `idx_resultados_fecha`
- `uq_resultado_actual`
- `idx_alertas_estado`
- `idx_audit_entidad`
- `idx_inventario_estado_categoria`
- `idx_inventario_calibracion`
- `idx_movimientos_inventario_item`
- `idx_mantenimientos_inventario_item`
- `idx_importaciones_csv_estado`
- `idx_importacion_filas_importacion_estado`
- `idx_importacion_mapeos_entidad`
- `uq_asignacion_molde_activa`
