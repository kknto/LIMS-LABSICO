<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Chequeos de consistencia

Generado: 2026-08-19T17:26:00-05:00  
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Chequeos de consistencia

Hallazgos: **3**

| Archivo | Tipo | Detalle |
|---|---|---|
| `web/js/catalogos.js` | `simbolo_inexistente` | importa `updateMuestreoSummary` que `muestreo` no exporta |
| `web/js/muestreo.js` | `stub` | archivo de 7 líneas que solo re-exporta (posible indirección innecesaria) |
| `app/services/reportes.py` | `import_duplicado` | `Image` importado 2 veces |
