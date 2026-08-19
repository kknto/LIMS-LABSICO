<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->
# Arquitectura de archivos

Generado: 2026-08-19T17:26:00-05:00  
Regenerar con: `python tools/analyze_project.py --all --report`

---

## Estructura

Archivos rastreados: **102** | Líneas totales: **16313**

```text
├── AGENTS.md (118 lineas)
├── README.md (84 lineas)
├── app/
│   ├── __init__.py (1 lineas)
│   ├── api.py (28 lineas)
│   ├── database.py (29 lineas)
│   ├── main.py (52 lineas)
│   ├── migrations.py (142 lineas)
│   ├── models.py (803 lineas)
│   ├── routers/
│   │   ├── __init__.py (1 lineas)
│   │   ├── catalogs.py (233 lineas)
│   │   ├── deps.py (73 lineas)
│   │   ├── ensayes.py (83 lineas)
│   │   ├── imports.py (73 lineas)
│   │   ├── inventory.py (235 lineas)
│   │   ├── reports.py (180 lineas)
│   │   ├── samples.py (89 lineas)
│   │   ├── specimen.py (189 lineas)
│   │   └── sync.py (256 lineas)
│   ├── schemas/
│   │   ├── __init__.py (24 lineas)
│   │   ├── base.py (26 lineas)
│   │   ├── catalogos.py (107 lineas)
│   │   └── muestras.py (44 lineas)
│   └── services/
│       ├── __init__.py (144 lineas)
│       ├── base.py (170 lineas)
│       ├── catalogos.py (650 lineas)
│       ├── ensayes.py (191 lineas)
│       ├── equipos.py (52 lineas)
│       ├── importaciones.py (806 lineas)
│       ├── inventario.py (393 lineas)
│       ├── muestras.py (476 lineas)
│       ├── reportes.py (739 lineas)
│       └── seed.py (112 lineas)
├── package.json (11 lineas)
├── requirements.txt (9 lineas)
├── tests/
│   ├── conftest.py (24 lineas)
│   ├── test_ensayes.py (123 lineas)
│   ├── test_lims_flow.py (1033 lineas)
│   ├── test_remision_reuse.py (156 lineas)
│   ├── ui_add_specimen.spec.js (572 lineas)
│   ├── ui_cierre_muestra.spec.js (195 lineas)
│   ├── ui_ensayes.spec.js (266 lineas)
│   └── ui_muestreo.spec.js (207 lineas)
├── tools/
│   ├── __init__.py (0 lineas)
│   ├── analyze_project.py (213 lineas)
│   └── analyzers/
│       ├── __init__.py (0 lineas)
│       ├── base.py (112 lineas)
│       ├── deps.py (108 lineas)
│       ├── diff.py (57 lineas)
│       ├── frontend.py (88 lineas)
│       ├── lint.py (88 lineas)
│       ├── models.py (138 lineas)
│       ├── routes.py (92 lineas)
│       ├── services.py (68 lineas)
│       ├── structure.py (77 lineas)
│       ├── sync.py (77 lineas)
│       ├── tests.py (79 lineas)
│       └── todos.py (45 lineas)
└── web/
    ├── app.js (213 lineas)
    ├── index.html (792 lineas)
    ├── js/
    │   ├── api.js (17 lineas)
    │   ├── catalogos.js (703 lineas)
    │   ├── dom.js (29 lineas)
    │   ├── ensayes.js (250 lineas)
    │   ├── inventario.js (247 lineas)
    │   ├── migracion.js (130 lineas)
    │   ├── muestreo/
    │   │   ├── build.js (183 lineas)
    │   │   ├── draft.js (133 lineas)
    │   │   ├── especimenes.js (121 lineas)
    │   │   ├── evidencia.js (127 lineas)
    │   │   ├── reset.js (81 lineas)
    │   │   ├── resumen.js (179 lineas)
    │   │   └── validacion.js (94 lineas)
    │   ├── muestreo.js (7 lineas)
    │   ├── operacion.js (6 lineas)
    │   ├── records.js (3 lineas)
    │   ├── rupturas.js (222 lineas)
    │   ├── shared/
    │   │   ├── state.js (46 lineas)
    │   │   ├── sync.js (206 lineas)
    │   │   └── ui.js (32 lineas)
    │   ├── store.js (41 lineas)
    │   ├── tablero.js (62 lineas)
    │   ├── toast.js (25 lineas)
    │   └── trazabilidad.js (134 lineas)
    ├── manifest.json (9 lineas)
    ├── styles/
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
    ├── styles.css (16 lineas)
    └── sw.js (75 lineas)
```

### Distribución por extensión

| Extensión | Archivos |
|---|---|
| `py` | 49 |
| `js` | 30 |
| `css` | 17 |
| `json` | 2 |
| `md` | 2 |
| `html` | 1 |
| `txt` | 1 |
