import type { CaptureRiskEvent, LiveDetection } from "./contracts";
import { iou } from "./liveChannel";
export const recordingMime = (supported: (mime: string) => boolean) =>
  [
    "video/webm;codecs=vp8",
    "video/webm",
    "video/mp4;codecs=avc1.42E01E",
    "video/mp4",
  ].find(supported) ?? null;
export function riskOffset(
  start: number,
  end: number | null,
  captured: number,
) {
  if (captured < start || (end !== null && captured >= end)) return null;
  return Math.round(captured - start);
}
export class CaptureRecorder {
  private native: MediaRecorder;
  private chunks: Blob[] = [];
  private bytes = 0;
  private startAt = 0;
  private endAt: number | null = null;
  private disposed = false;
  private failure = "";
  private frozen: CaptureRiskEvent[] | null = null;
  private events: CaptureRiskEvent[] = [];
  private recent: { d: LiveDetection; captured: number }[] = [];
  private interval: ReturnType<typeof setInterval> | undefined;
  private limit: ReturnType<typeof setTimeout> | undefined;
  constructor(
    stream: MediaStream,
    private callbacks: {
      onTick: (elapsed: number, bytes: number) => void;
      onComplete: (file: File, duration: number) => void;
      onError: (message: string) => void;
    },
  ) {
    if (typeof MediaRecorder === "undefined")
      throw new Error(
        "This browser does not support recording. Upload a video instead.",
      );
    const mime = recordingMime((m) => MediaRecorder.isTypeSupported(m));
    if (!mime)
      throw new Error(
        "No supported recording codec is available. Upload a video instead.",
      );
    this.native = new MediaRecorder(stream, { mimeType: mime });
    this.native.ondataavailable = (e) => {
      if (this.disposed || !e.data.size) return;
      this.bytes += e.data.size;
      if (this.bytes > 200 * 1048576) {
        this.failure = "Recording exceeded 200 MiB and was discarded.";
        this.chunks = [];
        this.stop();
        return;
      }
      this.chunks.push(e.data);
      if (this.bytes > 190 * 1048576) this.stop();
    };
    this.native.onerror = () => {
      this.failure = "Recording failed. No recording has been submitted.";
      this.stop();
    };
    this.native.onstop = () => {
      clearInterval(this.interval);
      clearTimeout(this.limit);
      if (this.disposed) return;
      this.endAt ??= performance.now();
      const duration = Math.round(this.endAt - this.startAt);
      if (this.failure || !this.bytes || duration <= 0) {
        this.callbacks.onError(
          this.failure || "Recording is empty or has no duration.",
        );
        return;
      }
      const blob = new Blob(this.chunks, { type: this.native.mimeType });
      this.chunks = [];
      const extension = this.native.mimeType.includes("mp4") ? "mp4" : "webm";
      this.callbacks.onComplete(
        new File([blob], `privacyshield-recording.${extension}`, {
          type: blob.type,
        }),
        duration,
      );
    };
  }
  start() {
    this.startAt = performance.now();
    this.native.start(250);
    this.interval = setInterval(
      () =>
        this.callbacks.onTick(
          Math.round(performance.now() - this.startAt),
          this.bytes,
        ),
      200,
    );
    this.limit = setTimeout(() => this.stop(), 59000);
  }
  stop() {
    if (this.disposed || this.native.state === "inactive") return;
    this.endAt = performance.now();
    this.native.stop();
    clearInterval(this.interval);
    clearTimeout(this.limit);
  }
  risk(d: LiveDetection, captured: number, frame_seq: number) {
    if (this.disposed || this.frozen) return;
    const offset = riskOffset(this.startAt, this.endAt, captured);
    if (
      offset === null ||
      this.recent.some(
        (r) =>
          r.d.category === d.category &&
          captured - r.captured >= 0 &&
          captured - r.captured < 3000 &&
          iou(r.d.box, d.box) >= 0.5,
      )
    )
      return;
    this.recent = [{ d, captured }, ...this.recent].slice(0, 16);
    this.events.push({
      event_id: crypto.randomUUID(),
      category: d.category,
      proposed_category: d.proposed_category,
      recording_time_ms: offset,
      frame_seq,
      confidence: d.confidence,
    });
  }
  get eventCount() {
    return this.events.length;
  }
  get riskEvents() {
    return structuredClone(this.events);
  }
  freeze() {
    if (this.native.state !== "inactive" || this.endAt === null)
      throw new Error("Stop recording before submitting.");
    this.frozen ??= this.events.filter(
      (e) =>
        e.recording_time_ms >= 0 &&
        e.recording_time_ms < Math.round(this.endAt! - this.startAt),
    );
    return structuredClone(this.frozen);
  }
  dispose() {
    this.disposed = true;
    clearInterval(this.interval);
    clearTimeout(this.limit);
    if (this.native.state !== "inactive") this.native.stop();
    this.chunks = [];
    this.events = [];
    this.recent = [];
    this.frozen = null;
  }
}
