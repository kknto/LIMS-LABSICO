const { test, expect } = require("@playwright/test");
const { loginAs } = require("./ui_helpers.js");

test.beforeEach(async ({ page }) => {
  await loginAs(page);
});

const DRAFT_KEY = "lims.muestreoDraft";

const INVENTORY = ["E-001", "E-010", "E-014", "E-056"].map((codigo) => ({
  id: codigo,
  codigo,
  tipo_molde_codigo: "E-15x30",
  estado: "disponible",
  condicion: "bueno",
}));

async function mockBootstrap(page, options = {}) {
  const clientes = options.clientes || [];
  const personal = options.personal || [];
  const remisiones = options.remisiones || [];
  let muestrasPosts = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().includes("/api/sync/batches")) {
      try {
        const body = JSON.parse(request.postData() || "{}");
        const ops = body.operations || [];
        if (ops.some((op) => op.entity === "muestras_campo")) muestrasPosts.push(body);
      } catch {
        // ignorar payloads no JSON
      }
    }
  });
  await page.route("**/api/catalogs/bootstrap", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipos_molde: [{ id: "molde-15", codigo: "E-15x30", familia: "cilindro" }],
        ubicaciones: [],
        equipos: [],
        inventario_disponible: INVENTORY,
        reglas_edad: [{ edad_dias: 7 }, { edad_dias: 14 }, { edad_dias: 28 }],
      }),
    });
  });
  await page.route("**/api/clientes?include_obras=true", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(clientes) });
  });
  await page.route("**/api/personal?rol=laboratorista_campo,tecnico_laboratorio", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(personal) });
  });
  await page.route("**/api/remisiones", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(remisiones) });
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
    const body = JSON.parse(route.request().postData() || "{}");
    const ops = body.operations || [];
    const muestras = ops.filter((op) => op.entity === "muestras_campo");
    const results = muestras.map((op) => ({
      op_id: op.op_id,
      entity: "muestras_campo",
      local_id: op.local_id,
      server_id: "sample-1",
      folio: "2026-08-M-1",
      codigo_muestra: "2026-08-0001",
      status: "synced",
    }));
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ results, conflicts: [], server_cursor: 1, id_map: {}, folios: {} }),
    });
  });
  return {
    muestrasPosts,
  };
}

async function fillTypedSample(page) {
  await page.locator("#clienteSearch").fill("Cliente cierre");
  await page.locator("#obraSearch").fill("Obra cierre");
  await page.locator("#personalSearch").fill("Tecnico cierre");
  await page.locator("#remisionSearch").fill("R-999");
  await page.locator('input[name="elemento"]').fill("Losa B-3");
}

test("cerrar muestra muestra confirmacion y reinicia el formulario conservando selecciones", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=cierre-reset", { waitUntil: "networkidle" });

  await fillTypedSample(page);
  await page.locator("#lastSampleConfirmation").isHidden().catch(() => {});

  await page.getByRole("button", { name: "Cerrar muestra local" }).click();

  await expect(page.locator("#toastHost .toast.success")).toContainText("Muestra guardada y sincronizada");
  await expect(page.locator("#lastSampleConfirmation")).toBeVisible();
  await expect(page.locator("#lastSampleFolio")).toContainText("2026-08-M-1");

  await expect(page.locator('input[name="elemento"]')).toHaveValue("");
  await expect(page.locator("#specimens .specimen-row")).toHaveCount(4);
  await expect(page.locator("#clienteSearch")).toHaveValue("Cliente cierre");
  await expect(page.locator("#obraSearch")).toHaveValue("Obra cierre");
  await expect(page.locator("#personalSearch")).toHaveValue("Tecnico cierre");
  await expect(page.locator("#remisionSearch")).toHaveValue("R-999");

  await expect.poll(() => page.evaluate((key) => localStorage.getItem(key), DRAFT_KEY)).toBeNull();
  expect(errors).toEqual([]);
});

test("remision repetida se reutiliza sin crear duplicado", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  const { muestrasPosts } = await mockBootstrap(page, {
    clientes: [{ id: "cli-1", razon_social: "Cliente Reuse", codigo: "C1", obras: [{ id: "obra-1", nombre: "Obra Reuse", cliente_id: "cli-1" }] }],
    personal: [{ id: "per-1", nombre: "Tecnico Reuse", rol: "laboratorista_campo" }],
    remisiones: [
      {
        id: "rem-1",
        numero_remision: "R-999",
        folio_interno: "RE-001",
        cliente_id: "cli-1",
        obra_id: "obra-1",
        concretera: "Cemex",
        camion: "C-7",
        volumen_m3: 7,
        fecha_colado: "2026-08-19T10:00:00-05:00",
        estado: "abierta",
        is_active: true,
      },
    ],
  });
  await page.goto("http://127.0.0.1:8001/?e2e=cierre-reuse", { waitUntil: "networkidle" });

  await page.locator("#clienteSelect").selectOption("cli-1");
  await page.locator("#obraSelect").selectOption("obra-1");
  await page.locator("#personalSelect").selectOption("per-1");
  await page.locator("#remisionSearch").fill("R-999");
  await page.locator('input[name="fecha_muestreo"]').fill("2026-08-19T10:00");
  await page.locator('input[name="elemento"]').fill("Columna C-1");

  await page.getByRole("button", { name: "Cerrar muestra local" }).click();

  await expect(page.locator("#toastHost .toast.success")).toContainText("Remision existente reutilizada");
  await expect(page.locator("#toastHost .toast.success")).toContainText("Muestra guardada");

  const post = muestrasPosts.find((body) => (body.operations || []).some((op) => op.entity === "muestras_campo"));
  expect(post).toBeTruthy();
  const sampleOp = post.operations.find((op) => op.entity === "muestras_campo");
  expect(sampleOp.data.remision_id).toBe("rem-1");
  expect(sampleOp.data.remision.id).toBe("rem-1");
  const remisionOps = post.operations.filter((op) => op.entity === "remisiones");
  expect(remisionOps).toHaveLength(0);
  expect(errors).toEqual([]);
});

test("doble submit en cerrar muestra no duplica el envio", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  const { muestrasPosts } = await mockBootstrap(page);
  await page.goto("http://127.0.0.1:8001/?e2e=cierre-doble", { waitUntil: "networkidle" });

  await fillTypedSample(page);
  await page.evaluate(() => {
    const form = document.getElementById("sampleForm");
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  });

  await expect(page.locator("#toastHost .toast.success")).toContainText("Muestra guardada");
  await expect.poll(() => muestrasPosts.filter((body) => (body.operations || []).some((op) => op.entity === "muestras_campo")).length).toBe(1);
  const submitBtn = page.locator('#sampleForm button[type="submit"]');
  await expect.poll(() => submitBtn.evaluate((el) => el.textContent.trim())).toBe("Cerrar muestra local");
  await expect(submitBtn).toBeEnabled();
  expect(errors).toEqual([]);
});