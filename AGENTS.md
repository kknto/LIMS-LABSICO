# AGENTS.md — GestionLaboratorio LIMS Concreto

Mapa de contexto para agentes de IA y desarrolladores. Léelo antes de tocar código y usa la
herramienta de análisis para orientarte (`python tools/analyze_project.py --help`).

## Qué es el proyecto

LIMS para laboratorio de concreto (MVP): digitaliza la hoja de campo, trazabilidad de
especímenes, curado, ruptura, inventario de moldes, auditoría y verificación de informes por
QR/token. Arquitectura **offline-first PWA** con cola de sincronización idempotente.

## Stack

| Capa | Tecnología |
|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2.0 (declarativo), Pydantic |
| DB | SQLite por defecto (`data/lims.db`), PostgreSQL vía `DATABASE_URL` |
| Frontend | Vanilla JS (ES modules nativos), PWA + Service Worker, sin bundler |
| Tests | pytest (backend) + Playwright (UI, `npm run test:ui`) |
| QR | `segno` (SVG) |

## Comandos

```powershell
py -3 -m venv .venv                      # setup inicial
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000   # arranca en http://127.0.0.1:8000/
pytest                                      # tests backend
npm install
npm run test:ui                             # test Playwright
python tools/analyze_project.py --all --report   # análisis completo del proyecto
```

## Cómo re-analizar este proyecto (rápido)

1. `python tools/analyze_project.py --summary` — estado global en una pasada.
2. `python tools/analyze_project.py --diff` — qué cambió desde el último análisis.
3. `python tools/analyze_project.py --routes --models --sync` — foco en capas concretas.
4. `python tools/analyze_project.py --all --report` — regenera `docs/analysis/`.

El índice cacheado `.analysis/index.json` permite análisis incrementales (solo re-escanea
archivos cuyo hash cambió).

## Estructura del código (después del refactor)

```
app/
  main.py            # FastAPI app, lifespan (migraciones + seed), rutas /v/* QR, static
  database.py        # engine, SessionLocal, Base, get_db
  migrations.py      # ALTERs idempotentes específicos de SQLite (legacy)
  models.py          # Entidades + enums + índices, con marcadores de sección por dominio
  schemas/           # Contratos Pydantic por dominio (base, catalogos, muestras)
  services/          # Lógica de negocio por dominio (base, catalogos, muestras, sync...)
  routers/           # Endpoints por dominio (deps, catalogs, samples, inventory, specimen, reports, imports, sync)
  api.py             # Agregador: define APIRouter(prefix="/api"), incluye los routers + /health
web/
  index.html         # SPA, tabs: muestreo, inventario, tablero, trazabilidad, rupturas, ensayes, migración, admin
  app.js             # Orquestador: solo setupTabs, activateTab, bindOperationUi, init
  js/                # Un módulo por dominio (muestreo, catalogos, inventario, tablero, trazabilidad, rupturas, ensayes, migracion, operacion, api, auth, admin, dom, records, store, toast)
  js/muestreo/       # Submódulos de muestreo (especimenes, validacion, resumen, evidencia, build, draft, reset); muestreo.js es barrel
  js/shared/         # state (objeto de estado), ui (helpers), sync (renderQueue, syncPending, refreshServerData, printSampleLabels, setNetworkStatus, updateInventoryNotice)
  sw.js              # Service Worker (cache app-shell; ASSETS incluye js/shared/*, js/muestreo/* y js/ensayes.js)
tests/
  test_lims_flow.py  # flujos backend con TestClient
  test_ensayes.py    # módulo Ensayes (reportes, ruptura, emisión)
  test_remision_reuse.py  # reutilización de remisiones en sync y 409 con existing_id
  ui_add_specimen.spec.js
  ui_muestreo.spec.js
  ui_ensayes.spec.js
  ui_cierre_muestra.spec.js  # cierre de muestra: toast, reset y remisión reutilizada
docs/analysis/       # reportes generados (NO editar a mano)
```

## Convenciones

- **IDs**: `uuid` (str) como PK; folios legibles (`folio`, `codigo_muestra`, `qr_token`) son
  únicos pero NO son PK.
