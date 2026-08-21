const { test, expect } = require("@playwright/test");
const { loginAs } = require("./ui_helpers.js");

test.beforeEach(async ({ page }) => {
  await loginAs(page);
});

test("boton agregar especimen agrega una fila visible", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.route("**/api/catalogs/bootstrap", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipos_molde: [{ id: "molde-15", codigo: "E-15x30", familia: "cilindro" }],
        ubicaciones: [],
        equipos: [],
        inventario_disponible: ["E-001", "E-010", "E-014", "E-056"].map((codigo) => ({ id: codigo, codigo, tipo_molde_codigo: "E-15x30", estado: "disponible", condicion: "bueno" })),
        reglas_edad: [],
      }),
    });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=add-specimen", { waitUntil: "networkidle" });
  await expect(page.locator('[name="inventario_item_codigo"]').first()).toContainText("E-001");
  await expect(page.locator('[name="inventario_item_codigo"]').first()).toContainText("E-010");
  await expect(page.locator('[name="inventario_item_codigo"]').first()).toContainText("E-014");
  await expect(page.locator('[name="inventario_item_codigo"]').first()).toContainText("E-056");
  const before = await page.locator(".specimen-row").count();
  await page.locator("#addSpecimenBtn").click();
  await expect(page.locator(".specimen-row")).toHaveCount(before + 1);
  expect(errors).toEqual([]);
});

test("init no se rompe si una muestra viene sin especimenes", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.route("**/api/muestras", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([{ folio: "M-PARCIAL", cliente: "Cliente parcial", obra: "Obra parcial", estado: "sincronizada" }]),
    });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=partial-sample", { waitUntil: "networkidle" });
  const before = await page.locator(".specimen-row").count();
  await page.locator("#addSpecimenBtn").click();
  await expect(page.locator(".specimen-row")).toHaveCount(before + 1);
  expect(errors).toEqual([]);
});

test("pestanas conservan datos y permiten crear inventario", async ({ page }) => {
  const code = `UI-MOCK-${Date.now()}`;
  const inventory = [];
  await page.route(/\/api\/inventario$/, async (route) => {
    if (route.request().method() === "POST") {
      const body = route.request().postDataJSON();
      const item = {
        id: "mock-item-id",
        codigo: body.codigo,
        categoria: body.categoria,
        estado: body.estado,
        condicion: body.condicion,
        tipo_molde_codigo: body.tipo_molde_codigo,
        ubicacion_codigo: body.ubicacion_codigo,
        requiere_calibracion: body.requiere_calibracion,
        fecha_vencimiento_calibracion: body.fecha_vencimiento_calibracion,
        calibration_status: "vigente",
        disponible_uso: true,
        is_active: true,
      };
      inventory.unshift(item);
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(item) });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(inventory) });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=inventory-tabs", { waitUntil: "networkidle" });
  await page.locator("#clienteSearch").fill("Cliente pestanas");
  await page.getByRole("button", { name: "Inventario" }).click();
  await expect(page.locator("#tab-inventario")).toBeVisible();

  await page.locator("#inventoryForm [name='codigo']").fill(code);
  await page.locator("#inventoryForm [name='categoria']").selectOption("equipo_auxiliar");
  await page.locator("#inventoryForm [name='estado']").selectOption("disponible");
  await page.locator("#inventoryForm [name='condicion']").selectOption("bueno");
  await page.locator("#inventoryForm [name='requiere_calibracion']").check();
  await page.locator("#inventoryForm [name='fecha_vencimiento_calibracion']").fill("2027-08-18");
  await page.getByRole("button", { name: "Guardar inventario" }).click();
  await expect(page.locator("#inventoryTable")).toContainText(code);

  await page.locator("#inventorySearch").fill(code);
  await expect(page.locator("#inventoryTable tr")).toHaveCount(1);
  await page.getByRole("button", { name: "Tablero" }).click();
  await expect(page.locator("#tab-dashboard")).toBeVisible();
  await page.getByRole("button", { name: "Trazabilidad" }).click();
  await expect(page.locator("#tab-trazabilidad")).toBeVisible();
  await page.getByRole("button", { name: "Rupturas" }).click();
  await expect(page.locator("#tab-rupturas")).toBeVisible();
  await page.getByRole("button", { name: "Migracion" }).click();
  await expect(page.locator("#tab-migracion")).toBeVisible();
  await page.getByRole("button", { name: "Muestreo" }).click();
  await expect(page.locator("#clienteSearch")).toHaveValue("Cliente pestanas");
});

