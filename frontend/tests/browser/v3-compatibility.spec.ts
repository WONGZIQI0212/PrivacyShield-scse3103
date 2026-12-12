import { expect, test } from "@playwright/test";
import { backend, sampleId } from "./helpers";
import { previewVideo } from "../fixtures/previewVideo";
test("unknown schema is rejected before opening review", async ({ page }) => {
  const state = await backend(page);
  state.incompatible = true;
  await page.goto(`/jobs/${sampleId}/review`);
  await expect(
    page.getByText(/Response does not match contract v3/),
  ).toBeVisible();
  await expect(page.locator('summary[aria-label="Detections"]')).toHaveCount(0);
});
test("review submits explicit v3 decisions and keeps uncertain masks nullable", async ({
  page,
}) => {
  const state = await backend(page);
  await page.goto(`/jobs/${sampleId}/review`);
  await page.getByRole("button", { name: "Accept", exact: true }).click();
  await page.getByRole("button", { name: "Keep uncertain mask" }).click();
  await page.locator("summary").filter({ hasText: "Review intervals" }).click();
  await page.getByRole("button", { name: "I checked this" }).click();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect.poll(() => state.saves.length).toBe(1);
  expect(state.saves[0].detection_reviews).toHaveLength(2);
  expect(state.saves[0].masks[1].category).toBeNull();
  await expect(
    page.getByRole("button", { name: "Mark review complete" }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Mark review complete" }).click();
  await expect.poll(() => state.saves.length).toBe(2);
  expect(state.saves[1].review_complete).toBe(true);
  await expect(
    page.locator('.workflow-steps [aria-current="step"]'),
  ).toContainText("Render & verify");
});
test("revision conflict preserves draft until explicit discard", async ({
  page,
}) => {
  const state = await backend(page);
  state.conflict = true;
  await page.goto(`/jobs/${sampleId}/review`);
  await page.getByRole("button", { name: "Add mask at playhead" }).click();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Revision conflict" }),
  ).toBeVisible();
  await expect(page.getByRole("option", { name: /Mask 3/ })).toBeAttached();
  await page
    .getByRole("button", { name: "Discard draft and reload latest" })
    .click();
  await expect(page.getByRole("option", { name: /Mask 3/ })).toHaveCount(0);
});
test("edits during saving survive the response and use the returned revision", async ({
  page,
}) => {
  const state = await backend(page);
  let release!: () => void;
  state.saveGate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.goto(`/jobs/${sampleId}/review`);
  await page.getByRole("button", { name: "Add mask at playhead" }).click();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect.poll(() => state.saves.length).toBe(1);
  await page.getByRole("button", { name: "Add mask at playhead" }).click();
  release();
  await expect(page.getByRole("option", { name: /Mask 4/ })).toBeAttached();
  await expect(
    page.getByRole("button", { name: "Save", exact: true }),
  ).toBeEnabled();
  await page.waitForTimeout(1100);
  await expect(page.getByRole("option", { name: /Mask 4/ })).toBeAttached();
});
test("unsaved navigation is guarded, including a return to upload", async ({
  page,
}) => {
  await backend(page);
  await page.goto(`/jobs/${sampleId}/review`);
  await page.getByRole("button", { name: "Add mask at playhead" }).click();
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  await expect(
    page.getByRole("alertdialog", { name: "Unsaved work" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Keep working" }).click();
  await expect(page).toHaveURL(/review$/);
});
test("invalid upload is rejected before a job can be created", async ({
  page,
}) => {
  await backend(page);
  await page.goto("/");
  await page.locator("input[type=file]").setInputFiles({
    name: "notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("x"),
  });
  await expect(page.getByRole("alert")).toContainText("Choose MP4 or WebM");
  await expect(
    page.getByRole("button", { name: "Start analysis" }),
  ).toBeDisabled();
});
test("rendered preview inspection and explicit confirmation precede export", async ({
  page,
}) => {
  const state = await backend(page),
    video = previewVideo;
  state.job = {
    ...state.job,
    review_complete: true,
    detections: state.job.detections.map((d) => ({
      ...d,
      review_status: "accepted",
    })),
    masks: state.job.masks.map((m) => ({ ...m, review_status: "accepted" })),
    review_intervals: state.job.review_intervals.map((i) => ({
      ...i,
      resolved: true,
    })),
  };
  await page.route("**/rendered-preview", (r) =>
    r.fulfill({ contentType: "video/webm", body: video }),
  );
  await page.route("**/render", (r) => {
    state.renders++;
    state.job = {
      ...state.job,
      status: "ready_for_confirmation",
      verification: {
        ...state.job.verification,
        status: "passed",
        finished_at: new Date().toISOString(),
      },
    };
    return r.fulfill({ status: 202, json: state.job });
  });
  await page.goto(`/jobs/${sampleId}/review`);
  await page.getByRole("button", { name: "Render", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Confirm reviewed output" }),
  ).toBeDisabled();
  await page
    .getByRole("checkbox", { name: /I inspected this rendered output/ })
    .check();
  await page.getByRole("button", { name: "Confirm reviewed output" }).click();
  await expect(
    page.getByRole("link", { name: "Download protected video" }),
  ).toBeVisible();
  expect(state.confirms).toBe(1);
  await expect(
    page.locator('.workflow-steps [aria-current="step"]'),
  ).toContainText("Download");
});
test("verification failure never enables confirmation or download", async ({
  page,
}) => {
  const state = await backend(page);
  state.job = {
    ...state.job,
    status: "verification_review",
    verification: { ...state.job.verification, status: "failed" },
  };
  await page.goto(`/jobs/${sampleId}/review`);
  await expect(page.getByText(/failed technically/)).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Confirm reviewed output" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("link", { name: "Download protected video" }),
  ).toHaveCount(0);
});
test("false-positive resolution sends its note and returns to re-verification", async ({
  page,
}) => {
  const state = await backend(page),
    issueId = crypto.randomUUID();
  state.job = {
    ...state.job,
    status: "verification_review",
    verification: {
      ...state.job.verification,
      status: "needs_review",
      issues: [
        {
          issue_id: issueId,
          start_ms: 1000,
          end_ms: 2000,
          category: "PHONE",
          proposed_category: "PHONE",
          box: { x: 20, y: 20, width: 100, height: 40 },
          reason: "residual_ocr",
          confidence: 0.5,
          resolved: false,
        },
      ],
    },
  };
  let disposition: unknown;
  await page.route("**/verification/resolve", (r) => {
    disposition = r.request().postDataJSON();
    state.job = {
      ...state.job,
      status: "review_required",
      revision: 2,
      verification: { ...state.job.verification, status: "not_run" },
    };
    return r.fulfill({ json: state.job });
  });
  await page.goto(`/jobs/${sampleId}/review`);
  await page
    .getByLabel("Issue disposition note")
    .fill("Staged public reference, manually inspected");
  await page
    .getByRole("button", { name: "Record false positive and reverify" })
    .click();
  await expect
    .poll(() => disposition)
    .toMatchObject({
      revision: 1,
      issue_ids: [issueId],
      action: "dismiss_false_positive",
      note: "Staged public reference, manually inspected",
    });
  await expect(
    page.getByRole("link", { name: "Download protected video" }),
  ).toHaveCount(0);
});
test("keyboard controls add a mask and edit keyframes without canvas dragging", async ({
  page,
}) => {
  await backend(page);
  await page.goto(`/jobs/${sampleId}/review`);
  await page.getByRole("button", { name: "Add mask at playhead" }).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("slider", { name: "Seek", exact: true }).focus();
  await page.keyboard.press("ArrowRight");
  await page.getByRole("button", { name: "Add keyframe at playhead" }).click();
  await expect(page.getByLabel("Keyframe 2 time (ms)")).toBeVisible();
  await page.getByLabel("Keyframe 2 time (ms)").fill("1500");
  await page.getByRole("button", { name: "Remove keyframe 2" }).click();
  await expect(page.getByLabel("Keyframe 2 time (ms)")).toHaveCount(0);
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expect(page.getByLabel("Keyframe 2 time (ms)")).toBeVisible();
});
test("report presents canonical counts, methods and actual timings without claiming accuracy", async ({
  page,
}) => {
  const state = await backend(page),
    j = state.job;
  state.report = {
    schema_version: 3,
    job_id: sampleId,
    generated_at: "2026-12-05T00:00:00Z",
    input_video: { duration_ms: 10000, width: 1280, height: 720 },
    audio_preservation: "not_present",
    counts: {
      phone_detections: 1,
      address_detections: 0,
      uncertain_candidates: 1,
      applied_masks: 2,
      reviewed_regions: 2,
      unresolved_risks: 1,
      reviewed_false_positives: 0,
    },
    method_versions: { ocr: "test-rapid" },
    verification: j.verification,
    user_review_complete: false,
    user_confirmed: false,
    timeline: {
      analysis_started_at: null,
      analysis_finished_at: null,
      render_finished_at: null,
      verification_finished_at: null,
    },
    processing_ms: { analysis: 123, render: 0, verification: 0 },
    limitations: ["Staged report fixture only"],
  };
  await page.goto(`/jobs/${sampleId}/report`);
  await expect(page.getByText(/Phone detections: 1/)).toBeVisible();
  await expect(page.getByText(/Analysis: 123 ms/)).toBeVisible();
  await expect(page.getByText("Staged report fixture only")).toBeVisible();
  await expect(
    page.getByText("Counts are not accuracy.", { exact: false }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/report.png",
    animations: "disabled",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