- **Baja lógica**: catálogos usan `is_active`; nunca borrado físico.
- **Auditoría**: toda mutación sensible registra `AuditLog` (`create_audit`).
- **Auth**: login Bearer con token opaco (`UserSession`, solo sha256 en BD, TTL 30 días);
  hash PBKDF2 en `Personal`. Todas las mutaciones y `/api/sync/*` exigen `actor`; los headers
  dev `X-Role/X-User-Email` solo se aceptan con `LIMS_DEV_AUTH_HEADERS=1`. Las lecturas GET
  (bootstrap, listas) siguen públicas a propósito: preservan el flujo offline/PWA; si se
  endurecen, primero hay que resolver el arranque sin sesión. El frontend guarda la sesión en
  `localStorage["lims.session"]`, inyecta Bearer en `fetchJson`/`authHeaders` y ante red caída
  arranca con la sesión cacheada (`requireAuth` en `js/auth.js`).
- **Sync offline**: entidades sincronizables llevan `origen_dispositivo_id` +
  `client_local_id` (UNIQUE compuesto) y `sync_version` (optimistic locking). La idempotencia
  vive en `SyncOperation` (device_id + op_id UNIQUE). Conflicto de moldes -> `conflicto_inventario`.
  Remisiones duplicadas (mismo número + obra + concretera + fecha) se reutilizan: el backend
  responde 409 con `detail.existing_id` y `sync` lo traduce a resultado `status: "reused"`
  (no es conflicto). El frontend reutiliza remisiones existentes con `findRemisionDuplicate`.
- **Feedback de cierre**: al cerrar muestra `app.js` bloquea doble envío (`isSubmittingSample`),
  muestra toast + banner `#lastSampleConfirmation` y reinicia el formulario conservando
  cliente/obra/remisión/laboratorista (`resetMuestreoForm` en `js/muestreo/reset.js`).
  `syncPending` devuelve `{synced, failed, conflicts}` para resumir el resultado.
- **Zonas horarias**: `LOCAL_TZ = America/Cancun`; fechas sin tz se asumen locales.
- **Inmutabilidad**: resultados aprobados no se editan; se anulan/rectifican con auditoría.
- **Respuestas API**: hoy usan dicts; migrar a Pydantic en `app/schemas/` conforme se toque.
- **Sin comentarios salvo que se pidan**: código autoexplicativo + docstrings de dominio.
- **Cadenas en español** (mensajes de error/detalle incluyen tildes cuando aplica).

## Endpoints principales

- `POST /api/sync/batches` — sincronización idempotente (clientes, obras, personal,
  remisiones, muestras_campo). Retorna `results`, `conflicts`, `id_map`, `folios`.
- `/api/catalogs/bootstrap` — catálogos + inventario disponible + reglas de edad.
- `/api/ensayes/*` — módulo Ensayes: `reportes` (lista/detalle/crear por muestra,
  folio `INF-*` idempotente), `muestras-sin-reporte`, `reportes/{id}/archivo`
  (descarga del informe emitido; el detalle expone `file_url` y `verify_url` QR).
  La captura de ruptura reusa
  `POST /api/especimenes/{id}/ensaye` y la emisión `POST /api/informes/{id}/emitir`
  (re-emitir siempre regenera el archivo).
  El informe emitido es un **PDF** (reportlab) horizontal generado por
  `emit_report_file` en `app/services/reportes.py`, con identidad del laboratorio
  (`LAB_*` en el mismo módulo, env `LAB_NOMBRE/LAB_EMISOR/...`), secciones de
  identificación, suministro y resultados por espécimen (% vs f'c), observaciones,
  firmas y **QR de verificación embebido** (segno → PNG) que apunta al
  `verify_url` público. El botón "Emitir reporte" está siempre habilitado para
  permitir re-emitir.
  El `ResultadoEnsaye` guarda `masa_kg` y el `Informe` el header del reporte
  (`fecha_colado`, `fc_diseno_kg_cm2`, `edad_maxima_dias`, `tipo_molde_codigo`).
- `/api/inventario*`, `/api/muestras*`, `/api/importaciones/csv*`, `/api/reportes/rupturas-diarias`,
  `/api/public/verify/...` — dominios funcionales.