test("muestreo permite crear cliente y obra desde selectores", async ({ page }) => {
  let clients = [];
  await page.route(/\/api\/clientes\?include_obras=true$/, async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(clients) });
  });
  await page.route("**/api/sync/batches", async (route) => {
    const body = route.request().postDataJSON();
    const results = [];
    const idMap = {};
    for (const op of body.operations || []) {
      if (op.entity === "clientes") {
        const id = "server-client-1";
        clients = [{ id, ...op.data, local_id: undefined, is_active: true, obras: [] }];
        idMap[op.local_id] = id;
        results.push({ op_id: op.op_id, entity: op.entity, local_id: op.local_id, server_id: id, status: "synced" });
      }
      if (op.entity === "obras") {
        const id = "server-obra-1";
        clients[0].obras = [{ id, cliente_id: clients[0].id, ...op.data, local_id: undefined, is_active: true }];
        idMap[op.local_id] = id;
        results.push({ op_id: op.op_id, entity: op.entity, local_id: op.local_id, server_id: id, status: "synced" });
      }
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ processed: true, server_cursor: "cursor-ui", id_map: idMap, folios: {}, conflicts: [], results, server_changes: [] }) });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=clientes-obras", { waitUntil: "networkidle" });
  await page.locator("#clienteSearch").fill("Cliente UI Catalogo");
  await page.locator("#newClienteBtn").click();
  await expect(page.locator("#clienteDialog")).toBeVisible();
  await page.getByRole("button", { name: "Guardar cliente" }).click();
  await expect(page.locator("#clienteSelect")).toContainText("Cliente UI Catalogo");

  await page.locator("#obraSearch").fill("Obra UI Catalogo");
  await page.locator("#newObraBtn").click();
  await expect(page.locator("#obraDialog")).toBeVisible();
  await page.getByRole("button", { name: "Guardar obra" }).click();
  await expect(page.locator("#obraSelect")).toContainText("Obra UI Catalogo");
});

test("validacion de obra usa aviso interno y no alerta nativa", async ({ page }) => {
  page.on("dialog", async (dialog) => {
    throw new Error(`Dialogo nativo inesperado: ${dialog.message()}`);
  });
  await page.goto("http://127.0.0.1:8001/?e2e=toast-validation", { waitUntil: "networkidle" });
  await page.locator("#newObraBtn").click();
  await expect(page.locator("#toastHost .toast")).toContainText("Seleccione o cree un cliente antes de registrar la obra.");
  await expect(page.locator("#obraDialog")).not.toBeVisible();
});

test("telefono de cliente filtra letras en captura", async ({ page }) => {
  await page.goto("http://127.0.0.1:8001/?e2e=phone-validation", { waitUntil: "networkidle" });
  await page.locator("#clienteSearch").fill("Cliente Telefono UI");
  await page.locator("#newClienteBtn").click();
  const phone = page.locator("#clienteForm [name='contacto_telefono']");
  await phone.fill("998CASAS");
  await expect(phone).toHaveValue("998");
  await phone.fill("+52 (998) 123-4567 EXT");
  await expect(phone).toHaveValue("+52 (998) 123-4567 ");
});

