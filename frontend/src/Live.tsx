import { Heading, Category } from "./UI";
import {
  Video,
  CameraOff,
  Square,
  SwitchCamera,
  RefreshCw,
  CloudUpload,
  Circle,
  Activity,
  Radio,
  ScanLine,
  Bell,
  LoaderCircle,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, errText, MOCK } from "./api";
import {
  LiveChannel,
  newAlert,
  scanDescription,
  type Alert,
  type ChannelState,
} from "./liveChannel";
import {
  evidenceLabels,
  type LiveResult,
  type CaptureRiskEvent,
} from "./contracts";
import { CaptureRecorder } from "./recording";
export default function Live({
  onUpload,
  onReady,
  onDirty,
}: {
  onUpload: () => void;
  onReady: (id: string) => void;
  onDirty: (v: boolean) => void;
}) {
  const recorder = useRef<CaptureRecorder | null>(null),
    clipURL = useRef<string | null>(null),
    uploadAbort = useRef<AbortController | null>(null),
    uploadLock = useRef(false);
  const [recording, setRecording] = useState(false),
    [clip, setClip] = useState<{
      file: File;
      url: string;
      duration: number;
    } | null>(null),
    [elapsed, setElapsed] = useState(0),
    [bytes, setBytes] = useState(0),
    [riskCount, setRiskCount] = useState(0),
    [riskEvents, setRiskEvents] = useState<CaptureRiskEvent[]>([]),
    [uploading, setUploading] = useState(false),
    [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const video = useRef<HTMLVideoElement>(null),
    stream = useRef<MediaStream | null>(null),
    channel = useRef<LiveChannel | null>(null),
    reconnect = useRef<(() => Promise<void>) | null>(null),
    generation = useRef(0),
    alive = useRef(true),
    history = useRef<Alert[]>([]);
  const [phase, setPhase] = useState<"off" | "starting" | "on">("off"),
    [facing, setFacing] = useState<"user" | "environment">("environment"),
    [device, setDevice] = useState(""),
    [devices, setDevices] = useState<MediaDeviceInfo[]>([]),
    [dim, setDim] = useState({ w: 1280, h: 720 }),
    [status, setStatus] = useState<ChannelState>({
      connected: false,
      message: "Scanning is off.",
      retrying: false,
    }),
    [latest, setLatest] = useState<{
      result: LiveResult;
      captured: number;
      latency: number;
    } | null>(null),
    [alerts, setAlerts] = useState<Alert[]>([]),
    [error, setError] = useState(""),
    [drops, setDrops] = useState(0),
    [clock, setClock] = useState(0);
  // Rolling throughput counts completed responses only, never skipped or failed frames.
  const [samples, setSamples] = useState<number[]>([]);
  const [since, setSince] = useState<number | null>(null);
  const stop = useCallback(() => {
    recorder.current?.stop();
    generation.current++;
    channel.current?.stop();
    channel.current = null;
    reconnect.current = null;
    const active = stream.current;
    stream.current = null;
    if (video.current) video.current.onresize = null;
    active?.getTracks().forEach((t) => {
      t.onended = null;
      t.stop();
    });
    if (video.current) video.current.srcObject = null;
    if (alive.current) {
      setPhase("off");
      setSamples([]);
      setSince(null);
      setLatest(null);
      setStatus({
        connected: false,
        message: "Scanning is off.",
        retrying: false,
      });
    }
  }, []);
  useEffect(() => {
    alive.current = true;
    const timer = setInterval(() => setClock(performance.now()), 250);
    return () => {
      alive.current = false;
      clearInterval(timer);
      uploadAbort.current?.abort();
      recorder.current?.dispose();
      if (clipURL.current) URL.revokeObjectURL(clipURL.current);
      stop();
      onDirty(false);
    };
  }, [stop, onDirty]);
  useEffect(() => {
    onDirty(recording || !!clip || uploading);
  }, [recording, clip, uploading, onDirty]);
  const start = async (nextFacing = facing, nextDevice = device) => {
    stop();
    const token = generation.current;
    setError("");
    setPhase("starting");
    setDrops(0);
    setAlerts([]);
    history.current = [];
    setLatest(null);
    if (!isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setPhase("off");
      setError(
        "Camera needs a secure origin (trusted HTTPS, or localhost for desktop). Upload a video instead.",
      );
      return;
    }
    try {
      const acquired = await navigator.mediaDevices.getUserMedia({
        video: {
          ...(nextDevice
            ? { deviceId: { exact: nextDevice } }
            : { facingMode: { ideal: nextFacing } }),
          width: { ideal: 1280, max: 1280 },
          height: { ideal: 720, max: 720 },
        },
        audio: false,
      });
      if (!alive.current || token !== generation.current) {
        acquired.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current = acquired;
      const el = video.current;
      if (!el) {
        acquired.getTracks().forEach((t) => t.stop());
        return;
      }
      el.srcObject = acquired;
      await el.play();
      if (!alive.current || token !== generation.current) {
        acquired.getTracks().forEach((t) => t.stop());
        return;
      }
      navigator.mediaDevices
        .enumerateDevices()
        .then((list) => {
          if (alive.current && token === generation.current)
            setDevices(list.filter((d) => d.kind === "videoinput"));
        })
        .catch(() => {});
      acquired.getVideoTracks().forEach(
        (track) =>
          (track.onended = () => {
            if (token === generation.current) {
              stop();
              setError("Camera disconnected. Retry or upload a video.");
            }
          }),
      );
      setPhase("on");
      let connectionVersion = 0;
      const connect = async () => {
        const connectionToken = ++connectionVersion;
        channel.current?.stop();
        setSamples([]);
        setSince(null);
        setLatest(null);
        setStatus({
          connected: false,
          retrying: false,
          message: "Connecting to scanner…",
        });
        const vw = el.videoWidth || 1280,
          vh = el.videoHeight || 720,
          scale = Math.min(1, 1280 / vw, 720 / vh),
          w = Math.max(1, Math.floor(vw * scale)),
          h = Math.max(1, Math.floor(vh * scale));
        setDim({ w, h });
        if (MOCK) {
          setStatus({
            connected: false,
            retrying: false,
            message: "Mock preview only — no inference engine is connected.",
          });
          return;
        }
        try {
          await api.health();
          await api.session();
          if (
            !alive.current ||
            token !== generation.current ||
            connectionToken !== connectionVersion
          )
            return;
          const canvas = document.createElement("canvas");
          canvas.width = w;
          canvas.height = h;
          const live = new LiveChannel({
            width: w,
            height: h,
            capture: () => {
              if (el.readyState < 2) return null;
              const captured = performance.now();
              canvas.getContext("2d")!.drawImage(el, 0, 0, w, h);
              return {
                captured,
                jpeg: canvas.toDataURL("image/jpeg", 0.72).split(",")[1],
              };
            },
            onState: (s) => {
              if (
                alive.current &&
                token === generation.current &&
                connectionToken === connectionVersion
              ) {
                setStatus(s);
                if (!s.connected) {
                  setLatest(null);
                  setSamples([]);
                  setSince(null);
                } else setSince((start) => start ?? performance.now());
              }
            },
            onDrop: () => {
              if (
                alive.current &&
                token === generation.current &&
                connectionToken === connectionVersion
              )
                setDrops((d) => d + 1);
            },
            onResult: (result, captured, latency) => {
              if (
                !alive.current ||
                token !== generation.current ||
                connectionToken !== connectionVersion
              )
                return;
              setLatest({ result, captured, latency });
              const received = performance.now();
              setSince((start) => start ?? received);
              if (result.scan.status === "completed")
                setSamples((prev) => [
                  ...prev.filter((time) => time > received - 5000),
                  received,
                ]);
              setStatus({
                connected: true,
                retrying: false,
                message: scanDescription(result.scan),
              });
              if (result.scan.status === "skipped") setDrops((d) => d + 1);
              for (const d of result.detections) {
                recorder.current?.risk(d, captured, result.seq);
                setRiskCount(recorder.current?.eventCount ?? 0);
                setRiskEvents(recorder.current?.riskEvents ?? []);
                if (newAlert(history.current, d, captured)) {
                  history.current = [
                    {
                      category: d.category,
                      proposed: d.proposed_category,
                      box: d.box,
                      captured,
                      evidence: d.evidence.map((e) => e.code),
                      confidence: d.confidence,
                    },
                    ...history.current,
                  ].slice(0, 16);
                }
              }
              setAlerts([...history.current]);
            },
          });
          channel.current = live;
          live.start();
        } catch (e) {
          if (
            alive.current &&
            token === generation.current &&
            connectionToken === connectionVersion
          )
            setStatus({
              connected: false,
              retrying: false,
              message: errText(e),
            });
        }
      };
      reconnect.current = connect;
      void connect();
      el.onresize = () => {
        if (alive.current && token === generation.current) void connect();
      };
    } catch (e) {
      if (alive.current && token === generation.current) {
        stop();
        setError(
          e instanceof DOMException && e.name === "NotAllowedError"
            ? "Camera permission denied. Allow it in your browser, or upload a video instead."
            : errText(e),
        );
      }
    }
  };
  const record = () => {
    if (!stream.current || recording || clip) return;
    setError("");
    try {
      recorder.current?.dispose();
      const capture = new CaptureRecorder(stream.current, {
        onTick: (ms, size) => {
          if (alive.current) {
            setElapsed(ms);
            setBytes(size);
          }
        },
        onComplete: (file, duration) => {
          if (!alive.current) return;
          setRecording(false);
          if (duration > 60000 || file.size > 200 * 1048576) {
            setError(
              "Recording exceeds the input limits. Record a shorter clip.",
            );
            return;
          }
          if (clipURL.current) URL.revokeObjectURL(clipURL.current);
          const url = URL.createObjectURL(file);
          clipURL.current = url;
          setClip({ file, url, duration });
          setElapsed(duration);
          setBytes(file.size);
          setRiskCount(capture.eventCount);
          setRiskEvents(capture.riskEvents);
        },
        onError: (message) => {
          if (alive.current) {
            setRecording(false);
            setError(message);
          }
        },
      });
      recorder.current = capture;
      capture.start();
      setElapsed(0);
      setBytes(0);
      setRiskCount(0);
      setRiskEvents([]);
      setRecording(true);
    } catch (e) {
      setError(errText(e));
    }
  };
  const discard = () => {
    recorder.current?.dispose();
    recorder.current = null;
    if (clipURL.current) URL.revokeObjectURL(clipURL.current);
    clipURL.current = null;
    setClip(null);
    setRiskCount(0);
    setRiskEvents([]);
    setElapsed(0);
  };
  const analyze = async () => {
    if (!clip || !recorder.current || uploadLock.current) return;
    uploadLock.current = true;
    setUploading(true);
    setError("");
    setUploadProgress(null);
    const abort = new AbortController();
    uploadAbort.current = abort;
    try {
      const events = recorder.current.freeze();
      const id = await api.upload(clip.file, {
        sampling: "adaptive",
        signal: abort.signal,
        capture_events: events,
        onProgress: setUploadProgress,
      });
      if (!alive.current || abort.signal.aborted) return;
      discard();
      onDirty(false);
      onReady(id);
    } catch (e) {
      if (alive.current)
        setError(
          abort.signal.aborted
            ? "Transfer stopped. Check whether the server created a job before retrying."
            : errText(e),
        );
    } finally {
      uploadLock.current = false;
      if (alive.current) setUploading(false);
    }
  };
  const fresh = !!latest && clock - latest.captured < 2000,
    shown =
      fresh &&
      latest.result.scan.status !== "failed" &&
      latest.result.scan.status !== "skipped"
        ? latest.result.detections
        : [],
    mirrored = facing === "user" && !device;
  return (
    <main className="page camera-page">
      <Heading title="Live Camera" icon={Video}>
        Sampled alerts only. The preview and recording stay unmasked.
      </Heading>
      <div className="camera-layout">
        <div className="camera-feed card">
          <p role="status" className="camera-states">
            <Radio size={16} />
            Camera: <strong>{phase}</strong> · Server:{" "}
            <strong>{status.connected ? "connected" : "disconnected"}</strong> ·
            Scanning:{" "}
            <strong>
              {phase === "on" && fresh
                ? scanDescription(latest!.result.scan)
                : phase === "on"
                  ? "unavailable / awaiting a current result"
                  : "off"}
            </strong>
          </p>
          {error && (
            <p className="err" role="alert">
              {error}
            </p>
          )}
          <div className="stage cam">
            {phase !== "on" && (
              <div className="camera-off">
                {phase === "starting" ? (
                  <LoaderCircle className="spin" />
                ) : (
                  <CameraOff />
                )}
                <strong>
                  {phase === "off"
                    ? "Camera is off"
                    : "Waiting for camera access…"}
                </strong>
                <span>
                  {phase === "off"
                    ? "Start the camera to preview your video."
                    : "Check your browser for a permission prompt."}
                </span>
              </div>
            )}
            <video
              ref={video}
              muted
              playsInline
              style={{ transform: mirrored ? "scaleX(-1)" : undefined }}
            />
            <svg
              viewBox={`0 0 ${dim.w} ${dim.h}`}
              preserveAspectRatio="xMidYMid meet"
              aria-label="Live detection overlay"
            >
              {shown.map((d, i) => {
                const box = {
                  ...d.box,
                  x: mirrored ? dim.w - d.box.x - d.box.width : d.box.x,
                };
                return (
                  <g key={i}>
                    <rect
                      {...box}
                      className={
                        d.category === "UNCERTAIN" ? "unc" : `mk ${d.category}`
                      }
                      style={{ fill: "none" }}
                    />
                    <text
                      x={box.x + 4}
                      y={Math.max(18, box.y - 6)}
                      fontSize={Math.max(14, dim.w / 50)}
                    >
                      {d.category === "UNCERTAIN" ? "! " : ""}
                      {d.category}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          <div className="acts">
            {phase !== "off" ? (
              <button className="stop" onClick={stop}>
                <Square />
                Stop
              </button>
            ) : (
              <button className="pri" onClick={() => void start()}>
                <Video />
                Start camera
              </button>
            )}
            <button
              disabled={phase !== "on" || recording || uploading}
              onClick={() => {
                const f = facing === "user" ? "environment" : "user";
                setFacing(f);
                setDevice("");
                void start(f, "");
              }}
            >
              <SwitchCamera />
              Switch camera
            </button>
            <button
              disabled={phase !== "on" || MOCK}
              onClick={() => {
                if (channel.current) channel.current.retry();
                else void reconnect.current?.();
              }}
            >
              <RefreshCw />
              Retry scanning
            </button>
            <button
              onClick={() => {
                stop();
                onUpload();
              }}
            >
              <CloudUpload />
              Upload a video instead
            </button>
          </div>
          <section className="recording-panel" aria-label="Capture to publish">
            <h2>Capture to publish</h2>
            <p>
              Recording is the original, unmasked video. Full analysis and human
              review follow upload.
            </p>
            <div className="acts">
              {recording ? (
                <button onClick={() => recorder.current?.stop()}>
                  <Square />
                  Stop recording
                </button>
              ) : (
                <button
                  disabled={phase !== "on" || !!clip || uploading}
                  onClick={record}
                >
                  <Circle color="#c94349" fill="#c94349" />
                  Start recording
                </button>
              )}
            </div>
            <p role="status">
              {recording ? "Recording" : "Recording stopped"} ·{" "}
              {(elapsed / 1000).toFixed(1)} s · {(bytes / 1048576).toFixed(1)}{" "}
              MiB · {riskCount} captured risk hints
            </p>
            {recording && (
              <p className="mu">
                Auto-stops near 60 seconds or the size limit. Stop recording to
                switch cameras.
              </p>
            )}
            {elapsed > 50000 && recording && (
              <p className="warning">Approaching the recording time limit.</p>
            )}
            {riskEvents.length > 0 && (
              <ul aria-label="Recording risk hints">
                {riskEvents.map((event) => (
                  <li key={event.event_id}>
                    {(event.recording_time_ms / 1000).toFixed(1)} s ·{" "}
                    {event.category} · Score {event.confidence.toFixed(2)}
                  </li>
                ))}
              </ul>
            )}
            {clip && (
              <>
                <video
                  className="recording-preview"
                  src={clip.url}
                  controls
                  playsInline
                  preload="metadata"
                />
                <p>
                  Original recording: {clip.file.name} ·{" "}
                  {(clip.file.size / 1048576).toFixed(1)} MiB. It remains only
                  in this page's memory.
                </p>
                <div className="acts">
                  <button disabled={uploading} onClick={() => void analyze()}>
                    Analyze recording
                  </button>
                  <button disabled={uploading} onClick={discard}>
                    Discard recording
                  </button>
                  {uploading && (
                    <button onClick={() => uploadAbort.current?.abort()}>
                      Stop recording upload
                    </button>
                  )}
                </div>
              </>
            )}
            {uploading && (
              <p role="status">
                {uploadProgress === null
                  ? "Connecting for recording upload…"
                  : uploadProgress < 1
                    ? `Recording upload ${Math.round(uploadProgress * 100)}%`
                    : "Transfer complete; waiting for server validation…"}
              </p>
            )}
          </section>
        </div>
        <aside className="monitor">
          <section className="card">
            <h2>
              <Activity />
              Scan status
            </h2>
            <p role="status" className="signal">
              {status.message}
            </p>
            <label>
              Camera device
              <select
                disabled={phase !== "on" || recording || uploading}
                value={device}
                onChange={(e) => {
                  setDevice(e.target.value);
                  void start(facing, e.target.value);
                }}
              >
                <option value="">Front / rear preference</option>
                {devices.map((d, i) => (
                  <option key={d.deviceId} value={d.deviceId}>
                    {d.label || `Camera ${i + 1}`}
                  </option>
                ))}
              </select>
            </label>

            <dl>
              <div>
                <dt>Completed scans · last 5 s</dt>
                <dd>
                  {status.connected && since !== null && clock - since >= 5000
                    ? (
                        samples.filter((t) => t > clock - 5000).length / 5
                      ).toFixed(1) + " Hz"
                    : "N/A"}
                </dd>
              </div>
              <div>
                <dt>Capture to response</dt>
                <dd>{latest ? Math.round(latest.latency) + " ms" : "N/A"}</dd>
              </div>
              <div>
                <dt>Engine processing</dt>
                <dd>
                  {latest
                    ? Math.round(latest.result.scan.processing_ms) + " ms"
                    : "N/A"}
                </dd>
              </div>
              <div>
                <dt>Dropped frames</dt>
                <dd>{drops}</dd>
              </div>
            </dl>
            <p className="mu">Target 1 Hz · One frame at a time.</p>
            <p className="mu">
              Last response frame{" "}
              {latest
                ? `${Math.max(0, (clock - latest.captured) / 1000).toFixed(1)} seconds ago`
                : "not checked"}
              .{" "}
              {latest && !fresh
                ? "Result is stale; boxes have been cleared."
                : ""}
            </p>
          </section>
          <section className="card alerts">
            <h2>
              <Bell />
              Alerts this session
            </h2>
            <p className="mu">
              Scores are model/fusion outputs, not calibrated probabilities.
              Every risk still needs review.
            </p>
            {alerts.length ? (
              <ul className="alert-list">
                {alerts.map((a, i) => (
                  <li key={i}>
                    <Category name={a.category} />
                    {a.category === "UNCERTAIN"
                      ? ` (suggestion: ${a.proposed ?? "none"})`
                      : ""}{" "}
                    · Score {a.confidence.toFixed(2)} ·{" "}
                    {a.evidence
                      .map(
                        (code) =>
                          evidenceLabels[code as keyof typeof evidenceLabels] ??
                          code,
                      )
                      .join(", ")}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="empty mu">
                <ScanLine />
                No alerts yet. No alert does not mean the scene is safe.
              </p>
            )}
          </section>
        </aside>
      </div>
    </main>
  );
}
