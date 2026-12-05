import { expect, test } from '@playwright/test';

// These tests document this imported prototype's observed behaviour.
// Passing an observation test does not establish contract-v3 compliance.
async function openReview(page: import('@playwright/test').Page) {
  await page.goto('/');
  await page.locator('input[type=file]').setInputFiles({ name: 'staged-ui-only.mp4', mimeType: 'video/mp4', buffer: Buffer.from('not a real video; explicit development mock') });
  await page.getByRole('button', { name: 'Start analysis' }).click();
  await expect(page.getByRole('heading', { name: 'AI Detections' })).toBeVisible();
}

test('mock mode is visibly identified as artificial on upload and review', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('status')).toContainText('Development mock only');
  await openReview(page);
  await expect(page.getByText('No video source.', { exact: false })).toBeVisible();
  await page.screenshot({ path: 'test-results/import-review-desktop.png', fullPage: true });
});

test('review intervals block completion until the user takes action', async ({ page }) => {
  await openReview(page);
  await expect(page.getByRole('button', { name: 'Mark review complete' })).toBeDisabled();
  await expect(page.getByRole('heading', { name: 'Review queue (2 open)' })).toBeVisible();
});

test('observation: uncertainty cannot be retained as a category-null mask', async ({ page }) => {
  await openReview(page);
  const row = page.locator('li').filter({ has: page.getByRole('button', { name: 'Mask as phone', exact: true }) });
  await expect(row.getByRole('button', { name: 'Mask as phone', exact: true })).toBeVisible();
  await expect(row.getByRole('button', { name: 'Mask as address', exact: true })).toBeVisible();
  await expect(row.getByRole('button', { name: /keep.*uncertain|keep.*unresolved/i })).toHaveCount(0);
});

test('observation: mock permits ready/download with verification not run', async ({ page }) => {
  await openReview(page);
  for (const button of await page.getByRole('button', { name: 'Accept', exact: true }).all()) await button.click();
  await page.getByRole('button', { name: 'Mask as phone', exact: true }).click();
  for (const button of await page.getByRole('button', { name: 'I checked this', exact: true }).all()) await button.click();
  await page.getByRole('button', { name: 'Save (unsaved changes)', exact: true }).click();
  await page.getByRole('button', { name: 'Mark review complete' }).click();
  await page.getByRole('button', { name: 'Render', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Download protected video' })).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'Status: ' })).toContainText('Not automatically checked');
});

test('observation: preview and numeric controls fit a phone viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openReview(page);
  await page.getByRole('button', { name: /PHONE.*High/ }).click();
  await expect(page.getByRole('group', { name: 'Selected mask' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: 'test-results/import-review-mobile.png', fullPage: true });
});
