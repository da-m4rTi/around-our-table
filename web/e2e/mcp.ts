import { expect, type Page } from "@playwright/test";

export async function testMcpSettings(page: Page) {
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const dialog = page.getByRole("dialog");
  const language = button("English / Deutsch");
  const plainLanguage = async () => {
    await expect(page.locator("body")).not.toContainText(
      /client_secret|secret|scope|client.id|claim_task|tools\/list|JSON|http basic/i,
    );
  };
  await page.getByRole("button", { name: /AI assistants/ }).click();
  await expect(
    page.getByRole("heading", { name: "Connect your first assistant" }),
  ).toBeVisible();
  await plainLanguage();
  await language.click();
  await expect(
    page.getByRole("heading", { name: "KI-Assistenten" }),
  ).toBeVisible();

  // Keep the synthetic copy in this test page only. Never use the system clipboard.
  await page.evaluate(() => {
    let saved = "";
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        async writeText(text: string) {
          if (saved) throw Error("Simulated clipboard denial");
          saved = text;
        },
        async readText() {
          return saved;
        },
      },
    });
  });
  await expect(page.getByLabel("URL", { exact: true })).toHaveValue(
    new URL("/mcp", page.url()).href,
  );
  await expect(page.getByText("OAuth", { exact: true })).toBeVisible();
  await expect(
    page.getByText("Streamable HTTP", { exact: true }),
  ).toBeVisible();
  await page.getByText("Braucht dein Assistent manuelle Zugangsdaten?").click();
  await button("Zugang erstellen").click();
  await dialog.getByLabel("Name des Assistenten").fill("Test Kitchen");
  const create = dialog.getByRole("button", { name: "Zugang erstellen" });
  await expect(create).toBeDisabled();
  await dialog.getByRole("checkbox", { name: "Essensplanung" }).check();
  await plainLanguage();
  await create.click();
  await expect(
    dialog.getByRole("heading", { name: "Zugang für Test Kitchen" }),
  ).toBeVisible();
  await button("Zugangsdaten kopieren").click();
  await expect(dialog.getByRole("status")).toContainText(
    "Zugangsdaten kopiert",
  );
  await plainLanguage();
  await button("Fertig").click();
  await expect(page.getByText("Manueller Zugang")).toBeVisible();
  await expect(page.locator("article .tag")).toHaveText("Essensplanung");
  await expect(button("Zugangsdaten ersetzen")).not.toBeVisible();
  await page.getByText("Zugang verwalten", { exact: true }).click();
  await button("Zugangsdaten ersetzen").click();
  await expect(
    dialog.getByText(/bisherige Kopie wird sofort ungültig/),
  ).toBeVisible();
  await button("Abbrechen").click();
  await button("Zugang entziehen").click();
  await button("Abbrechen").click();
  await language.click();
  await expect(page.locator("article .tag")).toHaveText("Meal planning");
  await plainLanguage();
  await language.click();
  await plainLanguage();

  // The original JSON still works after navigating and cancelling both changes.
  const valid = await page.evaluate(async () => {
    const cfg = JSON.parse(await navigator.clipboard.readText());
    if (
      cfg.scope !== "planning" ||
      !cfg.client_id ||
      !cfg.client_secret ||
      cfg.resource !== location.origin + "/mcp" ||
      cfg.token_endpoint !== location.origin + "/oauth/token" ||
      document.body.innerText.includes(cfg.client_secret) ||
      JSON.stringify(localStorage).includes(cfg.client_secret)
    )
      return false;
    const token = await fetch("/oauth/token", {
      method: "POST",
      credentials: "omit",
      redirect: "error",
      headers: {
        Authorization: "Basic " + btoa(cfg.client_id + ":" + cfg.client_secret),
      },
      body: new URLSearchParams({
        grant_type: "client_credentials",
        scope: cfg.scope,
        resource: cfg.resource,
      }),
    });
    return token.ok && !!(await token.json()).access_token;
  });
  expect(valid).toBe(true);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await button("Name und Rechte ändern").click();
  await dialog.getByRole("checkbox", { name: "Essensplanung" }).uncheck();
  await dialog.getByRole("checkbox", { name: "Einkauf" }).check();
  await button("Änderungen speichern").click();
  await expect(page.locator("article .tag")).toHaveText("Einkauf");
  await button("Zugangsdaten ersetzen").click();
  await button("Jetzt ersetzen").click();
  await button("Zugangsdaten kopieren").click();
  await expect(dialog.getByRole("alert")).toContainText("Kopieren blockiert");
  await expect(dialog.locator("textarea")).toHaveCount(0);
  await button("Zugangsdaten anzeigen").click();
  await expect(dialog.locator("textarea")).toBeVisible();
  await button("Fertig").click();
  await button("Zugang entziehen").click();
  await dialog.getByRole("button", { name: "Zugang entziehen" }).click();
  await expect(page.getByText("Ersten Assistenten verbinden")).toBeVisible();
  await testBearer(page);
  await language.click();
  await button("Household").click();
}

