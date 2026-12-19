import { Brand, Heading, Loading, Meter } from "./UI";
import { PrivacyArt } from "./PrivacyArt";
import {
  CloudUpload,
  Layers,
  Video,
  ChartColumn,
  FlaskConical,
  Download,
  Info,
  ScanText,
  ShieldCheck,
  ListChecks,
  FolderOpen,
  Clock3,
  HardDrive,
  Monitor,
  Play,
  X,
  RefreshCw,
  FileVideo,
  LoaderCircle,
  CircleCheck,
  TriangleAlert,
  FileChartColumn,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useBlocker, useLocation, useNavigate } from "react-router-dom";
import { api, errText, MOCK } from "./api";
import Studio from "./Studio";
import Live from "./Live";
import type { Report } from "./types";
import { usePwa } from "./pwa";
import Lab from "./Lab";
import { WorkflowSteps } from "./WorkflowSteps";
export default function App() {
  const location = useLocation(),
    navigate = useNavigate(),
    match = location.pathname.match(
      /^\/jobs\/([^/]+)\/(review|verification|report)$/,
    );
  const current = match?.[1] ?? null,
    p =
      location.pathname === "/camera"
        ? "live"
        : location.pathname === "/lab"
          ? "lab"
          : match?.[2] === "report"
            ? "report"
            : match
              ? "studio"
              : "upload";
  const [lastId, setLastId] = useState<string | null>(current),
    [dirty, setDirty] = useState(false),
    [health, setHealth] = useState("Checking engine…");
  const pwa = usePwa(dirty);
  const dirtyRef = useRef(false),
    onDirty = useCallback((value: boolean) => {
      dirtyRef.current = value;
      setDirty(value);
    }, []);
  const blocker = useBlocker(useCallback(() => dirtyRef.current, []));
  useEffect(() => {
    if (current) setLastId(current);
  }, [current]);
  useEffect(() => {
    const abort = new AbortController();
    api
      .health(abort.signal)
      .then((h) =>
        setHealth(
          MOCK
            ? "Development fixtures · no inference"
            : h.easyocr_ready &&
                h.rapidocr_ready &&
                h.ml_ready &&
                h.ffmpeg_ready
              ? "Engine ready"
              : "Engine degraded — check capabilities",
        ),
      )
      .catch((e) => {
        if (!abort.signal.aborted) setHealth(errText(e));
      });
    return () => abort.abort();
  }, []);
  useEffect(() => {
    const guard = (e: BeforeUnloadEvent) => {
      if (dirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty]);
  const tabs = [
    [CloudUpload, "upload", "Upload", "/"],
    [Layers, "studio", "Review Studio", lastId ? `/jobs/${lastId}/review` : ""],
    [Video, "live", "Live Camera", "/camera"],
    [ChartColumn, "report", "Report", lastId ? `/jobs/${lastId}/report` : ""],
    [FlaskConical, "lab", "Evaluation Lab", "/lab"],
  ] as const;
  return (
    <>
      <a className="skip" href="#workspace">
        Skip to workspace
      </a>
      <header className="mast">
        <div className="wrap">
          <Brand />
          <nav aria-label="Main">
            {tabs.map(([Icon, key, label, url]) => (
              <button
                key={key}
                disabled={!url}
                title={url ? "" : "Upload a video first"}
                aria-current={p === key ? "page" : undefined}
                onClick={() => navigate(url)}
              >
                <Icon aria-hidden />
                {label}
              </button>
            ))}
          </nav>
          <div className="utilities">
            <div
              className={
                "health " +
                (MOCK ? "demo" : health === "Engine ready" ? "ready" : "check")
              }
              title={health}
              role="status"
            >
              <i />
              {MOCK
                ? "Demo mode"
                : health === "Engine ready"
                  ? "Engine ready"
                  : health.startsWith("Checking")
                    ? "Checking…"
                    : health.startsWith("Engine degraded")
                      ? "Limited"
                      : "Unavailable"}
            </div>
            {pwa.installAvailable && (
              <button
                aria-label="Install app"
                title="Install app"
                onClick={() => void pwa.install()}
              >
                <Download aria-hidden />
                <span>Install app</span>
              </button>
            )}
          </div>
        </div>
      </header>
      {!MOCK && !health.startsWith("Checking") && health !== "Engine ready" && (
        <div className="notice warning" role="status">
          Engine status · {health}
        </div>
      )}
      {pwa.offline && (
        <p className="notice warning" role="status">
          Offline shell only. Video analysis requires a connection to the laptop
          backend.
        </p>
      )}
      {(pwa.updateAvailable || pwa.message) && (
        <div className="notice">
          {pwa.updateAvailable && (
            <button disabled={dirty} onClick={pwa.update}>
              Update app when idle
            </button>
          )}
          <p role="status">{pwa.message}</p>
        </div>
      )}
      {MOCK && (
        <div className="mock-banner" role="status">
          <div className="wrap">
            <FlaskConical aria-hidden />
            <span>
              <strong>Development mock only.</strong> Detections and counts are
              simulated. Files stay in browser memory. No OCR, AI inference or
              protected export.
            </span>
          </div>
        </div>
      )}
      {blocker.state === "blocked" && (
        <section
          className="dialog"
          role="alertdialog"
          aria-label="Unsaved work"
        >
          <h2>Leave this page?</h2>
          <p>Your unsaved review, active transfer or recording may be lost.</p>
          <button autoFocus onClick={() => blocker.reset()}>
            Keep working
          </button>
          <button onClick={() => blocker.proceed()}>Discard and leave</button>
        </section>
      )}
      <div id="workspace" className={p + "-workspace"}>
        {p === "upload" && (
          <Upload
            onDirty={onDirty}
            onReady={(id) => {
              setLastId(id);
              onDirty(false);
              navigate(`/jobs/${id}/review`);
            }}
          />
        )}
        {p === "studio" && current && (
          <Studio key={current} jobId={current} onDirty={onDirty} />
        )}
        {p === "live" && (
          <Live
            onUpload={() => navigate("/")}
            onDirty={onDirty}
            onReady={(id) => {
              setLastId(id);
              onDirty(false);
              navigate(`/jobs/${id}/review`);
            }}
          />
        )}
        {p === "report" && current && <ReportPage jobId={current} />}
        {p === "lab" && <Lab />}
      </div>
      <footer>
        <Info size={16} aria-hidden />
        <span>
          Detection can miss text. Check the video and rendered output before
          sharing.
        </span>
      </footer>
    </>
  );
}
function fileSize(file: File) {
  return file.size < 1048576
    ? Math.ceil(file.size / 1024) + " KiB"
    : (file.size / 1048576).toFixed(1) + " MiB";
}
function Upload({
  onReady,
  onDirty,
}: {
  onReady: (id: string) => void;
  onDirty: (v: boolean) => void;
}) {
  const [sampling, setSampling] = useState<"fixed" | "fixed2" | "adaptive">("adaptive");
  const [f, setF] = useState<File | null>(null),
    [info, setInfo] = useState(""),
    [busy, setBusy] = useState(false),
    [progress, setProgress] = useState<number | null>(null),
    [phase, setPhase] = useState(""),
    [jobProgress, setJobProgress] = useState(0),
    [error, setError] = useState(""),
    [problem, setProblem] = useState(""),
    [cancelPrompt, setCancelPrompt] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [preview, setPreview] = useState("");
  const [unplayable, setUnplayable] = useState(false);
  function select(file: File | null) {
    if (busy) return;
    setF(file);
    setPreview("");
    setInfo("");
    setProblem("");
    setUnplayable(false);
    setError("");
    setPhase("");
    setCancelPrompt(false);
    if (fileInput.current) fileInput.current.value = "";
  }
  const active = useRef<AbortController | null>(null),
    jobId = useRef(""),
    alive = useRef(true),
    lock = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      active.current?.abort();
      onDirty(false);
    };
  }, [onDirty]);
  useEffect(() => {
    setInfo("");
    setProblem("");
    if (!f) return;
    const pre = preflight(f);
    if (pre) {
      setProblem(pre);
      return;
    }
    let current = true;
    const url = URL.createObjectURL(f),
      video = document.createElement("video");
    setPreview(url);
    video.preload = "metadata";
    video.onloadedmetadata = () => {
      if (current) {
        setInfo(
          `${fileSize(f)} · ${Number.isFinite(video.duration) ? video.duration.toFixed(1) + " s" : "Duration unknown"} · ${video.videoWidth}×${video.videoHeight}`,
        );
        if (Number.isFinite(video.duration) && video.duration > 60)
          setProblem("Video exceeds the 60-second default limit.");
        if (video.videoWidth > 1920 || video.videoHeight > 1080)
          setProblem("Video exceeds the 1920×1080 default dimensions.");
      }
    };
    video.onerror = () => {
      if (current)
        setInfo(
          `${fileSize(f)} · Metadata unavailable. Server validation is required.`,
        );
    };
    video.src = url;
    return () => {
      current = false;
      video.removeAttribute("src");
      video.load();
      URL.revokeObjectURL(url);
    };
  }, [f]);
  const go = async () => {
    if (!f || problem || preflight(f) || lock.current) return;
    lock.current = true;
    const abort = new AbortController();
    active.current = abort;
    jobId.current = "";
    setBusy(true);
    onDirty(true);
    setError("");
    setPhase("Uploading");
    setProgress(null);
    try {
      const id = await api.upload(f, {
        sampling,
        signal: abort.signal,
        onProgress: setProgress,
      });
      jobId.current = id;
      while (!abort.signal.aborted && alive.current) {
        const j = await api.job(id, abort.signal);
        if (abort.signal.aborted) return;
        setPhase(j.status);
        setJobProgress(j.progress);
        if (j.status === "review_required") {
          onDirty(false);
          onReady(id);
          return;
        }
        if (j.status === "failed" || j.status === "cancelled")
          throw new Error(j.error?.message ?? `Job ${j.status}.`);
        await delay(1000, abort.signal);
      }
    } catch (e) {
      if (alive.current && !abort.signal.aborted) setError(errText(e));
    } finally {
      lock.current = false;
      if (alive.current) {
        setBusy(false);
        onDirty(false);
      }
    }
  };
  const cancel = async () => {
    active.current?.abort();
    try {
      if (jobId.current) {
        await api.cancel(jobId.current);
        setPhase("cancelled");
      } else
        setError(
          "Transfer stopped. If the server already received it, check before uploading again.",
        );
    } catch (e) {
      setError(errText(e));
    }
    setCancelPrompt(false);
    setBusy(false);
    onDirty(false);
  };
  return (
    <main className="page upload-page">
      <WorkflowSteps active={busy && phase !== "Uploading" ? 1 : 0} />
      <div className="upload-layout">
        <section className="card upload-card">
          <PrivacyArt />
          <div className="upload-body">
            <h1>Protect personal details in your videos</h1>
            <p>
              {MOCK
                ? "Explore the review workflow with sample detections."
                : "Upload a short video to find and mask sensitive text."}
            </p>
            <input
              hidden
              ref={fileInput}
              type="file"
              aria-label="Video file"
              accept="video/mp4,video/webm,.mp4,.webm"
              disabled={busy}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) select(file);
              }}
            />
            <div
              className={
                "drop" + (dragging ? " dragging" : "") + (f ? " picked" : "")
              }
              onDragOver={(e) => {
                e.preventDefault();
                if (!busy) setDragging(true);
              }}
              onDragLeave={(e) => {
                if (
                  !(e.relatedTarget instanceof Node) ||
                  !e.currentTarget.contains(e.relatedTarget)
                )
                  setDragging(false);
              }}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                const file = e.dataTransfer.files[0];
                if (file) select(file);
              }}
            >
              {!f ? (
                <>
                  <CloudUpload size={46} strokeWidth={1.7} aria-hidden />
                  <h2>
                    {dragging ? "Drop to select" : "Drag & drop a video here"}
                  </h2>
                  <span>or select a file from your computer</span>
                  <button
                    className="pri choose"
                    onClick={() => fileInput.current?.click()}
                  >
                    <FolderOpen aria-hidden />
                    Choose file
                  </button>
                </>
              ) : (
                <>
                  {preview && !unplayable ? (
                    <video
                      aria-label="Selected video preview"
                      src={preview}
                      preload="auto"
                      muted
                      playsInline
                      controls
                      onError={() => setUnplayable(true)}
                    />
                  ) : (
                    <FileVideo size={42} aria-hidden />
                  )}
                  <div className="selection">
                    <strong>{f.name}</strong>
                    <span role="status">
                      {info || (!problem && "Reading video details…")}
                    </span>
                    {unplayable && (
                      <span>Preview unavailable in this browser.</span>
                    )}
                    {info && !unplayable && !problem && !busy && (
                      <span className="success">
                        <CircleCheck size={15} /> Video selected
                      </span>
                    )}
                    <div className="acts">
                      <button
                        disabled={busy}
                        onClick={() => fileInput.current?.click()}
                      >
                        <RefreshCw />
                        Replace
                      </button>
                      <button disabled={busy} onClick={() => select(null)}>
                        <X />
                        Remove file
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
            <div className="limits">
              <span>
                <Video />
                MP4 or WebM
              </span>
              <span>
                <Clock3 />
                Up to 60 s
              </span>
              <span>
                <HardDrive />≤ 200 MiB
              </span>
              <span>
                <Monitor />
                1920 × 1080 max
              </span>
            </div>
            {(error || problem) && (
              <p role="alert" className="err">
                {problem || error}
              </p>
            )}
            <label>
              Scan frequency{" "}
              <select disabled={busy} value={sampling}
                onChange={(e) => setSampling(e.target.value as typeof sampling)}>
                <option value="fixed">Once per second</option>
                <option value="fixed2">Twice per second</option>
                <option value="adaptive">Adaptive to motion and scene changes</option>
              </select>
            </label>
            <p className="mu">
              {sampling === "adaptive"
                ? "Scans more often when text or motion changes. Processing can take longer."
                : "Text that appears between scans may be missed."}
            </p>
            <div className="acts start-actions">
              <button
                className="pri"
                disabled={!f || !info || !!problem || busy}
                onClick={() => void go()}
              >
                {busy ? (
                  <LoaderCircle className="spin" />
                ) : (
                  <Play fill="currentColor" />
                )}
                Start analysis
              </button>
              {busy && (
                <button onClick={() => setCancelPrompt(true)}>Cancel</button>
              )}
            </div>
            {busy && (
              <div className="transfer" role="status">
                {phase === "Uploading"
                  ? progress === null
                    ? "Connecting and uploading…"
                    : progress < 1
                      ? `Uploading ${Math.round(progress * 100)}%`
                      : "Transfer complete; waiting for server validation…"
                  : `${phase} · ${Math.round(jobProgress * 100)}%`}
                <progress
                  max={1}
                  value={
                    phase === "Uploading"
                      ? (progress ?? undefined)
                      : jobProgress
                  }
                />
              </div>
            )}
            {phase === "cancelled" && <p role="status">Job cancelled.</p>}
            {cancelPrompt && (
              <section
                className="dialog"
                role="alertdialog"
                aria-label="Cancel upload"
              >
                <p>Stop this transfer and cancel the created job, if any?</p>
                <button onClick={() => void cancel()}>
                  Confirm cancellation
                </button>
                <button onClick={() => setCancelPrompt(false)}>
                  Keep uploading
                </button>
              </section>
            )}
          </div>
        </section>
        <aside className="guide" aria-label="Video protection information">
          {(
            [
              [
                ScanText,
                "What we detect",
                "Malaysian phone numbers and personal addresses visible in video frames.",
              ],
              [
                ShieldCheck,
                "Local processing",
                MOCK
                  ? "Your file stays in this tab. The demo uses sample results only."
                  : "Your video is sent to the local laptop for processing. Audio is not analysed.",
              ],
              [
                ListChecks,
                "Before you export",
                "Review each detection, then inspect the rendered video before downloading.",
              ],
            ] as const
          ).map(([Icon, title, copy]) => (
            <section className="card" key={title}>
              <span className="tile">
                <Icon />
              </span>
              <div>
                <h2>{title}</h2>
                <p>{copy}</p>
              </div>
            </section>
          ))}
        </aside>
      </div>
    </main>
  );
}
export function preflight(file: File) {
  return !/\.(mp4|webm)$/i.test(file.name)
    ? "Choose MP4 or WebM. Codec support is checked by the server."
    : !file.size
      ? "The selected file is empty."
      : file.size > 200 * 1048576
        ? "File exceeds 200 MiB."
        : "";
}
export function delay(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const stop = () => {
      clearTimeout(timer);
      reject(new DOMException("Stopped", "AbortError"));
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", stop);
      resolve();
    }, ms);
    if (signal.aborted) {
      stop();
      return;
    }
    signal.addEventListener("abort", stop, { once: true });
  });
}
function ReportPage({ jobId }: { jobId: string }) {
  const [report, setReport] = useState<Report | null>(null),
    [error, setError] = useState(""),
    [retry, setRetry] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    setReport(null);
    setError("");
    api
      .report(jobId, abort.signal)
      .then(setReport)
      .catch((e) => {
        if (!abort.signal.aborted) setError(errText(e));
      });
    return () => abort.abort();
  }, [jobId, retry]);
  return (
    <main className="page report-page">
      <Heading icon={FileChartColumn} title="Privacy report">
        {report
          ? `Generated ${report.generated_at} · ${(report.input_video.duration_ms / 1000).toFixed(1)} s · ${report.input_video.width}×${report.input_video.height}`
          : "Detection summary, review decisions and verification."}
      </Heading>
      {error ? (
        <section className="card empty">
          <TriangleAlert />
          <p role="alert" className="err">
            {error}
          </p>
          <button onClick={() => setRetry((n) => n + 1)}>
            <RefreshCw />
            Retry report
          </button>
        </section>
      ) : !report ? (
        <Loading>Loading report…</Loading>
      ) : (
        <>
          <div className="card report-totals">
            {(
              [
                ["Applied masks", report.counts.applied_masks],
                ["Reviewed regions", report.counts.reviewed_regions],
                ["Unresolved risks", report.counts.unresolved_risks],
                [
                  "Reviewed false positives",
                  report.counts.reviewed_false_positives,
                ],
              ] as const
            ).map(([name, count]) => (
              <div key={name}>
                {name}
                <b>{count}</b>
              </div>
            ))}
          </div>
          <div className="report-grid">
            <section className="card">
              <h2>
                <ScanText />
                Detection breakdown
              </h2>
              {(
                [
                  "phone_detections",
                  "address_detections",
                  "uncertain_candidates",
                ] as const
              ).map((key, i) => (
                <Meter
                  key={key}
                  label={
                    [
                      "Phone detections",
                      "Address detections",
                      "Uncertain candidates",
                    ][i] +
                    ": " +
                    report.counts[key]
                  }
                  value={report.counts[key]}
                  max={Math.max(
                    report.counts.phone_detections,
                    report.counts.address_detections,
                    report.counts.uncertain_candidates,
                  )}
                />
              ))}
            </section>
            <section className="card">
              <h2>
                <ShieldCheck />
                Review and verification
              </h2>
              <p>
                Verification:{" "}
                <strong>
                  {report.verification.status.replaceAll("_", " ")}
                </strong>{" "}
                · {report.verification.checked_frame_count} checked frames ·{" "}
                {report.verification.issues.filter((i) => !i.resolved).length}{" "}
                unresolved issues
              </p>
              <p>
                Human review:{" "}
                {report.user_review_complete ? "complete" : "incomplete"} · User
                confirmation:{" "}
                {report.user_confirmed ? "confirmed" : "not confirmed"}
              </p>
              <p>Audio: {report.audio_preservation.replaceAll("_", " ")}</p>
            </section>
            <section className="card">
              <h2>
                <Clock3 />
                Actual processing times
              </h2>
              {(["analysis", "render", "verification"] as const).map(
                (key, i) => (
                  <Meter
                    key={key}
                    label={
                      ["Analysis", "Render", "Verification"][i] +
                      ": " +
                      report.processing_ms[key] +
                      " ms"
                    }
                    value={report.processing_ms[key]}
                    max={Math.max(...Object.values(report.processing_ms))}
                  />
                ),
              )}
            </section>
            <section className="card">
              <h2>
                <Layers />
                Methods
              </h2>
              <dl>
                {Object.entries(report.method_versions).map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
            </section>
            <section className="card">
              <h2>
                <ListChecks />
                Processing timeline
              </h2>
              <dl>
                {Object.entries(report.timeline).map(([k, v]) => (
                  <div key={k}>
                    <dt>{k.replaceAll("_", " ")}</dt>
                    <dd>{v ?? "Not recorded"}</dd>
                  </div>
                ))}
              </dl>
            </section>
            <section className="card">
              <h2>
                <Info />
                Limitations
              </h2>
              <ul>
                {[
                  ...report.limitations,
                  ...report.verification.limitations,
                ].map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
              <p>
                Counts are not accuracy. A verification pass does not guarantee
                privacy.
              </p>
            </section>
          </div>
        </>
      )}
    </main>
  );
}
