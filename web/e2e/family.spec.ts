import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { testMcpSettings } from "./mcp";
import { testBrowserAccess } from "./oauth";
test.skip(
  process.env.AOT_E2E !== "1",
  "Run on a fresh isolated test stack only",
);
test("new family • vote • publish • shopping • shared tablet", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const password = randomUUID().slice(0, 4);
  const click = async (name: string) =>
    page
      .getByRole("button", { name, exact: true })
      .first()
      .click({ timeout: 4000 });
  const state = async () => await (await page.request.get("/api/state")).json();
  const post = async (action: string, params = {}) => {
    const s = await state();
    const res = await page.request.post("/api/state", {
      headers: { "X-CSRFToken": s.csrf },
      data: {
        action,
        version: s.version,
        week: s.key,
        actor: s.actor,
        ...params,
      },
    });
    expect(res.status(), action).toBe(200);
  };
  await page.goto("/");
  await expect(page.getByLabel("Private setup code")).toBeVisible();
  await page.getByLabel("Private setup code").fill("local-test");
  await page.getByLabel("Display name").fill("Alex");
  await page.getByLabel("Username").fill("alex");
  await page.getByLabel("Password").fill(password);
  await click("Create household");
  await expect(page.getByText("Hello, Alex", { exact: false })).toBeVisible({
    timeout: 6000,
  });
  await page.screenshot({ path: "test-results/welcome.png" });
  for (const name of ["Sam", "Jules"])
    await post("person", {
      role: "managed",
      profile: { name, avatar: name === "Sam" ? "🐻" : "🌻" },
    });
  await page.reload();
  await click("More");
  await expect(
    page.getByRole("button", { name: "Account", exact: true }),
  ).toBeVisible();
  await post("household", {
    tablet: true,
    slots: ["Dinner"],
    zone: "Europe/Berlin",
  });
  await page.reload();
  await click("Recipes");
  const language = () => click("English / Deutsch");
  await language();
  for (const name of [
    "Rigatoni mit Ofentomaten",
    "Karotten-Ingwer-Suppe",
    "Pizza Margherita",
    "Kichererbsen-Zitronen-Salat",
    "Beeren-Pfannkuchen",
  ])
    await expect(page.getByRole("button", { name, exact: true })).toBeVisible();
  const search = page.getByPlaceholder("Gericht oder Zutat suchen");
  await search.fill("Kirschtomaten");
  await expect(page.locator("article.dish")).toHaveCount(2);
  await search.clear();
  await click("Beeren-Pfannkuchen");
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("2 Stück")).toBeVisible();
  await expect(dialog.getByText("Allergene · Gluten, Milch, Ei")).toBeVisible();
  await click("Kochen");
  await expect(dialog.getByText(/Mehl, Milch und Eier/)).toBeVisible();
  await click("Schließen");
  await click("Rigatoni mit Ofentomaten");
  await expect(dialog.getByText("Kirschtomaten")).toBeVisible();
  await click("Rezept prüfen");
  await dialog.getByRole("checkbox").check();
  await click("Rezept speichern");
  await expect(dialog).not.toBeVisible();
  expect((await state()).recipes[0].name).toBe("Roasted tomato rigatoni");
  await language();
  await click("Roasted tomato rigatoni");
  await click("Add to vote");
  await click("Plan");
  await click("Vote");
  await click("Love it");
  await expect(page.getByText("2 pts")).toBeVisible();
  await click("Week");
  await page.locator(".addSlot").first().click();
  await click("Save draft");
  await language();
  await click("Plan prüfen");
  await expect(dialog.getByText("Kirschtomaten")).toBeVisible();
  await expect(dialog.getByText(/Rigatoni mit Ofentomaten/)).toBeVisible();
  await click("Plan bestätigen");
  await expect(dialog).not.toBeVisible();
  await language();
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await click("Shopping");
  await expect(page.getByText("300 g", { exact: true })).toBeVisible();
  await page.getByRole("checkbox").first().check();
  await expect(page.getByText(/1 \/ 5 collected/)).toBeVisible();
  await language();
  await expect(page.getByText(/1 \/ 5 erledigt/)).toBeVisible();
  const tomatoes = page
    .locator(".shopline")
    .filter({ hasText: "Kirschtomaten" });
  await expect(tomatoes.getByText("Rigatoni mit Ofentomaten")).toBeVisible();
  await tomatoes.getByRole("checkbox").check();
  await expect(page.getByText(/2 \/ 5 erledigt/)).toBeVisible();
  await language();
  await expect(page.getByText(/2 \/ 5 collected/)).toBeVisible();
  await expect(
    page
      .locator(".shopline")
      .filter({ hasText: "Cherry tomatoes" })
      .getByRole("checkbox"),
  ).toBeChecked();
  await click("Today");
  await page.screenshot({ path: "test-results/desktop.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  for (const tab of ["Today", "Plan", "Recipes", "Shopping", "More"]) {
    await click(tab);
    expect(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth <=
          document.documentElement.clientWidth,
      ),
      tab,
    ).toBe(true);
    if (tab === "Today")
      await page.screenshot({
        path: "test-results/mobile.png",
        fullPage: true,
      });
  }
  await page.getByRole("button", { name: "Occasions & menus" }).click();
  await click("New occasion");
  await page.getByLabel("Title").fill("Birthday lunch");
  await click("Guest");
  await page.getByPlaceholder("Name", { exact: true }).fill("Kai");
  await click("Preparation");
  await page.getByLabel("Task", { exact: true }).fill("Set the table");
  await click("Save");
  await expect(page.getByText("Birthday lunch")).toBeVisible();
  await page.getByLabel("Menu option").selectOption({ index: 0 });
  await click("Add to vote");
  await click("Yes");
  await expect(page.getByText("1 pts")).toBeVisible();
  await page.locator("main button[aria-label=Chat]").click();
  await expect(
    dialog.getByRole("heading", { name: "Occasion chat: Birthday lunch" }),
  ).toBeVisible();
  await expect(dialog.getByLabel("Topic")).toHaveCount(0);
  await page.getByPlaceholder("Message…").fill("Lunch at noon?");
  await click("Send");
  await expect(page.getByText("Lunch at noon?")).toBeVisible();
  await click("Close");
  await click("Family chat");
  await expect(
    dialog.getByRole("heading", { name: "Family chat" }),
  ).toBeVisible();
  await expect(dialog.getByText("Lunch at noon?")).toHaveCount(0);
  await click("Close");
  await click("More");
  await test.step("Admin MCP settings", () => testMcpSettings(page));
  await test.step("Browser OAuth", () => testBrowserAccess(page, password));
  await post("person", {
    role: "member",
    username: "casey",
    password: randomUUID(),
    profile: { name: "Casey" },
  });
  await page.reload();
  await click("More");
  await page.getByRole("button", { name: /Casey/ }).click();
  await click("Manage account");
  await page.getByLabel("Role").selectOption("planner");
  await page.getByLabel("Username").fill("casey-new");
  await page.getByLabel("New password (optional)").fill("1234");
  await page.getByLabel("Account active").uncheck();
  await click("Save account");
  await expect(page.getByText("Deactivated", { exact: false })).toBeVisible();
  expect(
    (await state()).people.find((p: { name: string }) => p.name === "Casey"),
  ).toMatchObject({ role: "planner", username: "casey-new", active: false });
  await click("Switch profile");
  await page.getByRole("dialog").getByRole("button", { name: /Sam/ }).click();
  await expect(page.getByText("Hello, Sam", { exact: false })).toBeVisible();
  expect((await state()).role).toBe("managed");
  await click("More");
  await expect(page.getByRole("button", { name: /AI assistants/ })).toHaveCount(
    0,
  );
  await click("Today");
  await click("English / Deutsch");
  await click("Wunsch äußern");
  await page.getByRole("dialog").getByRole("textbox").fill("Apfelkuchen");
  await click("Wunsch speichern");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  expect((await state()).wishes[0].text).toBe("Apfelkuchen");
  expect(errors).toEqual([]);
});
