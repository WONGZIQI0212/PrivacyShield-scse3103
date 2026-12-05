import assert from "node:assert/strict";
import { test } from "node:test";
import {
  jobSchema,
  liveResultSchema,
  evaluationManifestSchema,
  metricSchema,
} from "../src/contracts.ts";
import { sampleJob } from "../src/fixtureJob.ts";
import { response, HttpApi } from "../src/http.ts";
test("contract v3 rejects incompatible schema, state and source bounds", () => {
  const j = sampleJob();
  assert.equal(jobSchema.safeParse({ ...j, schema_version: 1 }).success, false);
  assert.equal(
    jobSchema.safeParse({ ...j, status: "detecting" }).success,
    false,
  );
  j.masks[0].keyframes[0].box.x = 1280;
  assert.equal(jobSchema.safeParse(j).success, false);
});
test("uncertain mask retains nullable category and all canonical fields", () => {
  const j = jobSchema.parse(sampleJob());
  assert.equal(j.masks[1].category, null);
  assert.equal(j.masks[1].strength, 1);
  assert.equal(j.detections[1].category, "UNCERTAIN");
});
test("manifest accepts canonical pending results and rejects internal experiments key", () => {
  assert.equal(
    evaluationManifestSchema.safeParse({
      schema_version: 3,
      artifacts: [
        {
          experiment_id: "x",
          status: "pending",
          artifact_id: null,
          created_at: null,
          dataset_version: null,
        },
      ],
    }).success,
    true,
  );
  assert.equal(
    evaluationManifestSchema.safeParse({ schema_version: 3, experiments: [] })
      .success,
    false,
  );
});
test("undefined metric remains null and invalid denominators are rejected", () => {
  const m = {
    tp: 0,
    fp: 0,
    fn: 0,
    precision_denominator: 0,
    recall_denominator: 0,
    precision: null,
    recall: null,
    f1: null,
  };
  assert.deepEqual(metricSchema.parse(m), m);
  assert.equal(metricSchema.safeParse({ ...m, precision: 0 }).success, false);
});
test("HTTP client preserves server error codes without accepting malformed success", async () => {
  await assert.rejects(
    response(new Response("{}"), jobSchema),
    (e) => e.code === "CONTRACT_VERSION_MISMATCH",
  );
  await assert.rejects(
    response(
      new Response(
        JSON.stringify({
          error: {
            code: "REVISION_CONFLICT",
            message: "Revision changed",
            retryable: false,
            request_id: crypto.randomUUID(),
          },
        }),
        { status: 409 },
      ),
      jobSchema,
    ),
    (e) => e.code === "REVISION_CONFLICT" && e.status === 409,
  );
});
test("live result validates frame bounds, scan status and coverage", () => {
  const scan = {
    status: "skipped",
    coverage: "unscanned",
    requested_method: "hybrid",
    actual_method: null,
    ocr_engine: null,
    model_version: null,
    rules_version: null,
    processing_ms: 0,
    fallback_used: false,
    warnings: ["FRAME_DROPPED"],
  };
  assert.equal(
    liveResultSchema.parse({
      type: "result",
      seq: 1,
      frame_width: 1280,
      frame_height: 720,
      detections: [],
      scan,
    }).scan.status,
    "skipped",
  );
  assert.equal(
    liveResultSchema.safeParse({
      type: "result",
      seq: 1,
      frame_width: 1280,
      frame_height: 720,
      detections: [],
      scan: { ...scan, status: "safe" },
    }).success,
    false,
  );
});
test("HTTP response identity must match the requested job", async (t) => {
  const j = sampleJob();
  t.mock.method(
    globalThis,
    "fetch",
    async () =>
      new Response(JSON.stringify({ ...j, job_id: crypto.randomUUID() })),
  );
  await assert.rejects(
    new HttpApi().job(j.job_id),
    (e) => e.code === "CONTRACT_VERSION_MISMATCH",
  );
});
test("ready cannot bypass verification or explicit confirmation", () => {
  const j = sampleJob();
  assert.equal(
    jobSchema.safeParse({ ...j, status: "ready", review_complete: true })
      .success,
    false,
  );
  assert.equal(
    jobSchema.safeParse({
      ...j,
      status: "ready_for_confirmation",
      review_complete: true,
    }).success,
    false,
  );
});