test("muestreo permite crear empleado y usarlo como laboratorista", async ({ page }) => {
  let personal = [];
  await page.route("**/api/personal?rol=laboratorista_campo,tecnico_laboratorio", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(personal) });
  });
  await page.route("**/api/sync/batches", async (route) => {
    const body = route.request().postDataJSON();
    const results = [];
    const idMap = {};
    for (const op of body.operations || []) {
      if (op.entity === "personal") {
        const id = "server-personal-1";
        personal = [{ id, ...op.data, local_id: undefined, is_active: true }];
        idMap[op.local_id] = id;
        results.push({ op_id: op.op_id, entity: op.entity, local_id: op.local_id, server_id: id, status: "synced" });
      }
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ processed: true, server_cursor: "cursor-personal", id_map: idMap, folios: {}, conflicts: [], results, server_changes: [] }) });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=personal-catalog", { waitUntil: "networkidle" });
  await page.locator("#personalSearch").fill("Tecnico UI Catalogo");
  await page.locator("#newPersonalBtn").click();
  await expect(page.locator("#personalDialog")).toBeVisible();
  await page.locator("#personalForm [name='telefono']").fill("998ABC1234567");
  await expect(page.locator("#personalForm [name='telefono']")).toHaveValue("9981234567");
  await page.getByRole("button", { name: "Guardar empleado" }).click();
  await expect(page.locator("#personalSelect")).toContainText("Tecnico UI Catalogo");
});

test("muestreo permite crear remision desde cliente y obra seleccionados", async ({ page }) => {
  let remisiones = [];
  await page.route(/\/api\/clientes\?include_obras=true$/, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([
        {
          id: "client-rem-ui",
          razon_social: "Cliente Remision UI",
          is_active: true,
          obras: [{ id: "obra-rem-ui", cliente_id: "client-rem-ui", nombre: "Obra Remision UI", localizacion: "Cancun", is_active: true }],
        },
      ]),
    });
  });
  await page.route("**/api/remisiones", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(remisiones) });
  });
  await page.route("**/api/sync/batches", async (route) => {
    const body = route.request().postDataJSON();
    const results = [];
    const idMap = {};
    for (const op of body.operations || []) {
      if (op.entity === "remisiones") {
        const id = "server-remision-ui";
        remisiones = [{ id, folio_interno: "REM-2026-000001", ...op.data, local_id: undefined, cliente_id: "client-rem-ui", obra_id: "obra-rem-ui", is_active: true, estado: "abierta" }];
        idMap[op.local_id] = id;
        results.push({ op_id: op.op_id, entity: op.entity, local_id: op.local_id, server_id: id, folio_interno: "REM-2026-000001", status: "synced" });
      }
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ processed: true, server_cursor: "cursor-remision", id_map: idMap, folios: {}, conflicts: [], results, server_changes: [] }) });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=remision-catalog", { waitUntil: "networkidle" });
  await page.locator("#clienteSelect").selectOption("client-rem-ui");
  await page.locator("#obraSelect").selectOption("obra-rem-ui");
  await page.locator("#remisionSearch").fill("REM-UI-001");
  await page.locator("#newRemisionBtn").click();
  await expect(page.locator("#remisionDialog")).toBeVisible();
  await page.getByRole("button", { name: "Guardar remision" }).click();
  await expect(page.locator("#remisionSelect")).toContainText("REM-UI-001");
});

test("molde en mantenimiento desaparece del selector de muestreo", async ({ page }) => {
  const code = "E-MOCK-999";
  let includeMold = true;
  await page.route("**/api/catalogs/bootstrap", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipos_molde: [{ id: "molde-15", codigo: "E-15x30", familia: "cilindro", descripcion: "Cilindro 15 x 30 cm" }],
        ubicaciones: [],
        equipos: [],
        inventario_disponible: includeMold ? [{ id: "mock-mold", codigo: code, tipo_molde_codigo: "E-15x30", estado: "disponible", condicion: "bueno" }] : [],
        reglas_edad: [],
      }),
    });
  });
  await page.route(/\/api\/inventario$/, async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/inventario/alertas", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/muestras", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
  await page.route("**/api/alertas", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=inventory-available", { waitUntil: "networkidle" });
  await expect(page.locator('[name="inventario_item_codigo"]').first()).toContainText(code);

  includeMold = false;
  await page.goto("http://127.0.0.1:8001/?e2e=inventory-maintenance", { waitUntil: "networkidle" });
  await expect(page.locator('[name="inventario_item_codigo"]').first()).not.toContainText(code);
});

