<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Resumen del proyecto

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

# Resumen del proyecto — LIMS Concreto

Generado: 2026-09-09T12:35:34-05:00

## Indicadores

- Archivos rastreados: **119** (18773 líneas)
- Tablas: **32** | Enums: **21**
- Endpoints: **84**
- Funciones de negocio: **130**
- Tests backend: **69** | Tests UI: **31**
- Marcadores pendientes: **3**

## Rutas de archivos

- `AGENTS.md`
- `README.md`
- `app/__init__.py`
- `app/api.py`
- `app/database.py`
- `app/main.py`
- `app/migrations.py`
- `app/models.py`
- `app/routers/__init__.py`
- `app/routers/auth.py`
- `app/routers/catalogs.py`
- `app/routers/deps.py`
- `app/routers/ensayes.py`
- `app/routers/evidence.py`
- `app/routers/imports.py`
- `app/routers/inventory.py`
- `app/routers/reports.py`
- `app/routers/samples.py`
- `app/routers/specimen.py`
- `app/routers/sync_v2.py`
- `app/schemas/__init__.py`
- `app/schemas/base.py`
- `app/schemas/catalogos.py`
- `app/schemas/muestras.py`
- `app/schemas/sync.py`
- `app/services/__init__.py`
- `app/services/auth.py`
- `app/services/base.py`
- `app/services/catalogos.py`
- `app/services/configuracion.py`
- `app/services/ensayes.py`
- `app/services/equipos.py`
- `app/services/importaciones.py`
- `app/services/inventario.py`
- `app/services/muestras.py`
- `app/services/reportes.py`
- `app/services/seed.py`
- `app/services/storage.py`
- `package.json`
- `requirements.txt`
- `tests/conftest.py`
- `tests/test_auth_settings.py`
- `tests/test_ensayes.py`
- `tests/test_lims_flow.py`
- `tests/test_pilot_compression.py`
- `tests/test_remision_reuse.py`
- `tests/ui_add_specimen.spec.js`
- `tests/ui_cierre_muestra.spec.js`
- `tests/ui_ensayes.spec.js`
- `tests/ui_helpers.js`
- `tests/ui_muestreo.spec.js`
- `tests/ui_offline_pilot.spec.js`
- `tools/__init__.py`
- `tools/analyze_project.py`
- `tools/analyzers/__init__.py`
- `tools/analyzers/base.py`
- `tools/analyzers/deps.py`
- `tools/analyzers/diff.py`
- `tools/analyzers/frontend.py`
- `tools/analyzers/lint.py`
- `tools/analyzers/models.py`
- `tools/analyzers/routes.py`
- `tools/analyzers/services.py`
- `tools/analyzers/structure.py`
- `tools/analyzers/sync.py`
- `tools/analyzers/tests.py`
- `tools/analyzers/todos.py`
- `tools/pilot_backup.py`
- `tools/run_playwright_server.py`
- `web/app.js`
- `web/index.html`
- `web/js/admin.js`
- `web/js/api.js`
- `web/js/auth.js`
- `web/js/catalogos.js`
- `web/js/dom.js`
- `web/js/ensayes.js`
- `web/js/inventario.js`
- `web/js/migracion.js`
- `web/js/muestreo.js`
- `web/js/muestreo/build.js`
- `web/js/muestreo/draft.js`
- `web/js/muestreo/especimenes.js`
- `web/js/muestreo/evidencia.js`
- `web/js/muestreo/reset.js`
- `web/js/muestreo/resumen.js`
- `web/js/muestreo/validacion.js`
- `web/js/offline-db.js`
- `web/js/operacion.js`
- `web/js/records.js`
- `web/js/rupturas.js`
- `web/js/shared/state.js`
- `web/js/shared/sync.js`
- `web/js/shared/ui.js`
- `web/js/store.js`
- `web/js/tablero.js`
- `web/js/toast.js`
- `web/js/trazabilidad.js`
- `web/manifest.json`
- `web/styles.css`
- `web/styles/auth.css`
- `web/styles/base.css`
- `web/styles/ensayes.css`
- `web/styles/forms.css`
- `web/styles/inventario.css`
- `web/styles/layout.css`
- `web/styles/migracion.css`
- `web/styles/muestreo/draft.css`
- `web/styles/muestreo/evidence.css`
- `web/styles/muestreo/panels.css`
- `web/styles/muestreo/specimens.css`
- `web/styles/muestreo/stepper.css`
- `web/styles/operacion.css`
- `web/styles/responsive.css`
- `web/styles/rupturas.css`
- `web/styles/tablero.css`
- `web/styles/trazabilidad.css`
- `web/sw.js`
- `web/verify.html`

## Comandos útiles

```powershell
python tools/analyze_project.py --tree --models --routes --sync --frontend --tests --deps --todos --lint
python tools/analyze_project.py --all --report
python tools/analyze_project.py --diff
```
