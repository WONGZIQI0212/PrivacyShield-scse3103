import type { Api } from "./http";
import { RequestError } from "./http";
import { jobSchema, reviewSchema, type Job } from "./contracts";
import { sampleJob } from "./fixtureJob";
import { remaining } from "./reviewModel";
import { setMockSource } from "./api";
const fail = (code: string, message: string, status = 409): never => {
  throw new RequestError(code, message, status, crypto.randomUUID());
};
export function createMock(): Api {
  let job: Job | null = null;
  const get = (id: string) => {
    if (!job || job.job_id !== id)
      fail("JOB_NOT_FOUND", "Mock job does not exist.", 404);
    return job!;
  };
  return {
    health: async () => ({
      status: "development_fixture",
      contract_version: 3,
      easyocr_ready: false,
      rapidocr_ready: false,
      ml_ready: false,
      ffmpeg_ready: false,
    }),
    session: async () => {},
    upload: async (file, options) => {
      if (options?.signal?.aborted)
        throw new DOMException("Stopped", "AbortError");
      job = sampleJob();
      job.capture_events = options?.capture_events ?? [];
      setMockSource(file);
      return job.job_id;
    },
    job: async (id) => structuredClone(get(id)),
    save: async (id, body) => {
      const j = get(id);
      const r = reviewSchema.parse(body);
      if (r.revision !== j.revision)
        fail("REVISION_CONFLICT", "Mock revision changed.");
      if (
        r.review_complete &&
        remaining(j, {
          masks: r.masks,
          decisions: r.detection_reviews,
          resolved: r.resolved_interval_ids,
        })
      )
        fail("REVIEW_REQUIRED", "Mandatory review remains.");
      job = jobSchema.parse({
        ...j,
        revision: j.revision + 1,
        masks: r.masks,
        review_complete: r.review_complete,
        user_confirmed: false,
        verification: { ...j.verification, status: "not_run", issues: [] },
        detections: j.detections.map((d) => ({
          ...d,
          review_status:
            r.detection_reviews.find((x) => x.detection_id === d.detection_id)
              ?.decision ?? "unreviewed",
          needs_review: !r.detection_reviews.some(
            (x) => x.detection_id === d.detection_id,
          ),
        })),
        review_intervals: j.review_intervals.map((i) => ({
          ...i,
          resolved: r.resolved_interval_ids.includes(i.interval_id),
        })),
      });
      return { revision: job.revision, job: structuredClone(job) };
    },
    render: async () =>
      fail(
        "BACKEND_REQUIRED",
        "Mock mode does not render, verify or export video. Connect P3’s backend.",
        503,
      ),
    verification: async (id) => structuredClone(get(id).verification),
    resolve: async () =>
      fail("BACKEND_REQUIRED", "Verification requires the real backend.", 503),
    confirm: async () =>
      fail(
        "BACKEND_REQUIRED",
        "Confirmation requires verified rendered output.",
        503,
      ),
    report: async () =>
      fail(
        "BACKEND_REQUIRED",
        "No measured report is available in development fixtures.",
        503,
      ),
    manifest: async () => ({
      schema_version: 3,
      artifacts: [
        "baseline_format_rules",
        "ml_hybrid",
        "ocr_easy_rapid",
        "preprocess_ablation",
        "spatial_ablation",
        "tracking_ablation",
        "sampling_ablation",
        "verification_cases",
        "robustness_slices",
      ].map((experiment_id) => ({
        experiment_id,
        status: "pending" as const,
        artifact_id: null,
        created_at: null,
        dataset_version: null,
      })),
    }),
    artifact: async () =>
      fail("ARTIFACT_NOT_FOUND", "No measured fixture artifacts.", 404),
    cancel: async (id) => {
      get(id);
      job = null;
      setMockSource();
    },
  };
}