test("muestreo muestra resumen operativo y bloqueo visual de cierre incompleto", async ({ page }) => {
  await page.route("**/api/catalogs/bootstrap", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipos_molde: [{ id: "molde-15", codigo: "E-15x30", familia: "cilindro" }],
        ubicaciones: [],
        equipos: [],
        inventario_disponible: ["E-001", "E-002", "E-003", "E-004"].map((codigo) => ({ id: codigo, codigo, tipo_molde_codigo: "E-15x30", estado: "disponible", condicion: "bueno" })),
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

  await page.goto("http://127.0.0.1:8001/?e2e=visual-summary", { waitUntil: "networkidle" });
  await expect(page.locator("#sampleSummary")).toBeVisible();
  await expect(page.locator("#summarySpecimens")).toHaveText("4");
  await expect(page.locator("#summaryMolds")).toHaveText("4 asignados");

  await page.locator("#clienteSearch").fill("Cliente visual");
  await page.locator("#obraSearch").fill("Obra visual");
  await page.locator("#personalSearch").fill("Tecnico visual");
  await page.locator("#remisionSearch").fill("");
  await expect(page.locator("#summaryCliente")).toHaveText("Cliente visual");
  await expect(page.locator("#section-remision")).toHaveAttribute("data-state", "pending");

  await page.getByRole("button", { name: "Cerrar muestra local" }).click();
  await expect(page.locator("#toastHost .toast")).toContainText("Capture o seleccione el numero de remision antes de cerrar la muestra.");
  await expect(page.locator("#muestreoStatus")).toHaveText("Captura incompleta");
});

test("vista movil conserva controles principales sin traslape critico", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 840 });
  await page.goto("http://127.0.0.1:8001/?e2e=mobile-visual", { waitUntil: "networkidle" });

  await expect(page.locator(".topbar")).toBeVisible();
  await expect(page.locator("#sampleSummary")).toBeVisible();
  await expect(page.locator(".specimen-row").first()).toBeVisible();

  const summaryBox = await page.locator("#sampleSummary").boundingBox();
  const specimenBox = await page.locator(".specimen-row").first().boundingBox();
  expect(summaryBox.width).toBeLessThanOrEqual(390);
  expect(specimenBox.width).toBeLessThanOrEqual(390);
});

