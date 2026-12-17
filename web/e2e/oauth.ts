import { expect, type Page } from "@playwright/test";
import { createHash, randomBytes, randomUUID } from "node:crypto";

export async function testBrowserAccess(page: Page, password: string) {
  const origin = new URL(page.url()).origin;
  const popup = await page
    .context()
    .browser()!
    .newPage({ viewport: { width: 375, height: 812 } });
  const client = popup.request;
  const resource = origin + "/mcp";
  const challenge = await client.post(resource, { data: {} });
  expect(challenge.status()).toBe(401);
  const discovery = challenge
    .headers()
    ["www-authenticate"].match(/resource_metadata="([^"]+)"/);
  expect(discovery).toBeTruthy();
  const info = await (await client.get(discovery![1])).json();
  expect(info.resource).toBe(resource);
  const metadata = await (
    await client.get(
      new URL(
        "/.well-known/oauth-authorization-server",
        info.authorization_servers[0],
      ).href,
    )
  ).json();
  expect(metadata.code_challenge_methods_supported).toEqual(["S256"]);
  const callback =
    "http://127.0.0.1:38199/api/mcp/oauth/callback/around-our-table";
  const registration = await client.post(metadata.registration_endpoint, {
    data: {
      client_name: "Test Assistant",
      redirect_uris: [callback],
      grant_types: ["authorization_code", "refresh_token"],
      response_types: ["code"],
      token_endpoint_auth_method: "none",
      application_type: "native",
    },
  });
  expect(registration.status()).toBe(201);
  const { client_id } = await registration.json();
  const code_verifier = randomBytes(48).toString("base64url");
  const state = randomUUID();
  const auth = new URL(metadata.authorization_endpoint);
  auth.search = new URLSearchParams({
    client_id,
    resource,
    state,
    response_type: "code",
    redirect_uri: callback,
    scope: metadata.scopes_supported.join(" "),
    code_challenge_method: "S256",
    code_challenge: createHash("sha256")
      .update(code_verifier)
      .digest("base64url"),
  }).toString();
  // Intercept the simulated native callback before it reaches any local process.
  await popup.route(callback + "**", (route) =>
    route.fulfill({ status: 200, body: "Connected" }),
  );
  await popup.goto(auth.href);
  await popup.getByLabel("Username").fill("alex");
  await popup.getByLabel("Password").fill(password);
  await popup.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    popup.getByText("Test Assistant", { exact: true }),
  ).toBeVisible();
  await popup.getByRole("button", { name: "Deutsch" }).click();
  const allow = popup.getByRole("button", { name: "Zugriff erlauben" });
  await expect(allow).toBeDisabled();
  await popup.getByRole("checkbox", { name: "Essensplanung" }).check();
  await expect(allow).toBeEnabled();
  expect(
    await popup.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await popup.screenshot({ path: "test-results/oauth.png", fullPage: true });
  await allow.click();
  await popup.waitForURL(callback + "**", { timeout: 5000 });
  const result = new URL(popup.url()).searchParams;
  expect(result.get("state")).toBe(state);
  expect(result.get("iss")).toBe(metadata.issuer);
  const issued = await client.post(metadata.token_endpoint, {
    form: {
      client_id,
      resource,
      grant_type: "authorization_code",
      code_verifier,
      code: result.get("code")!,
      redirect_uri: callback,
    },
  });
  expect(issued.status()).toBe(200);
  const tokens = await issued.json();
  expect(tokens.scope).toBe("planning");
  const rpc = () =>
    client.post(resource, {
      headers: {
        Accept: "application/json, text/event-stream",
        Authorization: "Bearer " + tokens.access_token,
      },
      data: { jsonrpc: "2.0", id: 1, method: "tools/list", params: {} },
    });
  const tools = await (await rpc()).json();
  expect(
    tools.result.tools.map((tool: { name: string }) => tool.name),
  ).toContain("propose_plan");
  await page.reload();
  await page.getByRole("button", { name: "More", exact: true }).click();
  await page.getByRole("button", { name: /AI assistants/ }).click();
  await expect(page.getByText("Connected via browser")).toBeVisible();
  await expect(page.locator("article .tag")).toHaveText("Meal planning");
  await page.getByText("Manage access").click();
  await expect(page.getByText("Replace access details")).toHaveCount(0);
  await page.getByRole("button", { name: "Remove access" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Remove access" })
    .click();
  await expect(page.getByText("Connect your first assistant")).toBeVisible();
  expect((await rpc()).status()).toBe(401);
  await popup.close();
  await page.getByRole("button", { name: "Household", exact: true }).click();
}
