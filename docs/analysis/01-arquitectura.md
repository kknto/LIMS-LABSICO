<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Arquitectura de archivos

Generado: 2026-09-09T12:35:34-05:00
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Estructura

Archivos rastreados: **119** | Líneas totales: **18773**

```text
├── AGENTS.md (125 lineas)
├── README.md (43 lineas)
├── app/
│   ├── __init__.py (1 lineas)
│   ├── api.py (66 lineas)
│   ├── database.py (37 lineas)
│   ├── main.py (89 lineas)
│   ├── migrations.py (194 lineas)
│   ├── models.py (900 lineas)
│   ├── routers/
│   │   ├── __init__.py (1 lineas)
│   │   ├── auth.py (84 lineas)
│   │   ├── catalogs.py (250 lineas)
│   │   ├── deps.py (97 lineas)
│   │   ├── ensayes.py (82 lineas)
│   │   ├── evidence.py (83 lineas)
│   │   ├── imports.py (73 lineas)
│   │   ├── inventory.py (235 lineas)
│   │   ├── reports.py (316 lineas)
│   │   ├── samples.py (89 lineas)
│   │   ├── specimen.py (251 lineas)
│   │   └── sync_v2.py (168 lineas)
│   ├── schemas/
│   │   ├── __init__.py (24 lineas)
│   │   ├── base.py (26 lineas)
│   │   ├── catalogos.py (107 lineas)
│   │   ├── muestras.py (44 lineas)
│   │   └── sync.py (19 lineas)
│   └── services/
│       ├── __init__.py (149 lineas)
│       ├── auth.py (95 lineas)
│       ├── base.py (179 lineas)
│       ├── catalogos.py (675 lineas)
│       ├── configuracion.py (55 lineas)
│       ├── ensayes.py (199 lineas)
│       ├── equipos.py (52 lineas)
│       ├── importaciones.py (806 lineas)
│       ├── inventario.py (393 lineas)
│       ├── muestras.py (482 lineas)
│       ├── reportes.py (747 lineas)
│       ├── seed.py (125 lineas)
│       └── storage.py (93 lineas)
├── package.json (11 lineas)
├── requirements.txt (12 lineas)
├── tests/
│   ├── conftest.py (26 lineas)
│   ├── test_auth_settings.py (154 lineas)
│   ├── test_ensayes.py (215 lineas)
│   ├── test_lims_flow.py (1031 lineas)
│   ├── test_pilot_compression.py (79 lineas)
│   ├── test_remision_reuse.py (160 lineas)
│   ├── ui_add_specimen.spec.js (577 lineas)
│   ├── ui_cierre_muestra.spec.js (201 lineas)
│   ├── ui_ensayes.spec.js (272 lineas)
│   ├── ui_helpers.js (27 lineas)
│   ├── ui_muestreo.spec.js (212 lineas)
│   └── ui_offline_pilot.spec.js (25 lineas)
├── tools/
│   ├── __init__.py (0 lineas)
│   ├── analyze_project.py (213 lineas)
│   ├── analyzers/
│   │   ├── __init__.py (0 lineas)
│   │   ├── base.py (112 lineas)
│   │   ├── deps.py (108 lineas)
│   │   ├── diff.py (57 lineas)
│   │   ├── frontend.py (88 lineas)
│   │   ├── lint.py (88 lineas)
│   │   ├── models.py (138 lineas)
│   │   ├── routes.py (92 lineas)
│   │   ├── services.py (68 lineas)
│   │   ├── structure.py (77 lineas)
│   │   ├── sync.py (77 lineas)
│   │   ├── tests.py (79 lineas)
│   │   └── todos.py (45 lineas)
│   ├── pilot_backup.py (87 lineas)
│   └── run_playwright_server.py (15 lineas)
└── web/
    ├── app.js (240 lineas)
    ├── index.html (914 lineas)
    ├── js/
    │   ├── admin.js (222 lineas)
    │   ├── api.js (48 lineas)
    │   ├── auth.js (216 lineas)
    │   ├── catalogos.js (704 lineas)
    │   ├── dom.js (29 lineas)
    │   ├── ensayes.js (301 lineas)
    │   ├── inventario.js (248 lineas)
    │   ├── migracion.js (130 lineas)
    │   ├── muestreo/
    │   │   ├── build.js (184 lineas)
    │   │   ├── draft.js (138 lineas)
    │   │   ├── especimenes.js (121 lineas)
    │   │   ├── evidencia.js (138 lineas)
    │   │   ├── reset.js (81 lineas)
    │   │   ├── resumen.js (179 lineas)
    │   │   └── validacion.js (94 lineas)
    │   ├── muestreo.js (7 lineas)
    │   ├── offline-db.js (59 lineas)
    │   ├── operacion.js (6 lineas)
    │   ├── records.js (3 lineas)
    │   ├── rupturas.js (222 lineas)
    │   ├── shared/
    │   │   ├── state.js (49 lineas)
    │   │   ├── sync.js (238 lineas)
    │   │   └── ui.js (32 lineas)
    │   ├── store.js (58 lineas)
    │   ├── tablero.js (62 lineas)
    │   ├── toast.js (25 lineas)
    │   └── trazabilidad.js (161 lineas)
    ├── manifest.json (12 lineas)
    ├── styles/
    │   ├── auth.css (109 lineas)
    │   ├── base.css (163 lineas)
    │   ├── ensayes.css (97 lineas)
    │   ├── forms.css (209 lineas)
    │   ├── inventario.css (89 lineas)
    │   ├── layout.css (193 lineas)
    │   ├── migracion.css (24 lineas)
    │   ├── muestreo/
    │   │   ├── draft.css (67 lineas)
    │   │   ├── evidence.css (94 lineas)
    │   │   ├── panels.css (215 lineas)
    │   │   ├── specimens.css (96 lineas)
    │   │   └── stepper.css (130 lineas)
    │   ├── operacion.css (86 lineas)
    │   ├── responsive.css (105 lineas)
    │   ├── rupturas.css (28 lineas)
    │   ├── tablero.css (39 lineas)
    │   └── trazabilidad.css (54 lineas)
    ├── styles.css (17 lineas)
    ├── sw.js (85 lineas)
    └── verify.html (152 lineas)
```

### Distribución por extensión

| Extensión | Archivos |
|---|---|
| `py` | 59 |
| `js` | 35 |
| `css` | 18 |
| `html` | 2 |
| `json` | 2 |
| `md` | 2 |
| `txt` | 1 |
