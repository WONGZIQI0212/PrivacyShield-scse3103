import { expect, test, type Page } from '@playwright/test';

const id = '10000000-0000-4000-8000-000000000001';
const detectionId = '20000000-0000-4000-8000-000000000001';
const box = { x: 200, y: 200, width: 200, height: 60 };
function canonicalJob() {
  return {
    schema_version: 3, job_id: id, status: 'review_required', progress: 1, revision: 1, review_complete: false, user_confirmed: false,
    video: { width: 1280, height: 720, duration_ms: 10000, fps_nominal: 30, variable_frame_rate: false, has_audio: false,
      audio_preservation: 'not_present', container: 'mp4', video_codec: 'h264', rotation_applied: true },
    detections: [{ detection_id: detectionId, track_id: null, category: 'PHONE', proposed_category: 'PHONE', confidence: 0.8,
      method: 'hybrid', box, start_ms: 1000, end_ms: 7000, evidence: [{ code: 'CUE_PHONE_EN', strength: 'strong', polarity: 'positive', detail: 'phone_label' }],
      review_status: 'unreviewed', text_preview: null, needs_review: true }],
    masks: [{ mask_id: '30000000-0000-4000-8000-000000000001', source_detection_id: detectionId, track_id: null,
      category: 'PHONE', proposed_category: 'PHONE', style: 'solid', strength: 1, start_ms: 1000, end_ms: 7000,
      keyframes: [{ time_ms: 1000, box, source: 'detected' }], review_status: 'unreviewed' }],
    tracks: [], review_intervals: [], capture_events: [],
    analysis: { completed_with_candidates: 1, completed_empty: 0, low_quality: 0, skipped: 0, failed: 0, rules_fallback: 0,
      unscanned_intervals: 0, methods_used: ['hybrid'], engines_used: ['rapidocr'], warnings: [] },
    verification: { status: 'not_run', checked_frame_count: 0, checked_interval_count: 0, issues: [], method_versions: {},
      started_at: null, finished_at: null, limitations: [] },
    error: null, created_at: new Date().toISOString(), expires_at: new Date(Date.now() + 86400000).toISOString(),
  };
}

async function serve(page: Page, incompatible = false) {
  const requests: Record<string, unknown>[] = [];
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/session')) return route.fulfill({ json: { session_ready: true } });
    if (path === '/api/v1/jobs') return route.fulfill({ status: 201, json: { job_id: id, status: 'queued' } });
    if (path.endsWith('/source')) return route.fulfill({ status: 404 });
    if (path.endsWith('/review')) {
      requests.push(route.request().postDataJSON());
      return route.fulfill({ status: 422, json: { error: { code: 'INVALID_MASK', message: 'Contract v3 requires detection_reviews.', retryable: false, request_id: crypto.randomUUID() } } });
    }
    return route.fulfill({ json: { ...canonicalJob(), schema_version: incompatible ? 99 : 3 } });
  });
  await page.goto('/');
  await page.locator('input[type=file]').setInputFiles({ name: 'staged.mp4', mimeType: 'video/mp4', buffer: Buffer.from('API adapter test only; not a real video') });
  await page.getByRole('button', { name: 'Start analysis' }).click();
  await expect(page.getByRole('heading', { name: 'AI Detections' })).toBeVisible();
  return requests;
}

test('observation: real HTTP review adapter omits mandatory v3 detection decisions', async ({ page }) => {
  const requests = await serve(page);
  await page.getByRole('button', { name: 'Accept', exact: true }).click();
  await page.getByRole('button', { name: 'Save (unsaved changes)', exact: true }).click();
  await expect.poll(() => requests.length).toBe(1);
  expect(requests[0]).not.toHaveProperty('detection_reviews');
  await expect(page.getByRole('status').filter({ hasText: 'Contract v3 requires detection_reviews' })).toBeVisible();
});

test('observation: incompatible schema versions are not rejected at the HTTP boundary', async ({ page }) => {
  await serve(page, true);
  await expect(page.getByRole('heading', { name: 'AI Detections' })).toBeVisible();
  await expect(page.getByText('CONTRACT_VERSION_MISMATCH')).toHaveCount(0);
});
