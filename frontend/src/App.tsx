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
    ["upload", "Upload", "/"],
    ["studio", "Review Studio", lastId ? `/jobs/${lastId}/review` : ""],
    ["live", "Live Camera", "/camera"],
    ["report", "Report", lastId ? `/jobs/${lastId}/report` : ""],
  ] as const;
  return (
    <>
      <a className="skip" href="#workspace">
        Skip to workspace
      </a>
      <nav aria-label="Main">
        <b>PrivacyShield</b>
        {tabs.map(([key, label, url]) => (
          <button
            key={key}
            disabled={!url}
            title={url ? "" : "Upload a video first"}
            aria-current={p === key ? "page" : undefined}
            onClick={() => navigate(url)}
          >
            {label}
          </button>
        ))}
        <button
          aria-current={p === "lab" ? "page" : undefined}
          onClick={() => navigate("/lab")}
        >
          Evaluation Lab
        </button>
      </nav>
      <div className="health" role="status">
        {health}
      </div>
      {pwa.offline && (
        <p className="notice warning" role="status">
          Offline shell only. Video analysis requires a connection to the laptop
          backend.
        </p>
      )}
      {(pwa.installAvailable || pwa.updateAvailable || pwa.message) && (
        <div className="notice">
          {pwa.installAvailable && (
            <button onClick={() => void pwa.install()}>Install app</button>
          )}
          {pwa.updateAvailable && (
            <button disabled={dirty} onClick={pwa.update}>
              Update app when idle
            </button>
          )}
          <p role="status">{pwa.message}</p>
        </div>
      )}
      {MOCK && (
        <p className="mock-banner" role="status">
          <strong>Development mock only.</strong> Sample detections and counts
          are artificial. The selected file stays in browser memory; no OCR or
          protected export is produced.
        </p>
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
      <div id="workspace">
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
        Detection can miss text. Review the video and rendered output before
        sharing. Malaysian phone numbers and personal addresses only.
      </footer>
    </>
  );
}
function Upload({
  onReady,
  onDirty,
}: {
  onReady: (id: string) => void;
  onDirty: (v: boolean) => void;
}) {
  const [f, setF] = useState<File | null>(null),
    [info, setInfo] = useState(""),
    [busy, setBusy] = useState(false),
    [progress, setProgress] = useState<number | null>(null),
    [phase, setPhase] = useState(""),
    [jobProgress, setJobProgress] = useState(0),
    [error, setError] = useState(""),
    [problem, setProblem] = useState(""),
    [cancelPrompt, setCancelPrompt] = useState(false);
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
    video.preload = "metadata";
    video.onloadedmetadata = () => {
      if (current) {
        setInfo(
          `${(f.size / 1048576).toFixed(1)} MiB · ${Number.isFinite(video.duration) ? video.duration.toFixed(1) : "unknown"} s · ${video.videoWidth}×${video.videoHeight}`,
        );
        if (Number.isFinite(video.duration) && video.duration > 60)
          setProblem("Video exceeds the 60-second default limit.");
        if (video.videoWidth > 1920 || video.videoHeight > 1080)
          setProblem("Video exceeds the 1920×1080 default dimensions.");
      }
      URL.revokeObjectURL(url);
    };
    video.onerror = () => {
      if (current)
        setInfo(
          `${(f.size / 1048576).toFixed(1)} MiB · Metadata unavailable; server validation is required`,
        );
      URL.revokeObjectURL(url);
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
    <div className="page">
      <WorkflowSteps active={busy && phase !== "Uploading" ? 1 : 0} />
      <div className="card">
        <h1>Protect personal details in your videos</h1>
        <p>
          Finds Malaysian phone numbers and addresses. Processing stays on your
          laptop. You must review the result before export.
        </p>
        <label>
          Video (MP4 or WebM, up to 60 s, 200 MiB, 1920×1080)
          <br />
          <input
            type="file"
            accept="video/mp4,video/webm,.mp4,.webm"
            disabled={busy}
            onChange={(e) => {
              setF(e.target.files?.[0] ?? null);
              setError("");
            }}
          />
        </label>
        <div
          className="drop"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (!busy) setF(e.dataTransfer.files[0] ?? null);
          }}
        >
          You can also drop a video here.
        </div>
        {f && (
          <p>
            {f.name} · {info}{" "}
            <button disabled={busy} onClick={() => setF(null)}>
              Remove file
            </button>
          </p>
        )}
        {(error || problem) && (
          <p role="alert" className="err">
            {problem || error}
          </p>
        )}
        <div className="acts">
          <button
            className="pri"
            disabled={!f || !!problem || busy}
            onClick={() => void go()}
          >
            Start analysis
          </button>
          {busy && (
            <button onClick={() => setCancelPrompt(true)}>Cancel</button>
          )}
        </div>
        {busy && (
          <div role="status">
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
                phase === "Uploading" ? (progress ?? undefined) : jobProgress
              }
            />
          </div>
        )}
        {phase === "cancelled" && <p role="status">Job cancelled.</p>}
        {cancelPrompt && (
          <section role="alertdialog" aria-label="Cancel upload">
            <p>Stop this transfer and cancel the created job, if any?</p>
            <button onClick={() => void cancel()}>Confirm cancellation</button>
            <button onClick={() => setCancelPrompt(false)}>
              Keep uploading
            </button>
          </section>
        )}
      </div>
    </div>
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
    <div className="page">
      <div className="card">
        <h1>Privacy report</h1>
        {error ? (
          <>
            <p role="alert" className="err">
              {error}
            </p>
            <button onClick={() => setRetry((n) => n + 1)}>Retry report</button>
          </>
        ) : !report ? (
          <p role="status">Loading report…</p>
        ) : (
          <>
            <p>
              Generated: {report.generated_at} · Duration:{" "}
              {(report.input_video.duration_ms / 1000).toFixed(1)} s ·{" "}
              {report.input_video.width}×{report.input_video.height}
            </p>
            <p>
              Phone detections: {report.counts.phone_detections} · Address
              detections: {report.counts.address_detections} · Uncertain
              candidates: {report.counts.uncertain_candidates}
            </p>
            <p>
              Applied masks: {report.counts.applied_masks} · Reviewed regions:{" "}
              {report.counts.reviewed_regions} · Unresolved risks:{" "}
              {report.counts.unresolved_risks} · Reviewed false positives:{" "}
              {report.counts.reviewed_false_positives}
            </p>
            <p>
              Human review:{" "}
              {report.user_review_complete ? "complete" : "incomplete"} · User
              confirmation:{" "}
              {report.user_confirmed ? "confirmed" : "not confirmed"} · Audio:{" "}
              {report.audio_preservation}
            </p>
            <p>
              Verification:{" "}
              <strong>{report.verification.status.replaceAll("_", " ")}</strong>{" "}
              · {report.verification.checked_frame_count} checked frames ·{" "}
              {report.verification.issues.filter((i) => !i.resolved).length}{" "}
              unresolved issues
            </p>
            <h2>Methods</h2>
            <dl>
              {Object.entries(report.method_versions).map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <h2>Actual processing times</h2>
            <p>
              Analysis: {report.processing_ms.analysis} ms · Render:{" "}
              {report.processing_ms.render} ms · Verification:{" "}
              {report.processing_ms.verification} ms
            </p>
            <h2>Processing timeline</h2>
            <dl>
              {Object.entries(report.timeline).map(([name, time]) => (
                <div key={name}>
                  <dt>{name.replaceAll("_", " ")}</dt>
                  <dd>{time ?? "Not recorded"}</dd>
                </div>
              ))}
            </dl>
            <h2>Limitations</h2>
            <ul>
              {[...report.limitations, ...report.verification.limitations].map(
                (l, i) => (
                  <li key={i}>{l}</li>
                ),
              )}
            </ul>
            <p>
              Counts are not accuracy. A verification pass does not guarantee
              privacy.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
