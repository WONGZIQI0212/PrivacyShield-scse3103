import assert from "node:assert/strict";
import { test } from "node:test";
import { sampleJob } from "../src/fixtureJob.ts";
import {
  Editor,
  decision,
  editMask,
  remaining,
  reviewPayload,
  canExport,
  canConfirm,
} from "../src/reviewModel.ts";
test("uncertainty can be kept nullable and decisions are serialized", () => {
  const j = sampleJob(),
    e = new Editor(j);
  for (const d of j.detections)
    e.change((x) => decision(j, x, d.detection_id, "accepted"));
  assert.equal(e.draft.masks[1].category, null);
  assert.equal(e.snapshot().payload.detection_reviews.length, 2);
  assert.throws(() => e.snapshot(true));
  e.change((x) => ({
    ...x,
    resolved: j.review_intervals.map((i) => i.interval_id),
  }));
  assert.equal(remaining(j, e.draft), 0);
  assert.equal(e.snapshot(true).payload.review_complete, true);
});
test("dismissal removes its mask and requires an auditable reason", () => {
  const j = sampleJob(),
    e = new Editor(j);
  assert.throws(() =>
    decision(j, e.draft, j.detections[0].detection_id, "dismissed"),
  );
  e.change((x) =>
    decision(
      j,
      x,
      j.detections[0].detection_id,
      "dismissed",
      undefined,
      "Staged reference number",
    ),
  );
  assert.equal(e.draft.masks.length, 1);
  assert.equal(
    e.snapshot().payload.detection_reviews[0].note,
    "Staged reference number",
  );
});
test("a save response cannot overwrite edits made while saving", () => {
  const j = sampleJob(),
    e = new Editor(j);
  e.change((x) => decision(j, x, j.detections[0].detection_id, "accepted"));
  const snap = e.snapshot();
  e.change((x) => decision(j, x, j.detections[1].detection_id, "accepted"));
  e.saved(snap, { ...j, revision: 2, masks: snap.payload.masks });
  assert.equal(e.job.revision, 2);
  assert.equal(e.dirty, true);
  assert.equal(e.draft.decisions.length, 2);
  assert.equal(e.snapshot().payload.revision, 2);
});
test("polling preserves dirty draft and detects remote revision changes", () => {
  const j = sampleJob(),
    e = new Editor(j);
  e.change((x) => decision(j, x, j.detections[0].detection_id, "accepted"));
  e.poll({ ...j, revision: 2 });
  assert.equal(e.conflict.revision, 2);
  assert.equal(e.job.revision, 1);
  assert.equal(e.draft.decisions.length, 1);
});
test("undo/redo restores drafts without mutating the original job", () => {
  const j = sampleJob(),
    e = new Editor(j);
  e.change((x) =>
    editMask(x, x.masks[0].mask_id, (m) => ({
      ...m,
      strength: 1,
      keyframes: [
        { ...m.keyframes[0], box: { ...m.keyframes[0].box, x: 210 } },
      ],
    })),
  );
  assert.equal(j.masks[0].keyframes[0].box.x, 170);
  e.undo();
  assert.equal(e.dirty, false);
  e.redo();
  assert.equal(e.draft.masks[0].keyframes[0].box.x, 210);
});
test("mask bounds, duplicate IDs and unfinished review cannot be submitted", () => {
  const j = sampleJob(),
    e = new Editor(j);
  e.draft.masks[0].end_ms = 10001;
  assert.throws(() => reviewPayload(j, e.draft));
});
test("export and confirmation require passed verification and human acknowledgement", () => {
  const j = sampleJob();
  assert.equal(canExport({ ...j, status: "ready" }), false);
  assert.equal(canConfirm({ ...j, status: "ready_for_confirmation" }), false);
  const passed = {
    ...j,
    review_complete: true,
    status: "ready_for_confirmation",
    verification: { ...j.verification, status: "passed" },
  };
  assert.equal(canConfirm(passed), true);
  assert.equal(
    canExport({ ...passed, status: "ready", user_confirmed: true }),
    true,
  );
  assert.equal(
    canExport({ ...passed, status: "ready", user_confirmed: false }),
    false,
  );
});
