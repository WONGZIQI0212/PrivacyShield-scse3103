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
