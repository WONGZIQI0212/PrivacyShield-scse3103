import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { jobSchema, healthSchema, apiErrorSchema, reviewSchema } from "../src/contracts.ts";
import { initialDraft, decision, reviewPayload } from "../src/reviewModel.ts";

const fixture = JSON.parse(readFileSync(new URL("../../shared/fixtures/design.json", import.meta.url), "utf8"));

test("P3 fixture round-trips a nullable uncertain mask through the P2 editor", () => {
  const job = jobSchema.parse(fixture.job);
  const draft = decision(job, initialDraft(job), job.detections[0].detection_id, "accepted", null);
  draft.resolved = job.review_intervals.map(i => i.interval_id);
  assert.deepEqual(reviewPayload(job, draft, true), reviewSchema.parse(fixture.review));
  const saved = jobSchema.parse(fixture.saved);
  assert.equal(saved.revision, job.revision + 1);
  assert.equal(saved.masks[0].category, null);
  assert.equal(saved.user_confirmed, false);
  assert.equal(healthSchema.parse(fixture.health).ml_ready, false);
  assert.equal(apiErrorSchema.parse(fixture.conflict.error).code, "REVISION_CONFLICT");
});
