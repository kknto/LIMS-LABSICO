<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Sync offline

Generado: 2026-08-19T17:26:00-05:00  
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Sync offline

Handler en: `app/routers/sync.py`

### Entidades sincronizables en el dispatcher

`clientes`, `obras`, `personal`, `remisiones`, `muestras_campo`

### Campos de sincronización en el modelo

| Entidad | Campos |
|---|---|
| `Remision` | `origen_dispositivo_id`, `client_local_id` |
| `MuestraCampo` | `origen_dispositivo_id`, `client_local_id` |

Idempotencia por `SyncOperation` (device_id + op_id UNIQUE): **sí**

### Tipos de conflicto

- `conflicto_catalogo`
- `conflicto_inventario`
- `conflicto_sync`