async function testBearer(page: Page) {
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const dialog = page.getByRole("dialog");
  await button("OAuth").click();
  await expect(button("Bearer-Token erstellen")).not.toBeVisible();
  await button("Bearer token").click();
  const viewport = page.viewportSize()!;
  await page.setViewportSize({ width: 375, height: 812 });
  await page.evaluate(() => {
    let saved = "";
    Object.defineProperty(navigator, "clipboard", {
      value: {
        async writeText(text: string) {
          saved = text;
        },
        async readText() {
          return saved;
        },
      },
    });
  });
  await button("Bearer-Token erstellen").click();
  await dialog.getByLabel("Name des Assistenten").fill("Test Agent");
  await expect(button("Token erstellen")).toBeDisabled();
  await dialog.getByRole("checkbox", { name: "Essensplanung" }).check();
  await button("Token erstellen").click();
  await button("Token kopieren").click();
  await expect(dialog.getByRole("status")).toContainText("Token kopiert");
  const read = () => page.evaluate(() => navigator.clipboard.readText());
  const first = await read();
  expect(/^aot_[A-Za-z0-9_-]{64}$/.test(first)).toBe(true);
  await button("Fertig").click();
  await expect(dialog).not.toBeVisible();
  await expect(page.getByText(/Bearer-Token gültig bis/)).toBeVisible();
  expect(
    await page.evaluate(async () => {
      const value = await navigator.clipboard.readText();
      const snapshot = await (await fetch("/api/state")).text();
      return (
        ![
          snapshot,
          document.documentElement.outerHTML,
          JSON.stringify(localStorage),
          JSON.stringify(sessionStorage),
        ].some((x) => x.includes(value)) &&
        document.documentElement.scrollWidth <= innerWidth
      );
    }),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/bearer-mobile.png",
    fullPage: true,
  });
  await page.setViewportSize(viewport);
  await page.screenshot({ path: "test-results/bearer.png", fullPage: true });
  const call = (token: string, name: string) =>
    page.request.post("/mcp", {
      headers: {
        Accept: "application/json, text/event-stream",
        Authorization: "Bearer " + token,
      },
      data: {
        jsonrpc: "2.0",
        id: 2,
        method: "tools/call",
        params: { name, arguments: { week: "2030-01-07" } },
      },
    });
  const result = async (token: string, name: string) => {
    const response = await call(token, name);
    expect(response.status()).toBe(200);
    const tool = (await response.json()).result;
    return tool.structuredContent ?? JSON.parse(tool.content[0].text);
  };
  expect(
    (await result(first, "get_planning_context")).data.members.length,
  ).toBe(3);
  expect((await result(first, "get_shopping_list")).error).toBe("denied");
  await page.getByText("Zugang verwalten", { exact: true }).click();
  await button("Name und Rechte ändern").click();
  await dialog.getByRole("checkbox", { name: "Essensplanung" }).uncheck();
  await dialog.getByRole("checkbox", { name: "Einkauf" }).check();
  await button("Änderungen speichern").click();
  await expect(page.locator("article .tag")).toHaveText("Einkauf");
  expect((await result(first, "get_planning_context")).error).toBe("denied");
  expect((await result(first, "get_shopping_list")).data).toBeDefined();
  await button("Token ersetzen").click();
  await button("Jetzt ersetzen").click();
  await button("Token kopieren").click();
  await expect(dialog.getByRole("status")).toContainText("Token kopiert");
  const second = await read();
  await button("Fertig").click();
  expect((await call(first, "get_shopping_list")).status()).toBe(401);
  expect((await result(second, "get_shopping_list")).data).toBeDefined();
  await button("Zugang entziehen").click();
  await dialog.getByRole("button", { name: "Zugang entziehen" }).click();
  await expect(page.getByText("Ersten Assistenten verbinden")).toBeVisible();
  expect((await call(second, "get_shopping_list")).status()).toBe(401);
}
