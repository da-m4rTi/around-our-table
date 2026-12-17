import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";
test.skip(
  process.env.AOT_E2E !== "1",
  "Run on a fresh isolated test stack only",
);
test("new family • vote • publish • shopping • shared tablet", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const password = randomUUID();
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
  await post("household", {
    tablet: true,
    slots: ["Dinner"],
    zone: "Europe/Berlin",
  });
  await page.reload();
  await click("Recipes");
  await click("Roasted tomato rigatoni");
  await click("Review recipe");
  await page.getByRole("checkbox").check();
  await click("Save recipe");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await click("Roasted tomato rigatoni");
  await click("Add to vote");
  await click("Plan");
  await click("Vote");
  await click("Love it");
  await expect(page.getByText("2 pts")).toBeVisible();
  await click("Week");
  await page.locator(".addSlot").first().click();
  await click("Save draft");
  await click("Review plan");
  await click("Publish plan");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await click("Shopping");
  await expect(page.getByText("300 g", { exact: true })).toBeVisible();
  await page.getByRole("checkbox").first().check();
  await expect(page.getByText(/1 \/ 5 collected/)).toBeVisible();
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
  await page.getByPlaceholder("Message…").fill("Lunch at noon?");
  await click("Send");
  await expect(page.getByText("Lunch at noon?")).toBeVisible();
  await click("Close");
  await click("More");
  await click("Switch profile");
  await page.getByRole("dialog").getByRole("button", { name: /Sam/ }).click();
  await expect(page.getByText("Hello, Sam", { exact: false })).toBeVisible();
  expect((await state()).role).toBe("managed");
  await click("English / Deutsch");
  await click("Wunsch äußern");
  await page.getByRole("dialog").getByRole("textbox").fill("Apfelkuchen");
  await click("Wunsch speichern");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  expect((await state()).wishes[0].text).toBe("Apfelkuchen");
  expect(errors).toEqual([]);
});
