import { type Page } from "@playwright/test";
import { sampleJob, sampleId } from "../../src/fixtureJob";
import type { Job, Review } from "../../src/contracts";
export { sampleId };
export async function backend(page: Page) {
  const state: {
    job: Job;
    saves: Review[];
    conflict: boolean;
    incompatible: boolean;
    saveGate: Promise<void> | null;
    report: unknown;
    confirms: number;
    renders: number;
  } = {
    job: sampleJob(),
    saves: [],
    conflict: false,
    incompatible: false,
    saveGate: null,
    report: null,
    confirms: 0,
    renders: 0,
  };
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname,
      method = route.request().method(),
      json = (value: unknown, status = 200) =>
        route.fulfill({ status, json: value });
    const fail = (code: string, message: string, status: number) =>
      json(
        {
          error: {
            code,
            message,
            retryable: false,
            request_id: crypto.randomUUID(),
          },
        },
        status,
      );
    if (path.endsWith("/health"))
      return json({
        status: "ready",
        contract_version: 3,
        easyocr_ready: true,
        rapidocr_ready: true,
        ml_ready: true,
        ffmpeg_ready: true,
      });
    if (path.endsWith("/session")) return json({ session_ready: true });
    if (path === "/api/v1/jobs")
      return json({ job_id: sampleId, status: "queued" }, 201);
    if (path.endsWith("/source") || path.endsWith("/rendered-preview"))
      return route.fulfill({ status: 404, body: "" });
    if (path.endsWith("/review")) {
      const body = route.request().postDataJSON() as Review;
      state.saves.push(body);
      if (state.saveGate) await state.saveGate;
      if (state.conflict)
        return fail("REVISION_CONFLICT", "Server revision changed.", 409);
      if (!body.detection_reviews)
        return fail("INVALID_MASK", "Missing detection decisions.", 422);
      state.job = {
        ...state.job,
        revision: state.job.revision + 1,
        masks: body.masks,
        review_complete: body.review_complete,
        user_confirmed: false,
        verification: { ...state.job.verification, status: "not_run" },
        detections: state.job.detections.map((d) => ({
          ...d,
          review_status:
            body.detection_reviews.find(
              (r) => r.detection_id === d.detection_id,
            )?.decision ?? "unreviewed",
        })),
        review_intervals: state.job.review_intervals.map((i) => ({
          ...i,
          resolved: body.resolved_interval_ids.includes(i.interval_id),
        })),
      };
      return json({ revision: state.job.revision, job: state.job });
    }
    if (path.endsWith("/render")) {
      state.renders++;
      return json(state.job, 202);
    }
    if (path.endsWith("/confirm")) {
      state.confirms++;
      state.job = { ...state.job, status: "ready", user_confirmed: true };
      return json(state.job);
    }
    if (path.endsWith("/verification")) return json(state.job.verification);
    if (path.endsWith("/report"))
      return state.report
        ? json(state.report)
        : fail("BACKEND_REQUIRED", "No real report supplied.", 503);
    if (method === "DELETE") {
      state.job = { ...state.job, status: "cancelled" };
      return route.fulfill({ status: 204 });
    }
    if (path === "/api/v1/evaluation/manifest")
      return json({ schema_version: 3, artifacts: [] });
    return json(
      state.incompatible ? { ...state.job, schema_version: 99 } : state.job,
    );
  });
  return state;
}
