# GestiónLaboratorio — LIMS Concreto

PWA para muestreo de concreto, trazabilidad, curado, compresión, inventario, auditoría e informes verificables. La captura de campo conserva borradores, operaciones y evidencias en IndexedDB; el laboratorio completa recepción, ensaye, aprobación y emisión con conexión.

## Arranque local

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:LIMS_SEED_DEMO = "1"
uvicorn app.main:app --reload --port 8000
```

Abre `http://127.0.0.1:8000/`. SQLite usa `data/lims.db`; Alembic actualiza el esquema al arrancar. El usuario demostrativo solo se crea con `LIMS_SEED_DEMO=1`.

## Validación

```powershell
py -3 -m pytest -q
npm install
npm run test:ui
py -3 tools/analyze_project.py --all --report
```

Playwright inicia su propio servidor y una base aislada. `PLAYWRIGHT_PORT` y `PLAYWRIGHT_BASE_URL` permiten cambiar el puerto y la URL.

## Piloto web

El blueprint [render.yaml](render.yaml) prepara un servicio de pruebas con PostgreSQL y almacenamiento S3 privado. Antes de crearlo, revisa la [guía de despliegue y recuperación](docs/PILOTO_DESPLIEGUE.md). No se incluyen credenciales ni recursos externos.

Los PDF y las evidencias se guardan fuera de la base; esta conserva claves, hashes y versiones. Cada reemisión produce una versión histórica distinta. La verificación pública por QR informa si la versión sigue vigente, fue sustituida, necesita rectificación o fue anulada.

## Herramientas

```powershell
py -3 tools/analyze_project.py --summary
py -3 tools/analyze_project.py --diff
py -3 tools/analyze_project.py --routes --models --sync
py -3 tools/pilot_backup.py --help
```

La implementación y sus límites actuales están registrados en [docs/IMPLEMENTACION_PILOTO.md](docs/IMPLEMENTACION_PILOTO.md).
