const { test, expect } = require("@playwright/test");
const { loginAs } = require("./ui_helpers.js");

test.beforeEach(async ({ page }) => {
  await loginAs(page);
});

function makeSpecimen(numero, overrides = {}) {
  return {
    id: `spec-${numero}`,
    numero_consecutivo: numero,
    codigo_especimen: `2026-M-000001-01-C0${numero}`,
    codigo_fisico: `CF-0${numero}`,
    estado: "listo_ruptura",
    edad_programada_dias: numero === 3 || numero === 4 ? 28 : numero * 7,
    tipo_molde_codigo: "E-15x30",
    molde_fisico_codigo: `E-15x30 ${numero}01`,
    fecha_ruptura_programada: "2026-08-26T12:00:00-05:00",
    fecha_ruptura_limite: "2026-08-29T12:00:00-05:00",
    resultado: overrides.resultado || null,
  };
}

function makeReport({ folio = "2026-INF-000001", id = "report-1", ensayados = 0, aprobados = 0 } = {}) {
  const specimens = [1, 2, 3, 4].map((numero) => makeSpecimen(numero));
  if (ensayados > 0) {
    specimens[0].resultado = {
      id: "res-1",
      estado: aprobados > 0 ? "aprobado" : "capturado",
      fecha_ensaye: "2026-08-26T10:30:00-05:00",
      masa_kg: 12.345,
      carga_maxima_kgf: 45000,
      resistencia_kg_cm2: 254.7,
      edad_real_dias: 28.1,
      tipo_falla: "Cono",
      observaciones: "",
      firmado_at: null,
    };
  }
  return {
    id,
    folio,
    estado: "borrador",
    verify_url: null,
    file_url: null,
    fecha_colado: "2026-07-29T09:00:00-05:00",
    fc_diseno_kg_cm2: 250,
    edad_maxima_dias: 28,
    tipo_molde_codigo: "E-15x30",
    created_at: "2026-08-19T12:00:00-05:00",
    avance: { total: 4, ensayados, aprobados },
    muestra: { id: "muestra-1", folio: "2026-M-000001", codigo_muestra: "2026-M-000001", elemento: "Losa nivel 1", fecha_muestreo: "2026-07-29T09:00:00-05:00" },
    cliente: { id: "cliente-1", razon_social: "Cliente QA" },
    obra: { id: "obra-1", nombre: "Obra QA" },
    remision: { id: "remision-1", folio_interno: "REM-1", numero_remision: "REM-QA-1" },
    especimenes: specimens,
  };
}

function makeMuestra() {
  return {
    id: "muestra-2",
    folio: "2026-M-000002",
    codigo_muestra: "2026-M-000002",
    cliente: "Cliente QA",
    obra: "Obra QA",
    elemento: "Columna C-1",
    fecha_muestreo: "2026-08-01T09:00:00-05:00",
    especimenes: [],
  };
}

async function mockApp(page, { reports = [makeReport()], muestras = [] } = {}) {
  await page.route("**/api/catalogs/bootstrap", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipos_molde: [{ id: "molde-15", codigo: "E-15x30", familia: "cilindro" }],
        ubicaciones: [],
        equipos: [],
        inventario_disponible: [],
        reglas_edad: [],
      }),
    });
  });
  await page.route("**/api/clientes?include_obras=true", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/personal?rol=laboratorista_campo,tecnico_laboratorio", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/remisiones", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/muestras", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(muestras) });
  });
  await page.route("**/api/alertas", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route(/\/api\/inventario$/, async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/inventario/alertas", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/sync/batches", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ results: [], conflicts: [], server_cursor: 1, id_map: {}, folios: {} }),
    });
  });
  await page.route(/\/api\/ensayes\/reportes\/[a-z0-9-]+$/, async (route) => {
    const report = reports[0];
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(report) });
  });
  await page.route("**/api/ensayes/reportes", async (route) => {
    if (route.request().method() === "POST") {
      if (!reports.length) reports.push(makeReport());
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(reports[0]) });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(reports) });
  });
  await page.route("**/api/ensayes/muestras-sin-reporte", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(muestras) });
  });
  await page.route(/\/api\/especimenes\/[^/]+\/ensaye$/, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    const report = reports[0];
    const body = JSON.parse(route.request().postData() || "{}");
    report.especimenes[0].resultado = {
      id: "res-1",
      estado: "capturado",
      fecha_ensaye: body.fecha_ensaye || "2026-08-26T10:30:00-05:00",
      masa_kg: Number(body.masa_kg),
      carga_maxima_kgf: Number(body.carga_maxima_kgf),
      resistencia_kg_cm2: 254.7,
      edad_real_dias: 28.1,
      tipo_falla: body.tipo_falla,
      observaciones: body.observaciones || "",
      firmado_at: null,
    };
    report.avance.ensayados = 1;
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ id: "res-1", estado: "capturado", resistencia_kg_cm2: 254.7, edad_real_dias: 28.1 }) });
  });
  await page.route(/\/api\/informes\/[^/]+\/emitir$/, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    const report = reports[0];
    report.estado = "emitido";
    report.file_url = `/api/ensayes/reportes/${report.id}/archivo`;
    report.verify_url = "/api/public/verify/token";
    report.public_url = "/v/token";
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ id: report.id, folio: report.folio, estado: "emitido", pdf_sha256: "abc", verify_url: "/api/public/verify/token" }) });
  });
}

