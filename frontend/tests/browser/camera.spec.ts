import { expect } from "@playwright/test";
import { mediaTest as test } from "./mediaFixture";
import { backend } from "./helpers";

test("camera uses contract-v3 live frames and releases tracks on navigation", async ({
  page,
}) => {
  await backend(page);
  await page.clock.install();
  await page.addInitScript(() => {
    const original = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    );
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      const s = await original(constraints);
      (window as any).__tracks = s.getTracks();
      return s;
    };
  });
  let hello: any;
  let frames = 0;
  await page.routeWebSocket("**/api/v1/live", (ws) =>
    ws.onMessage((data) => {
      const m = JSON.parse(String(data));
      if (m.type === "hello") hello = m;
      else if (m.type === "frame") {
        frames++;
        expect(m.captured_monotonic_ms).toBeGreaterThan(0);
        expect(m).not.toHaveProperty("captured_at_ms");
        ws.send(
          JSON.stringify({
            type: "result",
            seq: m.seq,
            frame_width: hello.width,
            frame_height: hello.height,
            detections: [],
            scan: {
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
            },
          }),
        );
      }
    }),
  );
  await page.goto("/camera");
  await page.getByRole("button", { name: "Start camera", exact: true }).click();
  await expect.poll(() => frames).toBeGreaterThan(0);
  expect(hello.contract_version).toBe(3);
  expect(hello.width).toBeLessThanOrEqual(1280);
  expect(hello.height).toBeLessThanOrEqual(720);
  await expect(
    page.getByRole("status").filter({ hasText: "Camera:" }),
  ).toContainText("unavailable");
  // Exercise the entire measurement window without holding Chrome's virtual
  // camera open for five extra seconds on Windows.
  await page.clock.fastForward(5100);
  await expect(page.getByText("0.0 Hz", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  await expect
    .poll(() =>
      page.evaluate(() =>
        (window as any).__tracks.every(
          (t: MediaStreamTrack) => t.readyState === "ended",
        ),
      ),
    )
    .toBe(true);
});
test("late permission resolution after Stop cannot leak a camera stream", async ({
  page,
}) => {
  await backend(page);
  await page.addInitScript(() => {
    const original = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    );
    navigator.mediaDevices.getUserMedia = () =>
      new Promise((resolve) => {
        (window as any).__grant = async () => {
          const s = await original({ video: true });
          (window as any).__tracks = s.getTracks();
          resolve(s);
        };
      });
  });
  await page.goto("/camera");
  await page.getByRole("button", { name: "Start camera", exact: true }).click();
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await page.evaluate(() => (window as any).__grant());
  await expect
    .poll(() =>
      page.evaluate(() =>
        (window as any).__tracks.every(
          (t: MediaStreamTrack) => t.readyState === "ended",
        ),
      ),
    )
    .toBe(true);
  await expect(
    page.getByRole("button", { name: "Start camera", exact: true }),
  ).toBeVisible();
});
test("camera denial provides an upload fallback", async ({ page }) => {
  await backend(page);
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      throw new DOMException("Denied", "NotAllowedError");
    };
  });
  await page.goto("/camera");
  await page.getByRole("button", { name: "Start camera", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("permission denied");
  await page.getByRole("button", { name: "Upload a video instead" }).click();
  await expect(
    page.getByRole("heading", {
      name: "Protect personal details in your videos",
    }),
  ).toBeVisible();
});
test("recording keeps camera switching locked and uploads capture_events with decodable footage", async ({
  page,
}) => {
  await backend(page);
  await page.addInitScript(() => {
    const NativeRecorder = window.MediaRecorder;
    window.MediaRecorder = class extends NativeRecorder {
      constructor(stream: MediaStream, options?: MediaRecorderOptions) {
        super(stream, options);
        (window as any).__encodedBytes = 0;
        this.addEventListener("dataavailable", (event) => {
          (window as any).__encodedBytes += event.data.size;
        });
      }
    };
  });
  let hello: any,
    multipart = "";
  await page.routeWebSocket("**/api/v1/live", (ws) =>
    ws.onMessage((data) => {
      const m = JSON.parse(String(data));
      if (m.type === "hello") hello = m;
      else if (m.type === "frame")
        ws.send(
          JSON.stringify({
            type: "result",
            seq: m.seq,
            frame_width: hello.width,
            frame_height: hello.height,
            detections: [
              {
                category: "PHONE",
                proposed_category: "PHONE",
                confidence: 0.8,
                box: { x: 20, y: 20, width: 100, height: 40 },
                evidence: [],
              },
            ],
            scan: {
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
            },
          }),
        );
    }),
  );
  page.on("request", (r) => {
    if (r.method() === "POST" && new URL(r.url()).pathname === "/api/v1/jobs")
      multipart = r.postDataBuffer()?.toString("latin1") ?? "";
  });
  await page.goto("/camera");
  await page.getByRole("button", { name: "Start camera", exact: true }).click();
  await page
    .getByRole("button", { name: "Start recording", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Switch camera" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("status").filter({ hasText: /captured risk hints/ }),
  ).not.toContainText("0 captured risk hints");
  await expect(
    page.getByRole("list", { name: "Recording risk hints" }),
  ).toContainText("PHONE · Score 0.80");
  await expect
    .poll(() => page.evaluate(() => (window as any).__encodedBytes), {
      timeout: 15000,
    })
    .toBeGreaterThan(1024);
  await page
    .getByRole("button", { name: "Stop recording", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Analyze recording" }),
  ).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator(".recording-preview")
        .evaluate((v: HTMLVideoElement) => v.readyState),
    )
    .toBeGreaterThanOrEqual(2);
  await page.getByRole("button", { name: "Analyze recording" }).click();
  await expect(page).toHaveURL(/\/jobs\/.+\/review$/);
  expect(multipart).toContain('name="capture_events"');
  expect(multipart).toContain("recording_time_ms");
  expect(multipart).not.toContain('name="capture_alerts"');
  expect(multipart).toContain('name="file"');
});

test("camera scanning can retry after initial backend readiness failure", async ({
  page,
}) => {
  await backend(page);
  let unavailable = true;
  await page.route("**/api/v1/health", (route) =>
    unavailable
      ? route.fulfill({
          status: 503,
          json: {
            error: {
              code: "ENGINE_UNAVAILABLE",
              message: "Engine unavailable",
              retryable: true,
              request_id: crypto.randomUUID(),
            },
          },
        })
      : route.fallback(),
  );
  let connected = 0,
    active = 0;
  await page.routeWebSocket("**/api/v1/live", (ws) => {
    connected++;
    active++;
    ws.onClose(() => active--);
    ws.onMessage(() => {});
  });
  await page.goto("/camera");
  await page.getByRole("button", { name: "Start camera", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "ENGINE_UNAVAILABLE" }),
  ).toBeVisible();
  unavailable = false;
  await page.getByRole("button", { name: "Retry scanning" }).click();
  // Camera resize may replace a connection during startup; only one may remain active.
  await expect.poll(() => connected).toBeGreaterThan(0);
  await expect.poll(() => active).toBe(1);
  await page.getByRole("button", { name: "Stop", exact: true }).click();
});
