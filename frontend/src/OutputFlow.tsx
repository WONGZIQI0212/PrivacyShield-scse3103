import { Download, Film, CheckCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errText, MOCK, previewUrl, exportUrl } from "./api";
import { canConfirm, canExport } from "./reviewModel";
import type { Job } from "./contracts";
export default function OutputFlow({
  job,
  dirty,
  disabled,
  onJob,
  onBusy,
  onError,
  onSeek,
}: {
  job: Job;
  dirty: boolean;
  disabled: boolean;
  onJob: (j: Job) => void;
  onBusy: (v: boolean) => void;
  onError: (e: unknown) => void;
  onSeek: (time: number) => void;
}) {
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [inspected, setInspected] = useState(false),
    [loaded, setLoaded] = useState(false),
    [notes, setNotes] = useState<Record<string, string>>({});
  const active = useRef(false),
    mounted = useRef(true),
    signature = `${job.revision}:${job.verification.finished_at ?? ""}`;
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  useEffect(() => {
    setLoaded(false);
    setInspected(false);
    setError("");
  }, [signature]);
  async function act(fn: () => Promise<Job>) {
    if (active.current || dirty || disabled) return;
    active.current = true;
    setBusy(true);
    onBusy(true);
    setError("");
    try {
      const next = await fn();
      if (mounted.current) onJob(next);
    } catch (e) {
      if (mounted.current) {
        setError(errText(e));
        onError(e);
      }
    } finally {
      active.current = false;
      if (mounted.current) {
        setBusy(false);
        onBusy(false);
      }
    }
  }
  const outputAvailable = [
    "verifying",
    "verification_review",
    "ready_for_confirmation",
    "ready",
  ].includes(job.status);
  const verification = job.verification;
  const designPreview = job.analysis.warnings.includes("FIXED_SAMPLES_NO_TRACKING");
  return (
    <section className="output-flow" aria-label="Render and verification">
      <h3>Render &amp; verify</h3>
      <p className="mu">Job expires {new Date(job.expires_at).toLocaleString()}.</p>
      {designPreview && (
        <p className="warning">
          Design preview. You can save edits. Tracking, rendering and export are
          unavailable. The original video remains unprotected.
        </p>
      )}
      <p>
        Verification:{" "}
        <strong>{verification.status.replaceAll("_", " ")}</strong> ·{" "}
        {verification.checked_frame_count} checked frames ·{" "}
        {verification.checked_interval_count} checked intervals
      </p>
      {["rendering", "verifying"].includes(job.status) && (
        <p role="status">
          {job.status} · {Math.round(job.progress * 100)}%
          <progress value={job.progress} max={1} />
        </p>
      )}
      {verification.status === "failed" && (
        <p className="warning" role="alert">
          The verification check failed technically. This is not a pass; export
          remains blocked.
        </p>
      )}
      {verification.issues.map((issue) => (
        <div className="verification-issue" key={issue.issue_id}>
          <strong>
            {issue.category} · {issue.reason.replaceAll("_", " ")}
          </strong>
          <p>
            {(issue.start_ms / 1000).toFixed(1)}–
            {(issue.end_ms / 1000).toFixed(1)} s ·{" "}
            {issue.resolved ? "resolved" : "unresolved"}
          </p>
          <button onClick={() => onSeek(issue.start_ms)}>Seek to issue</button>
          {!issue.resolved && (
            <>
              <label>
                Issue disposition note (no personal details)
                <input
                  maxLength={300}
                  value={notes[issue.issue_id] ?? ""}
                  onChange={(e) =>
                    setNotes({ ...notes, [issue.issue_id]: e.target.value })
                  }
                />
              </label>
              <div className="acts">
                <button
                  disabled={dirty || disabled || busy}
                  onClick={() =>
                    void act(() =>
                      api.resolve(
                        job.job_id,
                        job.revision,
                        [issue.issue_id],
                        "re_edit",
                        notes[issue.issue_id] ?? "",
                      ),
                    )
                  }
                >
                  Correct masks and reverify
                </button>
                <button
                  disabled={
                    issue.reason !== "residual_ocr" || dirty || disabled || busy || !notes[issue.issue_id]?.trim()
                  }
                  onClick={() =>
                    void act(() =>
                      api.resolve(
                        job.job_id,
                        job.revision,
                        [issue.issue_id],
                        "dismiss_false_positive",
                        notes[issue.issue_id].trim(),
                      ),
                    )
                  }
                >
                  Record false positive for the next render
                </button>
              </div>
            </>
          )}
        </div>
      ))}
      {verification.limitations.length > 0 && (
        <ul>
          {verification.limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}
      <button
        className="pri"
        disabled={
          MOCK ||
          designPreview ||
          dirty ||
          disabled ||
          busy ||
          job.status !== "review_required" ||
          !job.review_complete
        }
        onClick={() => void act(() => api.render(job.job_id, job.revision))}
      >
        <Film />
        Render
      </button>
      {MOCK && (
        <p className="mu">
          Development fixtures cannot render, verify, confirm or export. Connect
          the real backend.
        </p>
      )}
      {!job.review_complete && (
        <p className="mu">
          Save all decisions and mark review complete before rendering.
        </p>
      )}
      {dirty && (
        <p className="warning">
          Save changes first. Existing output does not represent the unsaved
          draft.
        </p>
      )}
      {outputAvailable && !MOCK && (
        <div className="rendered-preview">
          <h3>Rendered output preview</h3>
          <video
            key={signature}
            controls
            preload="auto"
            playsInline
            src={previewUrl(job.job_id)}
            onLoadedData={() => setLoaded(true)}
            onError={() => {
              setLoaded(false);
              setInspected(false);
              setError(
                "Rendered output could not be loaded. Check the authenticated media route, session and codec.",
              );
            }}
          />
          <p className="mu">
            Inspect the actual rendered output. A preview is not final export.
          </p>
          <label>
            <input
              type="checkbox"
              checked={inspected}
              disabled={!loaded || dirty || busy}
              onChange={(e) => setInspected(e.target.checked)}
            />
            I inspected this rendered output and acknowledge the detection
            limitations.
            {job.video?.audio_preservation === "unsupported" &&
              " I accept that this output has no audio."}
          </label>
          <button
            disabled={
              !canConfirm(job) ||
              dirty ||
              disabled ||
              busy ||
              !loaded ||
              !inspected
            }
            onClick={() =>
              void act(() => api.confirm(job.job_id, job.revision))
            }
          >
            <CheckCheck />
            Confirm reviewed output
          </button>
        </div>
      )}
      {canExport(job) && !dirty && !MOCK && (
        <p>
          <a className="btn" href={exportUrl(job.job_id)} download>
            <Download />
            Download protected video
          </a>
          <br />
          <small>
            Verification found no unresolved candidate in checked frames. It
            does not guarantee privacy.
          </small>
        </p>
      )}
      {error && (
        <p role="alert" className="warning">
          {error}
        </p>
      )}
    </section>
  );
}