async function openEnsayeTab(page) {
  await page.getByRole("button", { name: "Ensayes", exact: true }).click();
  await expect(page.locator("#tab-ensayes")).toBeVisible();
}

test("lista reportes de ensaye al abrir la pestania", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockApp(page);
  await page.goto("http://127.0.0.1:8001/?e2e=ensayes-list", { waitUntil: "networkidle" });

  await openEnsayeTab(page);
  await expect(page.locator("#ensayesList .ensaye-card")).toHaveCount(1);
  await expect(page.locator("#ensayesList")).toContainText("2026-INF-000001");
  await expect(page.locator("#ensayesList")).toContainText("Cliente QA");
  await expect(page.locator("#ensayesList")).toContainText("0/4 ensayados");
  expect(errors).toEqual([]);
});

test("ver detalle muestra encabezado y especimenes", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockApp(page);
  await page.goto("http://127.0.0.1:8001/?e2e=ensayes-detail", { waitUntil: "networkidle" });

  await openEnsayeTab(page);
  await page.getByRole("button", { name: "Ver detalle" }).click();
  await expect(page.locator("#ensayeDetail")).toBeVisible();
  await expect(page.locator("#ensayeDetail")).toContainText("2026-INF-000001");
  await expect(page.locator("#ensayeDetail")).toContainText("f'c (kg/cm2)");
  await expect(page.locator("#ensayeDetail")).toContainText("Edad max (dias)");
  await expect(page.locator("#ensayeSpecimensTable tr")).toHaveCount(4);
  await expect(page.getByRole("button", { name: /Emitir informe/ })).toBeVisible();
  expect(errors).toEqual([]);
});

test("capturar ruptura guarda masa, carga y falla del especimen", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockApp(page);
  await page.goto("http://127.0.0.1:8001/?e2e=ensayes-ruptura", { waitUntil: "networkidle" });

  await openEnsayeTab(page);
  await page.getByRole("button", { name: "Ver detalle" }).click();
  await page.locator("#ensayeSpecimensTable button[data-ensayar]").first().click();

  await expect(page.locator("#ensayeCapture")).toBeVisible();
  await expect(page.locator("#ensayeCapture")).toContainText("2026-M-000001-01-C01");
  await page.locator("#ensayeMasa").fill("12.5");
  await page.locator("#ensayeCarga").fill("45000");
  await page.locator("#ensayeFalla").selectOption({ label: "Cono" });
  await page.getByRole("button", { name: "Guardar resultado" }).click();

  await expect(page.locator("#ensayeCapture")).toBeHidden();
  await expect(page.locator("#ensayeSpecimensTable")).toContainText("12.5");
  await expect(page.locator("#ensayeSpecimensTable")).toContainText("Cono");
  await expect(page.locator("#ensayesList")).toContainText("1/4 ensayados");
  expect(errors).toEqual([]);
});

test("crear reporte desde muestras sin reporte", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockApp(page, { reports: [], muestras: [makeMuestra()] });
  await page.goto("http://127.0.0.1:8001/?e2e=ensayes-create", { waitUntil: "networkidle" });

  await openEnsayeTab(page);
  await expect(page.locator("#ensayesList")).toContainText("Sin reportes");
  await page.getByRole("button", { name: "Nuevo reporte" }).click();

  await expect(page.locator("#newEnsayeReportDialog")).toBeVisible();
  await expect(page.locator("#ensayeSampleSelect option")).toHaveCount(1);
  await page.locator("#ensayeSampleSelect").selectOption("muestra-2");
  await page.getByRole("button", { name: "Crear reporte" }).click();

  await expect(page.locator("#ensayesList .ensaye-card")).toHaveCount(1);
  await expect(page.locator("#ensayeDetail")).toBeVisible();
  await expect(page.locator("#ensayeDetail")).toContainText("2026-INF-000001");
  expect(errors).toEqual([]);
});

test("emitir reporte genera QR y cambia estado a emitido", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockApp(page, { reports: [makeReport({ ensayados: 1, aprobados: 1 })] });
  await page.goto("http://127.0.0.1:8001/?e2e=ensayes-emitir", { waitUntil: "networkidle" });

  await openEnsayeTab(page);
  await page.getByRole("button", { name: "Ver detalle" }).click();
  await page.getByRole("button", { name: /Emitir informe/ }).click();

  await expect(page.locator("#ensayesList")).toContainText("emitido");
  await expect(page.locator("#emitEnsayeReportBtn")).toBeEnabled();
  await expect(page.getByRole("link", { name: "Ver informe" })).toHaveAttribute("href", "/api/ensayes/reportes/report-1/archivo");
  await expect(page.getByRole("link", { name: "Ver QR publico" })).toHaveAttribute("href", "/v/token");
  expect(errors).toEqual([]);
});
