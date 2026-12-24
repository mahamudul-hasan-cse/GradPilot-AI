// Browser checks for the phone layout, email notices, counts, and document upload.
// Needs a local web app and API whose EMAIL_FROM_ADDRESS is onboarding@resend.dev. It creates a test account,
// so never point it at production. Build the web app while the API is running, because the landing page caches counts.
// Password reset requests are answered in the browser: no email is sent.
// BASE_URL=http://localhost:3000 API_URL=http://localhost:8000 npm run verify:launch-fixes --workspace=web
import assert from "node:assert/strict";
import { chromium } from "playwright";

import { catalogLine } from "../src/lib/catalog-line.ts";

const baseUrl = process.env.BASE_URL ?? "http://localhost:3000";
const apiUrl = process.env.API_URL ?? "http://localhost:8000";
for (const url of [baseUrl, apiUrl]) {
  assert.ok(["localhost", "127.0.0.1"].includes(new URL(url).hostname), `refusing to run against ${url}`);
}

const PHONE = { width: 390, height: 844 };
const DESKTOP = { width: 1280, height: 900 };
const PAGES = ["dashboard", "scholarships", "universities", "sop-studio", "documents", "settings", "applications"];
const account = { email: `launch-fixes-${Date.now()}@example.com`, password: "Localpass123!", full_name: "Launch Check" };

const getJson = async (path) => (await fetch(`${apiUrl}/api/v1${path}`)).json();
const registered = await fetch(`${apiUrl}/api/v1/auth/register`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(account),
});
assert.equal(registered.status, 201);

const browser = await chromium.launch();
const results = [];

async function check(name, run) {
  try {
    await run();
    results.push({ name, ok: true });
  } catch (error) {
    results.push({ name, ok: false, detail: String(error.message ?? error) });
  }
}

async function signedInPage(viewport) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/login`);
  await page.locator("#email").fill(account.email);
  await page.locator("#password").fill(account.password);
  await page.locator("button[type=submit]").click();
  await page.waitForURL(/\/dashboard/);
  return page;
}

const sidebar = (page) => page.locator("aside[aria-label='Main navigation']");
const drawer = (page) => page.getByRole("dialog", { name: "GradPilot" });
const menuButton = (page) => page.getByRole("button", { name: "Open navigation menu" });

const phone = await signedInPage(PHONE);
for (const path of PAGES) {
  await check(`phone /${path}: menu closed, title and page fit`, async () => {
    await phone.goto(`${baseUrl}/${path}`, { waitUntil: "networkidle" });
    assert.equal(await sidebar(phone).isVisible(), false);
    assert.equal(await drawer(phone).count(), 0);
    const { header, title } = await phone.evaluate(() => {
      const rect = (el) => el.getBoundingClientRect().toJSON();
      const heading = document.querySelector("header h1");
      return { header: rect(heading.closest("header")), title: rect(heading.parentElement) };
    });
    assert.ok(title.top >= header.top && title.bottom <= header.bottom, "title is clipped");
    assert.equal(header.width, PHONE.width);
  });
}
await check("phone: menu opens, navigates, and closes", async () => {
  await phone.goto(`${baseUrl}/dashboard`);
  await menuButton(phone).click();
  await drawer(phone).getByRole("link", { name: "Universities" }).click();
  await phone.waitForURL(/\/universities/);
  await drawer(phone).waitFor({ state: "detached" });
  await menuButton(phone).click();
  await drawer(phone).getByRole("link", { name: "Universities" }).click();
  await drawer(phone).waitFor({ state: "detached" });
});
await check("phone: Escape closes the menu", async () => {
  await menuButton(phone).click();
  await drawer(phone).waitFor();
  await phone.keyboard.press("Escape");
  await drawer(phone).waitFor({ state: "detached" });
});
await check("phone: widening to desktop does not leave the page blocked", async () => {
  await menuButton(phone).click();
  await drawer(phone).waitFor();
  await phone.setViewportSize(DESKTOP);
  await drawer(phone).waitFor({ state: "detached" });
  await sidebar(phone).getByRole("link", { name: "Settings" }).click();
  await phone.waitForURL(/\/settings/);
});

const desktop = await signedInPage(DESKTOP);
await check("desktop: sidebar stays open, collapses, and remembers it", async () => {
  const width = async () => (await sidebar(desktop).boundingBox()).width;
  assert.equal(await width(), 256);
  assert.equal(await menuButton(desktop).isVisible(), false);
  await sidebar(desktop).getByRole("link", { name: "Scholarships" }).click();
  await desktop.waitForURL(/\/scholarships/);
  assert.equal(await width(), 256);
  await desktop.getByRole("button", { name: "Collapse sidebar" }).click();
  await desktop.waitForTimeout(400);
  assert.equal(await width(), 68);
  await desktop.reload();
  await desktop.waitForTimeout(400);
  assert.equal(await width(), 68);
});
await check("settings: reminder notice while on the test sender", async () => {
  await desktop.goto(`${baseUrl}/settings?tab=notifications`);
  await desktop.getByText("Reminder emails may not reach students yet").waitFor();
  assert.equal(await desktop.getByLabel("Deadline email reminders").isEnabled(), true);
});
await check("universities: shows the catalog total, not the page size", async () => {
  const { total } = await getJson("/universities?limit=1");
  assert.ok(total > 20, "needs more than one page of universities");
  await desktop.goto(`${baseUrl}/universities`);
  await desktop.getByText(`${total} universities found`).waitFor();
});
await check("landing counts match the catalog pages", async () => {
  const [universities, scholarships] = await Promise.all([
    getJson("/universities?limit=1"),
    getJson("/scholarships?limit=100"),
  ]);
  const open = scholarships.items.filter((scholarship) => scholarship.status === "open");
  const expected = catalogLine({ universities: universities.total, open_scholarships: open.length });
  await desktop.goto(baseUrl);
  await desktop.getByText(expected).waitFor();
});
await check("documents: upload clears the toast and shows the parsed file without a reload", async () => {
  await desktop.goto(`${baseUrl}/documents`);
  await desktop.getByText("No documents uploaded").waitFor();
  await desktop.locator("input[type=file]").setInputFiles({
    name: "local-sop.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4\nStatement of Purpose. I want to study computer science.\n%%EOF"),
  });
  await desktop.getByText("Document uploaded").waitFor();
  assert.equal(await desktop.getByText("Uploading document...").count(), 0);
  await desktop.getByText("local-sop.pdf").waitFor({ timeout: 1_000 });
  await desktop.getByText(/^(parsed|validated)$/).waitFor({ timeout: 15_000 });
});

const visitor = await (await browser.newContext({ viewport: PHONE })).newPage();
await check("forgot password: notice shown and the form still works", async () => {
  const message = "If an account exists for this email, we will try to send a password reset link.";
  await visitor.route("**/auth/password-reset/request", (route) =>
    route.fulfill({
      headers: { "Access-Control-Allow-Origin": "*" },
      json: { message, email_delivery_available: true, email_delivery_limited: true },
    }),
  );
  await visitor.goto(`${baseUrl}/forgot-password`);
  await visitor.getByText("Password reset emails may not reach students yet").waitFor();
  await visitor.locator("#email").fill("owner@example.com");
  await visitor.getByRole("button", { name: "Send reset link" }).click();
  await visitor.getByText(message).waitFor();
});

await browser.close();
console.log(JSON.stringify(results, null, 2));
process.exit(results.every((r) => r.ok) ? 0 : 1);