test("operacion consulta reporte diario de rupturas y exporta csv", async ({ page }) => {
  let lastUrl = "";
  await page.route("**/api/reportes/rupturas-diarias**", async (route) => {
    lastUrl = route.request().url();
    const url = new URL(lastUrl);
    const includeTested = url.searchParams.get("include_ensayados") === "true";
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        fecha: url.searchParams.get("fecha"),
        fecha_inicio: url.searchParams.get("fecha_inicio") || url.searchParams.get("fecha"),
        fecha_fin: url.searchParams.get("fecha_fin") || url.searchParams.get("fecha_inicio") || url.searchParams.get("fecha"),
        timezone: "America/Cancun",
        totales: {
          total: includeTested ? 2 : 1,
          programados: includeTested ? 2 : 1,
          vencidos: 0,
          por_estado: includeTested ? { listo_ruptura: 1, ensayado: 1 } : { listo_ruptura: 1 },
          por_edad: { "7": 1 },
          por_tipo_molde: { "E-15x30": 1 },
        },
        especimenes: [
          {
            id: "spec-report-1",
            grupo: "programado",
            codigo_especimen: "M-2026-000001-01-C01",
            qr_token: "qr-spec-1",
            verify_url: "/v/e/qr-spec-1",
            estado: "listo_ruptura",
            edad_programada_dias: 7,
            tipo_molde_codigo: "E-15x30",
            fecha_ruptura_programada: "2026-08-24T23:30:00-05:00",
            fecha_ruptura_limite: "2026-08-25T05:30:00-05:00",
            molde_fisico_codigo: "E-001",
            ubicacion_codigo: "RUPTURA",
            muestra: { codigo_muestra: "M-2026-000001-01", elemento: "Losa nivel 1" },
            remision: { numero_remision: "REM-QA-1" },
            cliente: { razon_social: "Cliente QA" },
            obra: { nombre: "Obra QA" },
          },
        ],
      }),
    });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=daily-break-report", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Rupturas" }).click();
  await page.locator("#dailyBreakDate").fill("2026-08-24");
  await page.locator("#dailyBreakEndDate").fill("2026-09-20");
  await page.locator("#loadDailyBreakReportBtn").click();
  expect(lastUrl).toContain("fecha_inicio=2026-08-24");
  expect(lastUrl).toContain("fecha_fin=2026-09-20");
  await expect(page.locator("#dailyBreakReportTable")).toContainText("M-2026-000001-01-C01");
  await expect(page.locator("#dailyBreakReportTable")).toContainText("E-001");
  await expect(page.locator("#dailyBreakTotal")).toHaveText("1");

  await page.locator("#dailyBreakIncludeTested").check();
  await expect.poll(() => lastUrl).toContain("include_ensayados=true");
  await expect(page.locator("#dailyBreakTested")).toHaveText("1");

  const downloadPromise = page.waitForEvent("download");
  await page.locator("#exportDailyBreakReportBtn").click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("rupturas-2026-08-24-a-2026-09-20.csv");
});

test("operacion muestra tablero y consulta trazabilidad por codigo", async ({ page }) => {
  await page.route("**/api/operacion/resumen**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        fecha: "2026-08-24",
        muestras_hoy: 2,
        especimenes_por_recibir: 3,
        especimenes_a_ensayar: 4,
        especimenes_vencidos: 1,
        inventario_critico: 5,
        alertas_abiertas: 6,
      }),
    });
  });
  await page.route("**/api/trazabilidad/buscar**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tipo: "especimen",
        resumen: {
          id: "spec-trace-1",
          codigo: "M-2026-000001-01-C01",
          codigo_especimen: "M-2026-000001-01-C01",
          estado: "listo_ruptura",
          verify_url: "/v/e/qr-spec-1",
          edad_programada_dias: 7,
          fecha_ruptura_programada: "2026-08-24T23:30:00-05:00",
          cliente: { razon_social: "Cliente QA" },
          obra: { nombre: "Obra QA" },
          remision: { id: "rem-1", numero_remision: "REM-QA-1" },
          muestra: { id: "sample-1", codigo_muestra: "M-2026-000001-01" },
          molde_fisico: { codigo: "E-001" },
          ubicacion: { codigo: "RUPTURA" },
          lifecycle: [
            { label: "Campo", status: "done" },
            { label: "Curado", status: "done" },
            { label: "Listo", status: "current" },
          ],
        },
      }),
    });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=operation-dashboard", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Tablero" }).click();
  await expect(page.locator("#dashboardSamplesToday")).toHaveText("2");
  await expect(page.locator("#dashboardToBreak")).toHaveText("4");
  await expect(page.locator("#dashboardInventoryCritical")).toHaveText("5");

  await page.getByRole("button", { name: "Trazabilidad" }).click();
  await page.locator("#traceSearchInput").fill("M-2026-000001-01-C01");
  await page.locator("#traceSearchBtn").click();
  await expect(page.locator("#traceResult")).toContainText("M-2026-000001-01-C01");
  await expect(page.locator("#traceResult")).toContainText("E-001");
  await expect(page.locator("#traceResult .lifecycle")).toBeVisible();
});

