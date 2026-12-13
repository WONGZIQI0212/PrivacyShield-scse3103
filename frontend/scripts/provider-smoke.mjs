// Real browser, Vite proxy, session cookie, FastAPI, model inference and SQLite.
import { chromium, expect } from "@playwright/test";
import { createServer } from "vite";
import assert from "node:assert/strict";

const [port, file] = process.argv.slice(2);
assert(Number.isInteger(+port) && +port > 0 && +port <= 65535);
process.env.VITE_API_TARGET = "http://127.0.0.1:" + port;
const server = await createServer({ server: { host: "127.0.0.1", port: 5173, strictPort: true } });
let browser;
try {
  await server.listen();
  browser = await chromium.launch({ channel: process.env.PW_CHANNEL || "msedge", headless: true });
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("response", (r) => {
    if (r.status() >= 400) console.error(r.request().method(), r.status(), new URL(r.url()).pathname);
  });
  await page.goto("http://127.0.0.1:5173");
  await page.locator("input[type=file]").setInputFiles(file);
  const upload = page.waitForResponse((r) => r.request().method() === "POST" && r.url().endsWith("/jobs"));
  await page.getByRole("button", { name: "Start analysis" }).click();
  const response = await upload;
  assert.equal(response.status(), 201, await response.text());
  const id = (await response.json()).job_id;
  const url = "/api/v1/jobs/" + id;
  await page.waitForURL("**/jobs/" + id + "/review", { timeout: 180000 });
  await expect(page.locator('summary[aria-label="Detections"]')).toBeVisible();
  await expect.poll(() => page.locator("video").first().evaluate(v => v.readyState)).toBeGreaterThan(0);
  const read = () => page.evaluate(async path => (await fetch(path)).json(), url);
  const first = await read();
  assert(first.masks.length > 0 && first.analysis.methods_used.includes("hybrid"));
  await page.getByRole("button", { name: "Add mask at playhead" }).click();
  const saved = page.waitForResponse((r) => r.request().method() === "PUT" && r.url().endsWith("/review"));
  await page.getByRole("button", { name: "Save", exact: true }).click();
  const result = await saved;
  assert.equal(result.status(), 200, await result.text());
  await page.reload();
  await expect(page.locator('summary[aria-label="Detections"]')).toBeVisible();
  const restored = await read();
  assert.equal(restored.revision, first.revision + 1);
  assert.equal(restored.masks.length, first.masks.length + 1);
  assert.equal(await page.evaluate(async path => (await fetch(path + "/export")).status, url), 409);
  assert.equal(await page.evaluate(async path => (await fetch(path, {method: "DELETE"})).status, url), 204);
  assert.deepEqual(errors, []);
  console.log("PASS: VP8 upload, real hybrid analysis, source decoding, editing, reload, export block, deletion.");
} finally {
  await browser?.close();
  await server.close();
}
