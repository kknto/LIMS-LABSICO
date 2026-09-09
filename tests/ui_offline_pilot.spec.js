const { test, expect } = require("@playwright/test");
const { loginAs } = require("./ui_helpers.js");

test("fotografía y borrador sobreviven reapertura sin red con Service Worker", async ({ page, context }) => {
  await loginAs(page);
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload({ waitUntil: "domcontentloaded" });

  await page.locator("#photoInput").setInputFiles({
    name: "evidencia-piloto.png",
    mimeType: "image/png",
    buffer: Buffer.from("89504e470d0a1a0a", "hex"),
  });
  await expect(page.locator("#photoStatus")).toContainText("capturada local");
  await page.locator("#sampleForm [name='elemento']").fill("Losa offline piloto");
  await page.waitForTimeout(900);

  await context.setOffline(true);
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect(page.locator("#sampleForm [name='elemento']")).toHaveValue("Losa offline piloto");
  await expect(page.locator("#photoStatus")).toContainText("restaurada del borrador");
  await expect(page.locator("#photoPreview img")).toBeVisible();
  await context.setOffline(false);
});
