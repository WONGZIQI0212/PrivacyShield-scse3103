// Maintainer-only generator. No physical camera: Chrome's synthetic device is mandatory.
// The generated test-only module avoids a camera dependency in output-gate tests.
import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
const browser = await chromium.launch({
  channel: "chrome",
  headless: true,
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
  ],
});
try {
  const page = await browser.newPage();
  await page.route("http://127.0.0.1:5999/**", (route) =>
    route.fulfill({
      contentType: "text/html",
      body: "<!doctype html><title>Synthetic video fixture</title>",
    }),
  );
  await page.goto("http://127.0.0.1:5999/");
  const bytes = await page.evaluate(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 320, height: 180 },
      audio: false,
    });
    const sink = document.createElement("video");
    sink.muted = true;
    sink.srcObject = stream;
    await sink.play();
    const chunks = [];
    let size = 0,
      ready;
    const encoded = new Promise((resolve) => {
      ready = resolve;
    });
    const recorder = new MediaRecorder(stream, {
      mimeType: "video/webm;codecs=vp8",
    });
    recorder.ondataavailable = (e) => {
      chunks.push(e.data);
      size += e.data.size;
      if (size > 2048) ready();
    };
    const stopped = new Promise((resolve) => (recorder.onstop = resolve));
    recorder.start(100);
    await Promise.race([
      encoded,
      new Promise((_, reject) =>
        setTimeout(
          () => reject(new Error("Synthetic encoder produced no data")),
          10000,
        ),
      ),
    ]);
    recorder.stop();
    await stopped;
    stream.getTracks().forEach((t) => t.stop());
    sink.srcObject = null;
    const blob = new Blob(chunks, { type: "video/webm" }),
      url = URL.createObjectURL(blob);
    sink.src = url;
    await sink.play();
    sink.pause();
    URL.revokeObjectURL(url);
    return [...new Uint8Array(await blob.arrayBuffer())];
  });
  const data = Buffer.from(bytes);
  await mkdir("tests/fixtures", { recursive: true });
  await writeFile(
    "tests/fixtures/previewVideo.ts",
    "// Synthetic Chrome camera VP8/WebM; no personal footage.\n// Regenerate: node scripts/generate-preview-fixture.mjs\n// This clip was decoded by the generator and is decoded again in the output-gate test.\nexport const previewVideo = Buffer.from(" +
      JSON.stringify(data.toString("base64")) +
      ', "base64");\n',
  );
  process.stdout.write(
    `Saved ${data.length} bytes of decodable synthetic preview video.\n`,
  );
} finally {
  await browser.close();
}
