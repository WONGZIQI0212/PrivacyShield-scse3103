import assert from "node:assert/strict";
import { test } from "node:test";
import {
  CaptureRecorder,
  recordingMime,
  riskOffset,
} from "../src/recording.ts";
test("recording chooses a supported codec and reports unsupported browsers", () => {
  assert.equal(
    recordingMime((m) => m === "video/mp4"),
    "video/mp4",
  );
  assert.equal(
    recordingMime(() => false),
    null,
  );
});
test("risk timestamps use frame capture time, never delayed receipt time", () => {
  assert.equal(riskOffset(1000, null, 1250), 250);
  assert.equal(riskOffset(1000, 2000, 999), null);
  assert.equal(riskOffset(1000, 2000, 2000), null);
  assert.equal(riskOffset(1000, 2000, 1750), 750);
});
test("recording freezes valid capture events, including delayed responses before submission", (t) => {
  let now = 1000,
    complete;
  class Fake {
    static isTypeSupported() {
      return true;
    }
    state = "inactive";
    mimeType = "video/webm";
    start() {
      this.state = "recording";
    }
    stop() {
      this.state = "inactive";
      this.ondataavailable({ data: new Blob(["fake encoded chunk"]) });
      this.onstop();
    }
  }
  t.mock.method(performance, "now", () => now);
  const previous = globalThis.MediaRecorder;
  globalThis.MediaRecorder = Fake;
  try {
    const recording = new CaptureRecorder(
      {},
      {
        onTick() {},
        onError(message) {
          throw new Error(message);
        },
        onComplete(file, duration) {
          complete = { file, duration };
        },
      },
    );
    recording.start();
    const d = {
      category: "UNCERTAIN",
      proposed_category: null,
      confidence: 0.4,
      box: { x: 0, y: 0, width: 100, height: 40 },
      evidence: [],
    };
    recording.risk(d, 900, 1);
    now = 2000;
    recording.stop();
    recording.risk(d, 1500, 2);
    const events = recording.freeze();
    assert.equal(events.length, 1);
    assert.equal(events[0].recording_time_ms, 500);
    assert.equal(events[0].category, "UNCERTAIN");
    assert.equal(complete.duration, 1000);
    assert.ok(complete.file.size > 0);
    recording.risk({ ...d, box: { ...d.box, x: 200 } }, 1800, 3);
    assert.equal(recording.freeze().length, 1);
    recording.dispose();
  } finally {
    globalThis.MediaRecorder = previous;
  }
});
