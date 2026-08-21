const { test, expect } = require("@playwright/test");
const { loginAs } = require("./ui_helpers.js");

test.beforeEach(async ({ page }) => {
  await loginAs(page);
});

const DRAFT_KEY = "lims.muestreoDraft";

async function mockBootstrap(page, inventory = ["E-001", "E-010", "E-014", "E-056"].map((codigo) => ({ id: codigo, codigo, tipo_molde_codigo: "E-15x30", estado: "disponible", condicion: "bueno" }))) {
  await page.route("**/api/catalogs/bootstrap", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipos_molde: [{ id: "molde-15", codigo: "E-15x30", familia: "cilindro" }],
        ubicaciones: [],
        equipos: [],
        inventario_disponible: inventory,
        reglas_edad: [{ edad_dias: 7 }, { edad_dias: 14 }, { edad_dias: 28 }],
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
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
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
}

test("acordeon colapsa y expande las secciones de muestreo", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-accordion", { waitUntil: "networkidle" });

  const firstToggle = page.locator('#section-identidad .panel-toggle');
  await expect(firstToggle).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator("#section-identidad-body")).toBeVisible();

  await firstToggle.click();
  await expect(firstToggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator("#section-identidad-body")).toBeHidden();

  await firstToggle.click();
  await expect(firstToggle).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator("#section-identidad-body")).toBeVisible();
  expect(errors).toEqual([]);
});

test("stepper refleja progreso y navega por secciones", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-stepper", { waitUntil: "networkidle" });

  await expect(page.locator("#muestreoStepper .step")).toHaveCount(6);
  await expect(page.locator("#stepperProgress")).toHaveAttribute("style", /width:\s*\d+%/);

  await page.locator('#muestreoStepper .step[data-step="section-especimenes"]').click();
  await expect(page.locator('#muestreoStepper .step[data-step="section-especimenes"]')).toHaveClass(/is-current/);
  await expect(page.locator("#section-especimenes .panel-toggle")).toHaveAttribute("aria-expanded", "true");
  expect(errors).toEqual([]);
});

test("borrador se guarda en autosave y se restaura tras recargar", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-draft", { waitUntil: "networkidle" });

  await page.locator("#clienteSearch").fill("Cliente borrador");
  await page.locator("#obraSearch").fill("Obra borrador");
  await page.locator("#personalSearch").fill("Tecnico borrador");
  await page.locator('input[name="elemento"]').fill("Columna B-12");
  await page.waitForTimeout(900);

  const saved = await page.evaluate((key) => localStorage.getItem(key), DRAFT_KEY);
  expect(saved).not.toBeNull();
  const parsed = JSON.parse(saved);
  expect(parsed.fields.elemento).toBe("Columna B-12");

  await page.reload({ waitUntil: "networkidle" });
  await expect(page.locator("#draftBanner")).toBeVisible();
  await expect(page.locator("#draftBannerDate")).not.toBeEmpty();
  await expect(page.locator('input[name="elemento"]')).toHaveValue("Columna B-12");
  await expect(page.locator("#clienteSearch")).toHaveValue("Cliente borrador");
  expect(errors).toEqual([]);
});

test("cerrar muestra local limpia el borrador autoguardado", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-clear-draft", { waitUntil: "networkidle" });

  await page.locator("#clienteSearch").fill("Cliente cierre");
  await page.locator("#obraSearch").fill("Obra cierre");
  await page.locator("#personalSearch").fill("Tecnico cierre");
  await page.locator('input[name="elemento"]').fill("Viga V-1");
  await page.locator("#remisionSearch").fill("R-999");
  await page.waitForTimeout(900);
  expect(await page.evaluate((key) => localStorage.getItem(key), DRAFT_KEY)).not.toBeNull();

  await page.getByRole("button", { name: "Cerrar muestra local" }).click();
  await expect.poll(() => page.evaluate((key) => localStorage.getItem(key), DRAFT_KEY)).toBeNull();
  await expect(page.locator("#draftBanner")).toBeHidden();
  expect(errors).toEqual([]);
});

test("checklist de cierre se actualiza conforme se completa la captura", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-checklist", { waitUntil: "networkidle" });

  await expect(page.locator("#closeChecklist .check-item")).toHaveCount(8);

  await page.locator("#clienteSearch").fill("Cliente checklist");
  await page.locator("#obraSearch").fill("Obra checklist");
  await page.locator("#personalSearch").fill("Tecnico checklist");
  await page.locator("#remisionSearch").fill("R-100");
  await expect(page.locator('#closeChecklist .check-item[data-check="cliente"]')).toHaveClass(/ready/);
  await expect(page.locator('#closeChecklist .check-item[data-check="obra"]')).toHaveClass(/ready/);
  await expect(page.locator('#closeChecklist .check-item[data-check="remision"]')).toHaveClass(/ready/);

  await page.locator("#remisionSearch").fill("");
  await expect(page.locator('#closeChecklist .check-item[data-check="remision"]')).toHaveClass(/pending/);
  expect(errors).toEqual([]);
});

test("alerta de revenimiento advierte cuando el valor obtenido sale de tolerancia", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-revenimiento", { waitUntil: "networkidle" });

  await page.locator('input[name="revenimiento_nominal_cm"]').fill("12");
  await page.locator('input[name="revenimiento_tolerancia_cm"]').fill("2.5");
  await page.locator('input[name="revenimiento_obtenido_cm"]').fill("18");
  await expect(page.locator("#frescoAlert")).toBeVisible();
  await expect(page.locator("#frescoAlert")).toContainText("fuera de tolerancia");

  await page.locator('input[name="revenimiento_obtenido_cm"]').fill("13");
  await expect(page.locator("#frescoAlert")).toContainText("dentro de tolerancia");
  expect(errors).toEqual([]);
});

test("resumen de tiempos calcula duraciones al capturar la logistica", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=muestreo-tiempos", { waitUntil: "networkidle" });

  await expect(page.locator("#tiemposSummary")).toContainText("Registre los tiempos");

  await page.locator('input[name="salida_planta"]').fill("2026-08-19T08:00");
  await page.locator('input[name="llegada_obra"]').fill("2026-08-19T08:45");
  await expect(page.locator("#tiemposSummary")).toContainText("Traslado");
  await expect(page.locator("#tiemposSummary")).toContainText("45");

  await page.locator('input[name="inicio_descarga"]').fill("2026-08-19T09:00");
  await page.locator('input[name="fin_descarga"]').fill("2026-08-19T09:15");
  await expect(page.locator("#tiemposSummary")).toContainText("Descarga");
  await expect(page.locator("#tiemposSummary")).toContainText("15");
  expect(errors).toEqual([]);
});