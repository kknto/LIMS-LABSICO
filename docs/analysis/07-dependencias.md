<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Dependencias

Generado: 2026-09-09T12:35:35-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Dependencias

### Python (`requirements.txt`)

- `fastapi>=0.115`
- `uvicorn[standard]>=0.30`
- `sqlalchemy>=2.0`
- `pydantic>=2.7`
- `pytest>=8.0`
- `httpx>=0.27`
- `segno>=1.6`
- `reportlab>=4.0`
- `python-multipart>=0.0.9`
- `psycopg2-binary>=2.9`
- `alembic>=1.13`
- `boto3>=1.34`

### Node (`package.json`)

- `@playwright/test@^1.62.1`

| Script | Comando |
|---|---|
| `test:ui` | `playwright test --reporter=list` |

### Imports Python por módulo

- `app/api.py` → `database`, `fastapi`, `routers`, `routers.deps`, `services`, `sqlalchemy`, `sqlalchemy.orm`
- `app/database.py` → `os`, `pathlib`, `sqlalchemy`, `sqlalchemy.orm`
- `app/main.py` → `alembic`, `alembic.config`, `api`, `contextlib`, `database`, `fastapi`, `fastapi.middleware.cors`, `fastapi.responses`
- `app/migrations.py` → `sqlalchemy`, `sqlalchemy.engine`
- `app/models.py` → `database`, `enum`, `sqlalchemy`, `sqlalchemy.orm`, `uuid`
- `app/routers/auth.py` → `database`, `fastapi`, `services`, `services.auth`, `sqlalchemy`, `sqlalchemy.orm`
- `app/routers/catalogs.py` → `database`, `datetime`, `deps`, `fastapi`, `io`, `json`, `os`, `segno`
- `app/routers/deps.py` → `database`, `fastapi`, `io`, `os`, `segno`, `services`, `services.auth`, `sqlalchemy`
- `app/routers/ensayes.py` → `database`, `deps`, `fastapi`, `services`, `services.storage`, `sqlalchemy`, `sqlalchemy.orm`
- `app/routers/evidence.py` → `database`, `deps`, `fastapi`, `hashlib`, `services`, `services.storage`, `sqlalchemy`, `sqlalchemy.orm`
- `app/routers/imports.py` → `database`, `datetime`, `deps`, `fastapi`, `io`, `json`, `os`, `segno`
- `app/routers/inventory.py` → `database`, `datetime`, `deps`, `fastapi`, `io`, `json`, `os`, `segno`
- `app/routers/reports.py` → `database`, `datetime`, `deps`, `fastapi`, `io`, `json`, `os`, `segno`
- `app/routers/samples.py` → `database`, `datetime`, `deps`, `fastapi`, `io`, `json`, `os`, `segno`
- `app/routers/specimen.py` → `database`, `datetime`, `deps`, `fastapi`, `io`, `json`, `os`, `segno`
- `app/routers/sync_v2.py` → `database`, `deps`, `fastapi`, `hashlib`, `json`, `schemas.sync`, `services`, `sqlalchemy`
- `app/schemas/__init__.py` → `catalogos`, `muestras`
- `app/schemas/base.py` → `pydantic`, `re`
- `app/schemas/catalogos.py` → `base`, `datetime`, `pydantic`, `typing`
- `app/schemas/muestras.py` → `pydantic`, `typing`
- `app/schemas/sync.py` → `pydantic`, `typing`
- `app/services/__init__.py` → `base`, `catalogos`, `configuracion`, `ensayes`, `equipos`, `importaciones`, `inventario`, `muestras`
- `app/services/auth.py` → `base`, `datetime`, `hashlib`, `secrets`, `sqlalchemy`, `sqlalchemy.orm`
- `app/services/base.py` → `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`, `io`, `json`, `math`
- `app/services/catalogos.py` → `auth`, `base`, `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`, `io`
- `app/services/configuracion.py` → `base`, `fastapi`, `sqlalchemy.orm`
- `app/services/ensayes.py` → `base`, `datetime`, `decimal`, `muestras`, `sqlalchemy`, `sqlalchemy.orm`
- `app/services/equipos.py` → `base`, `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`, `io`, `json`
- `app/services/importaciones.py` → `base`, `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`, `inventario`, `io`
- `app/services/inventario.py` → `base`, `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`, `io`, `json`
- `app/services/muestras.py` → `base`, `catalogos`, `csv`, `datetime`, `decimal`, `equipos`, `fastapi`, `hashlib`
- `app/services/reportes.py` → `PIL`, `base`, `catalogos`, `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`
- `app/services/seed.py` → `auth`, `base`, `csv`, `datetime`, `decimal`, `fastapi`, `hashlib`, `io`
- `app/services/storage.py` → `boto3`, `os`, `pathlib`
- `tests/conftest.py` → `app.database`, `app.main`, `app.services`, `fastapi.testclient`, `os`, `pathlib`, `pytest`, `sys`
- `tests/test_auth_settings.py` → `pytest`
- `tests/test_ensayes.py` → `app`, `app.database`, `hashlib`, `sqlalchemy`, `test_lims_flow`
- `tests/test_lims_flow.py` → `app`, `app.database`, `datetime`, `sqlalchemy`
- `tests/test_pilot_compression.py` → `app`, `app.database`, `hashlib`, `sqlalchemy`, `test_lims_flow`
- `tests/test_remision_reuse.py` → `app`, `app.database`, `sqlalchemy`
- `tools/analyze_project.py` → `__future__`, `analyzers.base`, `argparse`, `datetime`, `importlib`, `json`, `pathlib`, `pkgutil`
- `tools/analyzers/base.py` → `__future__`, `datetime`, `hashlib`, `json`, `pathlib`
- `tools/analyzers/deps.py` → `__future__`, `ast`, `base`, `json`, `re`
- `tools/analyzers/diff.py` → `__future__`, `base`
- `tools/analyzers/frontend.py` → `__future__`, `base`, `re`
- `tools/analyzers/lint.py` → `__future__`, `ast`, `base`, `collections`, `re`
- `tools/analyzers/models.py` → `__future__`, `ast`, `base`, `collections`
- `tools/analyzers/routes.py` → `__future__`, `ast`, `base`
- `tools/analyzers/services.py` → `__future__`, `ast`, `base`
- `tools/analyzers/structure.py` → `__future__`, `base`, `collections`
- `tools/analyzers/sync.py` → `__future__`, `base`, `re`
- `tools/analyzers/tests.py` → `__future__`, `ast`, `base`, `re`
- `tools/analyzers/todos.py` → `__future__`, `base`, `re`
- `tools/pilot_backup.py` → `argparse`, `datetime`, `hashlib`, `json`, `os`, `pathlib`, `shutil`, `subprocess`
- `tools/run_playwright_server.py` → `os`, `pathlib`, `sys`, `uvicorn`

