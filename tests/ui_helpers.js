const SESSION_KEY = "lims.session";

const UI_USER = {
  id: "admin-ui-1",
  nombre: "Admin UI",
  email: "admin@lims.local",
  rol: "administrador",
  must_change_password: false,
};

async function loginAs(page, user = UI_USER) {
  await page.addInitScript(([key, user]) => {
    localStorage.setItem(
      key,
      JSON.stringify({ access_token: "ui-test-token", token_type: "bearer", user })
    );
  }, [SESSION_KEY, user]);
  await page.route("**/api/auth/me", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(user),
    });
  });
}

module.exports = { loginAs, UI_USER };