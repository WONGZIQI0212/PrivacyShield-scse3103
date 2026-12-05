import assert from "node:assert/strict";
import { test } from "node:test";
import {
  fit,
  toDisplay,
  toOriginal,
  clipBox,
  boxAt,
  setBoxAt,
} from "../src/coords.ts";

test("original pixels round-trip through wide, tall and phone letterboxed stages", () => {
  const original = { x: 210, y: 153, width: 390, height: 85 };
  for (const [cw, ch] of [
    [960, 540],
    [960, 800],
    [390, 844],
    [1600, 600],
  ]) {
    const stage = { vw: 1920, vh: 1080, cw, ch };
    assert.deepEqual(toOriginal(toDisplay(original, stage), stage), original);
  }
});

test("fit accounts for letterbox content offsets", () => {
  assert.deepEqual(fit({ vw: 1920, vh: 1080, cw: 960, ch: 800 }), {
    scale: 0.5,
    ox: 0,
    oy: 130,
  });
});

test("boxes are clipped to the oriented frame with positive integer dimensions", () => {
  const clipped = clipBox(
    { x: -12.4, y: 1000, width: 5000, height: -4 },
    1280,
    720,
  );
  assert.deepEqual(clipped, { x: 0, y: 719, width: 1280, height: 1 });
});

const mask = {
  mask_id: "m",
  source_detection_id: null,
  category: "PHONE",
  style: "solid",
  start_ms: 1000,
  end_ms: 4000,
  review_status: "unreviewed",
  keyframes: [
    { time_ms: 1000, box: { x: 0, y: 0, width: 100, height: 50 } },
    { time_ms: 3000, box: { x: 200, y: 100, width: 100, height: 50 } },
  ],
};

test("mask intervals are half-open and keyframe positions interpolate linearly", () => {
  assert.equal(boxAt(mask, 999), null);
  assert.deepEqual(boxAt(mask, 2000), {
    x: 100,
    y: 50,
    width: 100,
    height: 50,
  });
  assert.deepEqual(boxAt(mask, 3999), mask.keyframes[1].box);
  assert.equal(boxAt(mask, 4000), null);
});

test("a moving mask edit adds a sorted keyframe without mutating the original", () => {
  const next = setBoxAt(mask, 2000, { x: 50, y: 50, width: 100, height: 50 });
  assert.equal(mask.keyframes.length, 2);
  assert.deepEqual(
    next.keyframes.map((k) => k.time_ms),
    [1000, 2000, 3000],
  );
  assert.equal(next.review_status, "edited");
});

test("a stationary mask retains one keyframe when edited", () => {
  const next = setBoxAt({ ...mask, keyframes: [mask.keyframes[0]] }, 2500, {
    x: 50,
    y: 50,
    width: 100,
    height: 50,
  });
  assert.equal(next.keyframes.length, 1);
  assert.equal(next.keyframes[0].time_ms, 1000);
});