### Imports JS por módulo

- `web/app.js` → `./js/api.js`, `./js/auth.js`, `./js/admin.js`, `./js/dom.js`, `./js/catalogos.js`, `./js/muestreo.js`, `./js/inventario.js`, `./js/rupturas.js`
- `web/js/admin.js` → `./shared/state.js`, `./api.js`, `./dom.js`, `./toast.js`
- `web/js/api.js` → `./auth.js`, `./offline-db.js`
- `web/js/auth.js` → `./dom.js`, `./toast.js`
- `web/js/catalogos.js` → `./dom.js`, `./muestreo/resumen.js`, `./records.js`, `./shared/state.js`, `./shared/ui.js`, `./store.js`, `./toast.js`, `./api.js`
- `web/js/ensayes.js` → `./shared/state.js`, `./api.js`, `./auth.js`, `./dom.js`, `./toast.js`
- `web/js/inventario.js` → `./shared/state.js`, `./shared/sync.js`, `./dom.js`, `./shared/ui.js`, `./toast.js`, `./api.js`
- `web/js/migracion.js` → `./shared/state.js`, `./shared/sync.js`, `./api.js`, `./dom.js`, `./shared/ui.js`, `./toast.js`, `./trazabilidad.js`
- `web/js/muestreo/build.js` → `../dom.js`, `../shared/state.js`, `../records.js`, `../store.js`, `../catalogos.js`, `./validacion.js`, `./especimenes.js`, `./evidencia.js`
- `web/js/muestreo/draft.js` → `../dom.js`, `../shared/state.js`, `./especimenes.js`, `../offline-db.js`
- `web/js/muestreo/especimenes.js` → `../dom.js`, `../shared/state.js`, `../shared/sync.js`, `./resumen.js`
- `web/js/muestreo/evidencia.js` → `../dom.js`, `../shared/state.js`, `../toast.js`, `./validacion.js`, `./draft.js`, `../offline-db.js`, `../store.js`
- `web/js/muestreo/reset.js` → `../dom.js`, `../shared/state.js`, `../catalogos.js`, `./especimenes.js`, `./resumen.js`
- `web/js/muestreo/resumen.js` → `../dom.js`, `../shared/state.js`, `../shared/ui.js`, `../store.js`, `./especimenes.js`, `./validacion.js`
- `web/js/muestreo/validacion.js` → `../dom.js`, `../shared/state.js`, `./especimenes.js`
- `web/js/operacion.js` → `./dom.js`
- `web/js/rupturas.js` → `./shared/state.js`, `./api.js`, `./dom.js`, `./shared/ui.js`, `./toast.js`
- `web/js/shared/state.js` → `../records.js`
- `web/js/shared/sync.js` → `../api.js`, `../dom.js`, `../catalogos.js`, `../muestreo.js`, `../inventario.js`, `../tablero.js`, `../operacion.js`, `./state.js`
- `web/js/shared/ui.js` → `../dom.js`
- `web/js/store.js` → `./offline-db.js`
- `web/js/tablero.js` → `./shared/state.js`, `./shared/sync.js`, `./api.js`, `./dom.js`, `./shared/ui.js`, `./store.js`, `./toast.js`
- `web/js/toast.js` → `./dom.js`
- `web/js/trazabilidad.js` → `./shared/state.js`, `./api.js`, `./dom.js`, `./toast.js`, `./auth.js`
