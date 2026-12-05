import { expect, test } from "@playwright/test";
async function ready(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
}
test("production PWA caches only the versioned static shell and real icons", async ({
  page,
}) => {
  await ready(page);
  const result = await page.evaluate(async () => {
    const m = await (await fetch("/manifest.webmanifest")).json();
    const icon = await createImageBitmap(
      await (await fetch(m.icons[0].src)).blob(),
    );
    const keys = await Promise.all(
      (await caches.keys()).map(async (name) => ({
        name,
        paths: (await (await caches.open(name)).keys()).map(
          (r) => new URL(r.url).pathname,
        ),
      })),
    );
    return { manifest: m, width: icon.width, keys };
  });
  expect(result.manifest.display).toBe("standalone");
  expect(result.width).toBe(192);
  expect(result.keys.some((k) => k.paths.includes("/index.html"))).toBe(true);
  for (const cache of result.keys)
    for (const path of cache.paths)
      expect(
        path.startsWith("/assets/") ||
          path.startsWith("/icons/") ||
          ["/index.html", "/manifest.webmanifest"].includes(path),
      ).toBe(true);
});
test("private API responses and media never enter the service-worker cache", async ({
  page,
}) => {
  await ready(page);
  await page.route("**/api/v1/**", (r) =>
    r.fulfill({
      json: { staged_private: "DO_NOT_CACHE_THIS_RESPONSE" },
      headers: { "Cache-Control": "public,max-age=3600" },
    }),
  );
  await page.route("**/private-video.webm", (r) =>
    r.fulfill({
      body: "STAGED_PRIVATE_VIDEO",
      contentType: "video/webm",
      headers: { "Cache-Control": "public,max-age=3600" },
    }),
  );
  const cached = await page.evaluate(async () => {
    await fetch("/api/v1/jobs/private", { cache: "no-store" });
    await fetch("/api/v1/evaluation/manifest", { cache: "no-store" });
    await fetch("/private-video.webm", {
      headers: { Range: "bytes=0-10" },
      cache: "no-store",
    });
    const requests = (
      await Promise.all(
        (await caches.keys()).map(async (key) =>
          (await (await caches.open(key)).keys()).map((r) => r.url),
        ),
      )
    ).flat();
    return requests;
  });
  expect(
    cached.some(
      (url) => url.includes("/api/") || url.includes("private-video"),
    ),
  ).toBe(false);
});
test("offline navigation loads the shell and states that analysis is unavailable", async ({
  page,
  context,
}) => {
  await ready(page);
  await context.setOffline(true);
  await page.goto("/camera");
  await expect(
    page.getByRole("heading", { name: "Live Camera", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Offline shell only.", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("status").filter({ hasText: "Camera:" }),
  ).toContainText("off");
  await context.setOffline(false);
});
