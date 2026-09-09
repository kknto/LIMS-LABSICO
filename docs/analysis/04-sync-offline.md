<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Sync offline

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Sync offline

Handler en: `no detectado`

### Entidades sincronizables en el dispatcher

—

### Campos de sincronización en el modelo

| Entidad | Campos |
|---|---|
| `Remision` | `origen_dispositivo_id`, `client_local_id` |
| `MuestraCampo` | `origen_dispositivo_id`, `client_local_id` |

Idempotencia por `SyncOperation` (device_id + op_id UNIQUE): **sí**

### Tipos de conflicto
