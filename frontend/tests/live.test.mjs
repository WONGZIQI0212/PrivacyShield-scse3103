import assert from "node:assert/strict";
import { test } from "node:test";
import { LiveChannel, newAlert, scanDescription } from "../src/liveChannel.ts";
class Socket extends EventTarget {
  readyState = 0;
  sent = [];
  open() {
    this.readyState = 1;
    this.dispatchEvent(new Event("open"));
  }
  send(s) {
    this.sent.push(JSON.parse(s));
  }
  reply(value) {
    this.dispatchEvent(
      new MessageEvent("message", {
        data: typeof value === "string" ? value : JSON.stringify(value),
      }),
    );
  }
  close() {
    this.readyState = 3;
    this.dispatchEvent(new Event("close"));
  }
}
const scan = {
  status: "completed",
  coverage: "full_frame",
  requested_method: "hybrid",
  actual_method: "hybrid",
  ocr_engine: "rapidocr",
  model_version: "test",
  rules_version: "test",
  processing_ms: 10,
  fallback_used: false,
  warnings: [],
};
const result = (seq) => ({
  type: "result",
  seq,
  frame_width: 640,
  frame_height: 360,
  detections: [],
  scan,
});
function setup(t) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let now = 0;
  const sockets = [],
    states = [],
    results = [];
  let drops = 0;
  const channel = new LiveChannel({
    width: 640,
    height: 360,
    capture: () => ({ jpeg: "AA==", captured: now }),
    now: () => now,
    onState: (s) => states.push(s),
    onResult: (r, c, l) => results.push({ r, c, l }),
    onDrop: () => drops++,
    createSocket: () => {
      const s = new Socket();
      sockets.push(s);
      return s;
    },
  });
  return {
    channel,
    sockets,
    states,
    results,
    drops: () => drops,
    tick(ms) {
      now += ms;
      t.mock.timers.tick(ms);
    },
  };
}
test("canonical live hello and one outstanding frame are enforced", (t) => {
  const c = setup(t);
  c.channel.start();
  const s = c.sockets[0];
  s.open();
  assert.equal(s.sent[0].contract_version, 3);
  assert.equal(s.sent[0].width, 640);
  assert.equal(s.sent[1].captured_monotonic_ms, 0);
  c.tick(2000);
  assert.equal(s.sent.length, 2);
  s.reply(result(999));
  assert.equal(c.results.length, 0);
  s.reply(result(1));
  assert.equal(c.results.length, 1);
  c.tick(1000);
  assert.equal(s.sent.at(-1).seq, 2);
  c.channel.stop();
});
test("timeout closes old socket and stale replies cannot satisfy a new generation", (t) => {
  const c = setup(t);
  c.channel.start();
  const old = c.sockets[0];
  old.open();
  c.tick(10000);
  assert.equal(old.readyState, 3);
  assert.equal(c.drops(), 1);
  c.tick(1000);
  const next = c.sockets[1];
  next.open();
  old.reply(result(1));
  assert.equal(c.results.length, 0);
  next.reply(result(2));
  assert.equal(c.results.length, 1);
  c.channel.stop();
});
test("malformed responses reconnect and stop cancels all timers", (t) => {
  const c = setup(t);
  c.channel.start();
  c.sockets[0].open();
  c.sockets[0].reply("{bad json");
  assert.equal(c.states.at(-1).retrying, true);
  c.channel.stop();
  c.tick(60000);
  assert.equal(c.sockets.length, 1);
});

test("a socket that never opens is timed out and retried", (t) => {
  const c = setup(t);
  c.channel.start();
  c.tick(10000);
  assert.equal(c.sockets[0].readyState, 3);
  assert.match(c.states.at(-1).message, /connection timed out/);
  c.tick(1000);
  assert.equal(c.sockets.length, 2);
  c.channel.stop();
});

test("response dimensions must match the sampled camera frame", (t) => {
  const c = setup(t);
  c.channel.start();
  c.sockets[0].open();
  c.sockets[0].reply({ ...result(1), frame_width: 1280 });
  assert.equal(c.results.length, 0);
  assert.equal(c.sockets[0].readyState, 3);
  assert.match(c.states.at(-1).message, /dimensions/);
  c.channel.stop();
});
test("reconnect attempts are bounded and manual retry creates a fresh socket", (t) => {
  const c = setup(t);
  c.channel.start();
  for (const delay of [1000, 2000, 4000, 8000]) {
    c.sockets.at(-1).close();
    c.tick(delay);
  }
  c.sockets.at(-1).close();
  c.tick(60000);
  assert.equal(c.sockets.length, 5);
  assert.equal(c.states.at(-1).retrying, false);
  c.channel.retry();
  assert.equal(c.sockets.length, 6);
  c.channel.stop();
});
test("deduplication keeps a newly positioned same-category risk", () => {
  const box = { x: 0, y: 0, width: 100, height: 40 },
    d = {
      category: "PHONE",
      proposed_category: "PHONE",
      box,
      confidence: 0.8,
      evidence: [],
    },
    history = [
      {
        category: "PHONE",
        proposed: "PHONE",
        box,
        captured: 1000,
        evidence: [],
      },
    ];
  assert.equal(newAlert(history, d, 2000), false);
  assert.equal(
    newAlert(history, { ...d, box: { ...box, x: 300 } }, 2000),
    true,
  );
  assert.equal(newAlert(history, d, 5000), true);
});
test("skipped, failed, partial coverage and fallback scans never claim clear results", () => {
  for (const s of [
    { ...scan, status: "skipped", coverage: "unscanned" },
    { ...scan, status: "failed", coverage: "incomplete" },
    { ...scan, coverage: "region_only" },
    { ...scan, fallback_used: true, actual_method: "rules" },
  ]) {
    assert.match(scanDescription(s), /limited|unavailable|fallback/);
    assert.doesNotMatch(scanDescription(s), /safe|clear/i);
  }
});
