import { resolutionFixtures } from "../fixtures/resolutionVideos";
import { previewVideo } from "../fixtures/previewVideo";
import { expect, test } from "@playwright/test";
async function openReview(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.locator("input[type=file]").setInputFiles({
    name: "staged.mp4",
    mimeType: "video/mp4",
    buffer: Buffer.from("UI fixture only"),
  });
  await page.getByRole("button", { name: "Start analysis" }).click();
  await expect(page.locator('summary[aria-label="Detections"]')).toBeVisible();
}
test("mock is explicit, uses canonical review and never exposes protected export", async ({
  page,
}) => {
  await openReview(page);
  await expect(
    page.getByRole("status").filter({ hasText: "Development mock only" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Keep uncertain mask" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Download protected video" }),
  ).toHaveCount(0);
  await page.screenshot({
    path: "test-results/p2-review-desktop.png",
    fullPage: true,
  });
});
test("required interval blocks completion and category-null mask is preserved", async ({
  page,
}) => {
  await openReview(page);
  await expect(
    page.getByRole("button", { name: "Mark review complete" }),
  ).toBeDisabled();
  await page.getByRole("button", { name: "Keep uncertain mask" }).click();
  await expect(
    page.getByRole("option", { name: /UNCERTAIN/ }).first(),
  ).toBeAttached();
});
test("mobile editor keeps video and timeline above the inspector without overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openReview(page);
  await page.getByRole("button", { name: "Add mask at playhead" }).click();
  await expect(
    page.getByRole("group", { name: "Selected mask" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  const viewport = await page.locator(".studio .stage").boundingBox();
  expect(viewport!.height).toBeLessThan(300);
  const tools = await page
    .getByRole("complementary", { name: "Tools" })
    .boundingBox();
  const timeline = await page
    .getByRole("region", { name: "Timeline" })
    .boundingBox();
  const review = await page
    .getByRole("complementary", { name: "Review" })
    .boundingBox();
  expect(viewport!.y).toBeLessThan(tools!.y);
  expect(tools!.y).toBeLessThan(timeline!.y);
  expect(timeline!.y).toBeLessThan(review!.y);
  const bars = await page
    .locator(".tl button.bar")
    .evaluateAll((elements) =>
      elements.map((element) => element.getBoundingClientRect().toJSON()),
    );
  expect(bars[0].bottom).toBeLessThanOrEqual(bars[1].top);
  await page.screenshot({
    path: "test-results/p2-review-mobile.png",
    fullPage: true,
  });
});
test("sample masking, video preview, replacement and removal remain local", async ({
  page,
}) => {
  await page.goto("/");
  const start = page.getByRole("button", { name: "Start analysis" });
  await expect(start).toBeDisabled();
  await page.getByRole("button", { name: "Preview masked example" }).click();
  await expect(
    page.getByRole("button", { name: "Show original example" }),
  ).toHaveAttribute("aria-pressed", "true");
  for (const action of ["Choose file", "Replace"]) {
    const chooser = page.waitForEvent("filechooser");
    await page.getByRole("button", { name: action }).click();
    const name = action + ".webm";
    await (
      await chooser
    ).setFiles({ name, mimeType: "video/webm", buffer: previewVideo });
    await expect(page.getByText(name)).toBeVisible();
    await expect(start).toBeEnabled();
    await expect(page.getByLabel("Selected video preview")).toBeVisible();
  }
  await page.screenshot({ path: "test-results/selected.png", fullPage: true });
  await page.getByRole("button", { name: "Remove file" }).click();
  await expect(start).toBeDisabled();
  await expect(page.locator("video")).toHaveCount(0);
});
test("upload, camera and Lab fit phone, tablet and laptop widths", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const route of ["/", "/camera", "/lab"]) {
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    for (const width of [1366, 1024, 768, 390, 320]) {
      await page.setViewportSize({ width, height: width === 1366 ? 700 : 844 });
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        route + " at " + width,
      ).toBe(true);
      if (width === 1366 || width === 390 || width === 768)
        await page.screenshot({
          path: "test-results/" + (route.slice(1) || "upload") + width + ".png",
          fullPage: true,
        });
    }
  }
});
test("timeline seeks, labels each candidate once and opens its review interval", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await openReview(page);
  await page.getByRole("button", { name: "Seek on timeline" }).click();
  await expect(page.getByRole("slider", { name: "Seek" })).toHaveValue(
    /^(49|50)[0-9]{2}$/,
  );
  await expect(page.locator(".stage svg text")).toHaveCount(2);
  await expect(page.locator(".diamond")).toHaveCount(2);
  await page.screenshot({
    path: "test-results/studio-tablet.png",
    fullPage: true,
    animations: "disabled",
  });
  await page.locator(".interval").click();
  await expect(
    page.getByRole("button", { name: "I checked this" }),
  ).toBeVisible();
  await expect(page.getByRole("slider", { name: "Seek" })).toHaveValue("2000");
});

test("upload accepts portrait Full HD and larger backend-supported dimensions", async ({
  page,
}) => {
  await page.goto("/");
  for (const [width, height] of [
    [1080, 1920],
    [2048, 1200],
  ]) {
    const bytes = Buffer.from(resolutionFixtures[width], "base64");
    await page.locator("input[type=file]").setInputFiles({
      name: `synthetic-${width}x${height}.webm`,
      mimeType: "video/webm",
      buffer: bytes,
    });
    await expect(
      page
        .getByRole("status")
        .filter({ hasText: new RegExp(`\\b${width}[×x]${height}\\b`) }),
    ).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: "Start analysis" }),
    ).toBeEnabled();
  }
  await page.getByRole("button", { name: "Start analysis" }).click();
  await expect(page.locator('summary[aria-label="Detections"]')).toBeVisible();
});
