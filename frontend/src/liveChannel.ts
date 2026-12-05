import {
  liveResultSchema,
  apiErrorSchema,
  type LiveResult,
  type ScanMetadata,
  type LiveDetection,
  type Box,
} from "./contracts";
export type ChannelState = {
  connected: boolean;
  message: string;
  retrying: boolean;
};
export type Frame = { jpeg: string; captured: number };
export class LiveChannel {
  private socket: WebSocket | null = null;
  private generation = 0;
  private stopped = true;
  private seq = 0;
  private attempt = 0;
  private pending: { seq: number; captured: number } | null = null;
  private tickTimer: ReturnType<typeof setTimeout> | undefined;
  private deadline: ReturnType<typeof setTimeout> | undefined;
  private reconnect: ReturnType<typeof setTimeout> | undefined;
  constructor(
    private opts: {
      width: number;
      height: number;
      capture: () => Frame | null;
      onState: (s: ChannelState) => void;
      onResult: (r: LiveResult, captured: number, latency: number) => void;
      onDrop: () => void;
      createSocket?: () => WebSocket;
      now?: () => number;
      timeoutMs?: number;
    },
  ) {}
  private now() {
    return this.opts.now?.() ?? performance.now();
  }
  start() {
    if (!this.stopped) return;
    this.stopped = false;
    this.connect();
  }
  retry() {
    this.stop();
    this.attempt = 0;
    this.start();
  }
  stop() {
    this.stopped = true;
    this.generation++;
    clearTimeout(this.tickTimer);
    clearTimeout(this.deadline);
    clearTimeout(this.reconnect);
    const ws = this.socket;
    this.socket = null;
    this.pending = null;
    ws?.close();
  }
  private connect() {
    if (this.stopped) return;
    const token = ++this.generation;
    this.opts.onState({
      connected: false,
      retrying: false,
      message: "Connecting to engine…",
    });
    try {
      this.socket =
        this.opts.createSocket?.() ??
        new WebSocket(
          `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/v1/live`,
        );
    } catch {
      this.lost("Connection failed.");
      return;
    }
    const ws = this.socket,
      valid = () =>
        !this.stopped && token === this.generation && ws === this.socket;
    this.deadline = setTimeout(() => {
      if (valid()) this.lost("Engine connection timed out.");
    }, this.opts.timeoutMs ?? 10000);
    ws.addEventListener("open", () => {
      if (!valid()) return;
      clearTimeout(this.deadline);
      try {
        ws.send(
          JSON.stringify({
            type: "hello",
            contract_version: 3,
            client_id: crypto.randomUUID(),
            width: this.opts.width,
            height: this.opts.height,
          }),
        );
        this.opts.onState({
          connected: true,
          retrying: false,
          message: "Connected. Waiting for an inference result.",
        });
        this.tick(token);
      } catch {
        this.lost("Handshake failed.");
      }
    });
    ws.addEventListener("message", (event) => {
      if (!valid()) return;
      let value: unknown;
      try {
        value = JSON.parse(String(event.data));
      } catch {
        this.lost("Malformed engine response.");
        return;
      }
      if ((value as { type?: unknown })?.type === "error") {
        apiErrorSchema.safeParse((value as { error?: unknown }).error);
        this.lost("Engine rejected a frame. Reconnecting.");
        return;
      }
      const parsed = liveResultSchema.safeParse(value);
      if (!parsed.success) {
        this.lost("Incompatible live response. Contract v3 is required.");
        return;
      }
      if (!this.pending || parsed.data.seq !== this.pending.seq) return;
      if (
        parsed.data.frame_width !== this.opts.width ||
        parsed.data.frame_height !== this.opts.height
      ) {
        this.lost("Engine returned different frame dimensions.");
        return;
      }
      const frame = this.pending;
      this.pending = null;
      clearTimeout(this.deadline);
      this.attempt = 0;
      this.opts.onResult(
        parsed.data,
        frame.captured,
        this.now() - frame.captured,
      );
    });
    ws.addEventListener("close", () => {
      if (valid()) this.lost("Engine connection closed.");
    });
    ws.addEventListener("error", () => {
      if (valid()) this.lost("Engine connection error.");
    });
  }
  private tick(token: number) {
    if (this.stopped || token !== this.generation) return;
    if (!this.pending && this.socket?.readyState === 1) {
      try {
        const frame = this.opts.capture();
        if (frame) {
          const bytes =
            Math.floor((frame.jpeg.length * 3) / 4) -
            (frame.jpeg.endsWith("==") ? 2 : frame.jpeg.endsWith("=") ? 1 : 0);
          if (bytes > 1048576) {
            this.opts.onDrop();
            this.opts.onState({
              connected: true,
              retrying: false,
              message:
                "Frame exceeds 1 MiB; scanning unavailable for this sample.",
            });
          } else {
            const seq = ++this.seq;
            this.pending = { seq, captured: frame.captured };
            this.socket.send(
              JSON.stringify({
                type: "frame",
                seq,
                captured_monotonic_ms: frame.captured,
                jpeg_base64: frame.jpeg,
              }),
            );
            this.deadline = setTimeout(() => {
              if (this.pending?.seq === seq) {
                this.opts.onDrop();
                this.lost("Inference timed out.");
              }
            }, this.opts.timeoutMs ?? 10000);
          }
        }
      } catch {
        this.lost("Could not capture or send frame.");
        return;
      }
    }
    this.tickTimer = setTimeout(() => this.tick(token), 1000);
  }
  private lost(reason: string) {
    if (this.stopped) return;
    this.generation++;
    clearTimeout(this.tickTimer);
    clearTimeout(this.deadline);
    const ws = this.socket;
    this.socket = null;
    this.pending = null;
    ws?.close();
    const delay = [1000, 2000, 4000, 8000][this.attempt++];
    if (delay === undefined) {
      this.opts.onState({
        connected: false,
        retrying: false,
        message: reason + " Retry scanning when the backend is available.",
      });
      return;
    }
    this.opts.onState({
      connected: false,
      retrying: true,
      message: `${reason} Reconnecting in ${delay / 1000}s…`,
    });
    this.reconnect = setTimeout(() => this.connect(), delay);
  }
}
export function scanDescription(scan: ScanMetadata) {
  const warnings = scan.warnings.length ? " · " + scan.warnings.join(", ") : "";
  if (scan.status !== "completed")
    return `${scan.status.replaceAll("_", " ")} · ${scan.coverage.replaceAll("_", " ")} — scanning limited/unavailable${warnings}`;
  if (scan.fallback_used)
    return `Rules fallback — limited scanning · ${scan.coverage.replaceAll("_", " ")}${warnings}`;
  if (scan.coverage !== "full_frame")
    return `Completed ${scan.coverage.replaceAll("_", " ")} scan — coverage limited${warnings}`;
  return `Completed sampled-frame scan${warnings}`;
}
export type Alert = {
  category: LiveDetection["category"];
  proposed: LiveDetection["proposed_category"];
  box: Box;
  captured: number;
  evidence: string[];
  confidence: number;
};
export function iou(a: Box, b: Box) {
  const w = Math.max(
      0,
      Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x),
    ),
    h = Math.max(
      0,
      Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y),
    ),
    intersection = w * h;
  return (
    intersection / (a.width * a.height + b.width * b.height - intersection)
  );
}
export function newAlert(history: Alert[], d: LiveDetection, captured: number) {
  return !history.some(
    (a) =>
      a.category === d.category &&
      captured - a.captured < 3000 &&
      captured >= a.captured &&
      iou(a.box, d.box) >= 0.5,
  );
}