test("checklist y evidencia visual se muestran en cierre de muestra", async ({ page }) => {
  await page.goto("http://127.0.0.1:8001/?e2e=evidence-checklist", { waitUntil: "networkidle" });

  await expect(page.locator("#closeChecklist")).toBeVisible();
  await expect(page.locator("#closeChecklist")).toContainText("Cliente seleccionado");
  await expect(page.locator("#residentSignatureCanvas")).toBeVisible();
  await expect(page.locator("#labSignatureCanvas")).toBeVisible();

  await page.locator("#clienteSearch").fill("Cliente checklist");
  await page.locator("#obraSearch").fill("Obra checklist");
  await page.locator("#personalSearch").fill("Tecnico checklist");
  await page.locator("#remisionSearch").fill("");
  await page.getByRole("button", { name: "Cerrar muestra local" }).click();
  await expect(page.locator("#toastHost .toast")).toContainText("Capture o seleccione el numero de remision antes de cerrar la muestra.");
  await expect(page.locator("#closeChecklist")).toContainText("Remision capturada");
});

test("operacion analiza previsualiza y ejecuta migracion csv", async ({ page }) => {
  const importPayload = {
    id: "import-ui-1",
    nombre_original: "historico-ui.csv",
    estado: "analizada",
    encoding: "utf-8-sig",
    delimiter: ",",
    total_filas: 4,
    filas_validas: 4,
    filas_error: 0,
    columnas: ["Cliente", "Obra", "Fecha de Muestreo", "Remision"],
    mapeo: {
      mapped: {
        cliente: "Cliente",
        obra: "Obra",
        fecha_muestreo: "Fecha de Muestreo",
        numero_remision: "Remision",
      },
      missing_required: [],
    },
    resumen: {
      clientes_estimados: 1,
      obras_estimadas: 1,
      remisiones_estimadas: 1,
      muestras_estimadas: 1,
      especimenes_estimados: 4,
      resultados_estimados: 0,
    },
    filas: [
      {
        row_number: 2,
        estado: "valida",
        normalized: { cliente: "Cliente UI", obra: "Obra UI", numero_remision: "REM-UI", codigo_muestra: "M-UI-001" },
        errores: [],
      },
    ],
  };
  await page.route("**/api/importaciones/csv/analizar", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(importPayload) });
  });
  await page.route("**/api/importaciones/import-ui-1/previsualizar", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        importacion: { ...importPayload, estado: "preview_generado" },
        summary: importPayload.resumen,
        preview_rows: [{ sample_key: "M-UI-001", cliente: "Cliente UI", obra: "Obra UI", especimenes: 4 }],
      }),
    });
  });
  await page.route("**/api/importaciones/import-ui-1/ejecutar", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ importacion: { ...importPayload, estado: "importada" }, summary: { muestras_creadas: 1, filas_error: 0 } }),
    });
  });
  await page.route("**/api/importaciones/import-ui-1", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...importPayload, estado: "importada" }) });
  });

  await page.goto("http://127.0.0.1:8001/?e2e=csv-import", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Migracion" }).click();
  await page.locator("#csvImportFile").setInputFiles({
    name: "historico-ui.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("Cliente,Obra,Fecha de Muestreo,Remision\nCliente UI,Obra UI,2026-08-18,REM-UI\n"),
  });
  await page.locator("#analyzeCsvBtn").click();
  await expect(page.locator("#csvImportStatus")).toContainText("analizada");
  await expect(page.locator("#csvMappingTable")).toContainText("cliente");
  await expect(page.locator("#csvRowsTable")).toContainText("Cliente UI");

  await page.locator("#previewCsvBtn").click();
  await expect(page.locator("#csvSamplesPreview")).toHaveText("1");

  await page.locator("#executeCsvBtn").click();
  await expect(page.locator("#csvImportStatus")).toContainText("importada");
});
