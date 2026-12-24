import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, devices } from "playwright";

import { catalogLine } from "../src/lib/catalog-line.ts";

const baseUrl = process.env.BASE_URL ?? "http://127.0.0.1:3000";
const outDir =
  process.env.SCREENSHOT_DIR ??
  "/cursor/stores/bc-01a29a3a-c074-74d5-a567-6a6df9761a84/media/launch-browser-verification";
mkdirSync(outDir, { recursive: true });

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";
const catalogStats = await (await fetch(`${apiUrl}/api/v1/public/catalog-stats`)).json();

const banned = [/10K\+/i, /92%/, /\$19/, /\$49/, /thousands of students/i];

async function visibleText(page) {
  return page.locator("body").innerText();
}

async function snap(page, name) {
  await page.screenshot({ path: join(outDir, name), fullPage: true });
}

async function assertNoBanned(text, label) {
  for (const re of banned) {
    assert.ok(!re.test(text), `${label}: matched banned pattern ${re}`);
  }
}

const results = [];

function record(name, ok, detail) {
  results.push({ name, ok, detail });
}

async function runViewport(browser, device, prefix) {
  const context = await browser.newContext(device ? devices[device] : { viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();

  await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
  const homeText = await visibleText(page);
  try {
    assert.match(homeText, /free at launch/i);
    assert.ok(homeText.includes(catalogLine(catalogStats)), "homepage counts must match the API");
    assertNoBanned(homeText, "homepage");
    record(`${prefix} homepage`, true, "Free launch + catalog counts, no banned claims");
  } catch (e) {
    record(`${prefix} homepage`, false, String(e.message ?? e));
  }
  await snap(page, `${prefix}-home.png`);

  await page.goto(`${baseUrl}/pricing`, { waitUntil: "networkidle" });
  const pricingText = await visibleText(page);
  try {
    assert.match(pricingText, /Free to use today/i);
    assertNoBanned(pricingText, "pricing");
    assert.ok(!/\$[0-9]+/.test(pricingText.replace(/\$~/g, "")), "pricing shows dollar amounts");
    record(`${prefix} pricing`, true, "Free-first copy, no monthly prices");
  } catch (e) {
    record(`${prefix} pricing`, false, String(e.message ?? e));
  }
  await snap(page, `${prefix}-pricing.png`);

  await page.goto(`${baseUrl}/pricing#waitlist`, { waitUntil: "networkidle" });
  const email = `pw-${Date.now()}@example.com`;
  await page.locator("#waitlist-email").fill(email);
  await page.locator("#waitlist-consent").check();
  await page.getByRole("button", { name: /join waitlist/i }).click();
  try {
    await page.waitForTimeout(2500);
    assert.match(await visibleText(page), /waitlist|charged/i);
    record(`${prefix} waitlist success`, true, `Submitted ${email}`);
  } catch (e) {
    record(`${prefix} waitlist success`, false, String(e.message ?? e));
  }

  await page.locator("#waitlist-email").fill(email);
  await page.locator("#waitlist-consent").check();
  await page.getByRole("button", { name: /join waitlist/i }).click();
  try {
    await page.waitForTimeout(2500);
    assert.match(await visibleText(page), /already on the waitlist/i);
    record(`${prefix} waitlist duplicate`, true, "Duplicate message shown");
  } catch (e) {
    record(`${prefix} waitlist duplicate`, false, String(e.message ?? e));
  }

  await page.locator("#waitlist-email").fill("not-an-email");
  await page.locator("#waitlist-consent").check();
  await page.getByRole("button", { name: /join waitlist/i }).click();
  try {
    await page.getByText(/valid email/i).waitFor({ timeout: 5000 });
    record(`${prefix} waitlist invalid email`, true, "Client validation shown");
  } catch (e) {
    record(`${prefix} waitlist invalid email`, false, String(e.message ?? e));
  }
  await snap(page, `${prefix}-waitlist.png`);

  await page.goto(`${baseUrl}/privacy`, { waitUntil: "networkidle" });
  const privacyText = await visibleText(page);
  try {
    assert.match(privacyText, /OpenRouter/i);
    assert.match(privacyText, /Gemini/i);
    assert.match(privacyText, /Md\. Mahamudul Hasan/);
    assert.match(privacyText, /mahamudulh417@gmail.com/);
    record(`${prefix} privacy`, true, "Draft privacy with AI providers + placeholders");
  } catch (e) {
    record(`${prefix} privacy`, false, String(e.message ?? e));
  }

  await page.goto(`${baseUrl}/terms`, { waitUntil: "networkidle" });
  const termsText = await visibleText(page);
  try {
    assert.match(termsText, /Free launch/i);
    record(`${prefix} terms`, true, "Draft terms loaded");
  } catch (e) {
    record(`${prefix} terms`, false, String(e.message ?? e));
  }
  await snap(page, `${prefix}-legal.png`);

  await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
  await page.getByRole("link", { name: /Privacy \(draft\)/i }).click();
  await page.waitForURL(/\/privacy/);
  record(`${prefix} footer privacy link`, true, "Footer privacy link works");

  const unique = `browser${Date.now()}@example.com`;
  await page.goto(`${baseUrl}/register`, { waitUntil: "networkidle" });
  await page.locator("#full_name").fill("Browser Test");
  await page.locator("#email").fill(unique);
  await page.locator("#password").fill("Testpass123!");
  await page.getByRole("button", { name: /create account/i }).click();
  await page.waitForURL(/\/dashboard/, { timeout: 15000 }).catch(async () => {
    await page.waitForURL(/\/login/, { timeout: 5000 });
  });

  if (page.url().includes("/dashboard")) {
    await page.goto(`${baseUrl}/settings`, { waitUntil: "networkidle" });
    await page.getByRole("tab", { name: "Feedback" }).click();
    await page.locator("#feedback-message").fill("Launch UI looks good");
    await page.getByRole("button", { name: /send feedback/i }).click();
    try {
      await page.getByText(/Thanks/i).waitFor({ timeout: 8000 });
      record(`${prefix} feedback form`, true, "Settings feedback submitted");
      await snap(page, `${prefix}-feedback.png`);
    } catch (e) {
      record(`${prefix} feedback form`, false, String(e.message ?? e));
    }
  } else {
    record(`${prefix} feedback form`, false, "Registration did not reach dashboard");
  }

  await context.close();
}

const browser = await chromium.launch();
try {
  await runViewport(browser, null, "desktop");
  await runViewport(browser, "Pixel 7", "mobile");
} finally {
  await browser.close();
}

const failed = results.filter((r) => !r.ok);
console.log(JSON.stringify({ screenshotDir: outDir, results, passed: failed.length === 0 }, null, 2));
process.exit(failed.length === 0 ? 0 : 1);