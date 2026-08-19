# GestionLaboratorio - LIMS Concreto

MVP ejecutable para digitalizar muestreo de concreto fresco, trazabilidad de especimenes, curado, ruptura, auditoria, captura offline-first PWA y verificacion de informes por QR/token.

## Arranque local

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Luego abre `http://127.0.0.1:8000/`.

Por defecto usa SQLite en `data/lims.db`. Para PostgreSQL:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://user:pass@localhost:5432/lims"
```

## Despliegue en Render

El repo incluye `render.yaml` (blueprint) que crea el servicio web + base PostgreSQL gratis.

1. En [render.com](https://render.com) → **New** → **Blueprint**.
2. Conecta el repositorio `kknto/LIMS-LABSICO` (los blueprints se aplican automáticamente).
3. Pulsa **Apply**. Render crea:
   - `lims-labsico-db` (PostgreSQL free) y expone `DATABASE_URL` automáticamente.
   - `lims-labsico` (web Python free): `pip install -r requirements.txt` + `uvicorn app.main:app`.

Al primer arranque el app crea las tablas (`create_all`) y siembra catálogos/admin (`seed_catalogs`). No requiere migraciones manuales; `PUBLIC_BASE_URL` se resuelve solo desde `RENDER_EXTERNAL_URL` (QR de verificación).

Nota: `data/reports/` es efímero en Render (los PDFs se regeneran al re-emitir un informe). El seed crea el usuario `admin@lims.local`.

## Pruebas

```powershell
py -3 -m pytest tests/ -q      # tests backend
npm install
npm run test:ui                # tests UI (Playwright, requiere server en :8001)
```

Para correr la UI contra un server separado:

```powershell
py -3 -m uvicorn app.main:app --port 8001
npm run test:ui
```

## Análisis del proyecto

```powershell
py -3 tools/analyze_project.py --summary   # estado global
py -3 tools/analyze_project.py --diff      # cambios desde el último análisis
py -3 tools/analyze_project.py --all --report   # regenera docs/analysis/
```

## Estructura del código

```
app/
  main.py            # FastAPI app, lifespan (migraciones + seed), rutas /v/* QR, static
  models.py          # Entidades + enums + índices, marcadores de sección por dominio
  schemas/           # Contratos Pydantic por dominio (no conectados aún a routers)
  services/          # Lógica de negocio por dominio
  routers/           # Endpoints por dominio (catalogs, samples, inventory, specimen, reports, imports, sync)
  api.py             # Agregador: APIRouter(prefix="/api") + /health
web/
  index.html         # SPA, tabs: muestreo, inventario, tablero, trazabilidad, rupturas, migración
  app.js             # Orquestador: solo setupTabs, activateTab, bindOperationUi, init
  js/                # Un módulo por dominio (muestreo, catalogos, inventario, tablero, ...)
  js/shared/         # state (objeto de estado), ui (helpers), sync (orquestadores transversales)
  sw.js              # Service Worker (cache app-shell)
tests/
  test_lims_flow.py  # flujos backend con TestClient
  ui_add_specimen.spec.js   # suite Playwright (15 tests)
```

## Alcance implementado

- Modelo 3FN con clientes, obras, personal, muestras, mezcla, tiempos, especimenes, equipos, ubicaciones, movimientos, resultados, evidencias, informes, alertas, auditoria y operaciones sync.
- API REST para catalogos, muestras, sync offline idempotente, recepcion, movimientos, ruptura, aprobacion, rectificacion, informes y verificacion publica.
- Reglas de calidad para fechas de ruptura, revenimiento, tiempos, calibracion vencida, vencimiento de especimenes e inmutabilidad de resultados aprobados.
- PWA offline-first con captura de muestra, evidencia/firma referencial, cola local, reintento manual y service worker.
- Inventario de moldes fisicos reutilizables con asignacion por especimen, estados operativos, historial de movimientos, liberacion y conflictos de sync si un cilindro ya esta ocupado.

## Endpoints de inventario

```text
GET    /api/inventario?categoria=&estado=&tipo_molde_codigo=
POST   /api/inventario
PATCH  /api/inventario/{id}
POST   /api/inventario/{id}/movimientos
POST   /api/especimenes/{id}/liberar-molde
```

Cada especimen sincronizado puede incluir `inventario_item_codigo`, por ejemplo `E-15x30 001`. Si el molde no existe, esta duplicado en la misma muestra, esta en mantenimiento/baja o ya tiene una asignacion activa, `/api/sync/batches` devuelve `conflicto_inventario`.
