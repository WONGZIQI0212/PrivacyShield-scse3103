import { Category, Loading } from "./UI";
import {
  MousePointer2,
  SquareDashed,
  ListPlus,
  Trash2,
  Undo2,
  Redo2,
  CircleX,
  Play,
  Pause,
  Save,
  CheckCheck,
  PanelsTopLeft,
  Layers,
  Check,
  TriangleAlert,
  ScanLine,
  Timer,
  SlidersHorizontal,
  FileVideo,
  X,
} from "lucide-react";
import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import type { PointerEvent } from "react";
import { api, ApiFail, errText, expired, MOCK, sourceUrl } from "./api";
import { boxAt, clipBox, fit, setBoxAt, toDisplay, toOriginal } from "./coords";
import {
  Editor,
  decision,
  editMask,
  remaining,
  type Draft,
} from "./reviewModel";
import {
  evidenceLabels,
  jobSchema,
  type Box,
  type Detection,
  type Job,
  type Mask,
} from "./contracts";
import OutputFlow from "./OutputFlow";
import { jobStep, WorkflowSteps } from "./WorkflowSteps";
type Drag = {
  mode: "draw" | "move" | "resize";
  id: string;
  px: number;
  py: number;
  orig: Box;
  changed: boolean;
} | null;
const countLabel = (n: number, label: string) =>
  `${n} ${label}${n === 1 ? "" : "s"}`;
const sec = (ms: number) => `${(ms / 1000).toFixed(1)}s`;
const labels: Record<Job["status"], string> = {
  queued: "Queued",
  validating: "Validating video",
  analyzing: "Analyzing video",
  review_required: "Review required",
  rendering: "Rendering",
  verifying: "Verifying",
  verification_review: "Verification needs review",
  ready_for_confirmation: "Inspect output and confirm",
  ready: "Ready for download",
  failed: "Failed",
  cancelled: "Cancelled",
};
export default function Studio({
  jobId,
  onDirty = () => {},
}: {
  jobId: string;
  onDirty?: (v: boolean) => void;
}) {
  const [, refresh] = useReducer((n) => n + 1, 0),
    editor = useRef<Editor | null>(null),
    mutation = useRef(false),
    epoch = useRef(0);
  const [loadError, setLoadError] = useState(""),
    [msg, setMsg] = useState(""),
    [retry, setRetry] = useState(0),
    [saving, setSaving] = useState(false),
    [locked, setLocked] = useState(false),
    [cancelAsk, setCancelAsk] = useState(false);
  const [sel, setSel] = useState<string | null>(null),
    [tool, setTool] = useState<"select" | "add">("select"),
    [t, setT] = useState(0),
    [playing, setPlaying] = useState(false),
    [noVideo, setNoVideo] = useState(false),
    [size, setSize] = useState({ cw: 640, ch: 360 }),
    [notes, setNotes] = useState<Record<string, string>>({}),
    [dismissId, setDismissId] = useState<string | null>(null),
    [filter, setFilter] = useState("all"),
    [preview, setPreview] = useState(false);
  const stage = useRef<HTMLDivElement>(null),
    intervalSection = useRef<HTMLDetailsElement>(null),
    maskSection = useRef<HTMLDetailsElement>(null),
    outputSection = useRef<HTMLDetailsElement>(null),
    vref = useRef<HTMLVideoElement>(null),
    drag = useRef<Drag>(null),
    pollController = useRef<AbortController | null>(null),
    alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      onDirty(false);
    };
  }, [onDirty]);
  useEffect(() => {
    const token = ++epoch.current;
    let stop = false,
      timer: ReturnType<typeof setTimeout>;
    editor.current = null;
    setLocked(false);
    setLoadError("");
    setSel(null);
    setT(0);
    setNotes({});
    setDismissId(null);
    setNoVideo(false);
    refresh();
    const poll = async () => {
      if (stop) return;
      if (mutation.current) {
        timer = setTimeout(() => void poll(), 1000);
        return;
      }
      const abort = new AbortController();
      pollController.current = abort;
      try {
        const j = await api.job(jobId, abort.signal);
        if (stop || token !== epoch.current) return;
        if (Date.parse(j.expires_at) <= Date.now()) {
          setLocked(true);
          setLoadError(
            "This job has expired. Return to Upload to start again.",
          );
          return;
        }
        if (mutation.current) {
          timer = setTimeout(() => void poll(), 1000);
          return;
        }
        if (editor.current) editor.current.poll(j);
        else editor.current = new Editor(j);
        setLoadError("");
        refresh();
        if (!["ready", "failed", "cancelled"].includes(j.status))
          timer = setTimeout(() => void poll(), 1000);
      } catch (e) {
        if (stop || token !== epoch.current) return;
        if (mutation.current) {
          timer = setTimeout(() => void poll(), 1000);
          return;
        }
        setLoadError(errText(e));
        if (expired(e)) setLocked(true);
      }
    };
    void poll();
    return () => {
      stop = true;
      clearTimeout(timer);
      pollController.current?.abort();
      epoch.current++;
    };
  }, [jobId, retry]);
  const ed = editor.current,
    job = ed?.job,
    draft = ed?.draft,
    dirty = !!ed?.dirty;
  useEffect(() => {
    if (msg !== "Saved." && msg !== "Review marked complete by the server.")
      return;
    const timer = setTimeout(() => setMsg(""), 4000);
    return () => clearTimeout(timer);
  }, [msg]);
  const activeMaskId = draft?.masks.some((mask) => mask.mask_id === sel)
    ? sel
    : null;
  const outputStage = job ? jobStep(job) : null;
  useEffect(() => {
    if (activeMaskId && maskSection.current) maskSection.current.open = true;
  }, [activeMaskId]);
  useEffect(() => {
    if (outputStage !== null && outputStage >= 3 && outputSection.current)
      outputSection.current.open = true;
  }, [outputStage]);
  useEffect(() => {
    onDirty(dirty || saving);
  }, [dirty, saving, onDirty]);
  useEffect(() => {
    const el = stage.current;
    if (!el) return;
    const observer = new ResizeObserver(() =>
      setSize({ cw: el.clientWidth, ch: el.clientHeight }),
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [!!job?.video]);
  useEffect(() => {
    const video = vref.current;
    if (!video) return;
    let callback = 0,
      animation = 0;
    if (video.requestVideoFrameCallback) {
      const frame: VideoFrameRequestCallback = (_, meta) => {
        setT(Math.round(meta.mediaTime * 1000));
        callback = video.requestVideoFrameCallback(frame);
      };
      callback = video.requestVideoFrameCallback(frame);
    } else {
      const frame = () => {
        if (!video.paused) setT(Math.round(video.currentTime * 1000));
        animation = requestAnimationFrame(frame);
      };
      animation = requestAnimationFrame(frame);
    }
    return () => {
      if (callback) video.cancelVideoFrameCallback(callback);
      cancelAnimationFrame(animation);
    };
  }, [!!job?.video]);
  const seek = useCallback((ms: number) => {
    const duration = editor.current?.job.video?.duration_ms ?? 1;
    const time = Math.min(duration - 1, Math.max(0, Math.round(ms)));
    const video = vref.current;
    if (video && Number.isFinite(video.duration))
      video.currentTime = time / 1000;
    setT(time);
  }, []);
  const change = (fn: (d: Draft) => Draft, record = true) => {
    const current = editor.current;
    if (
      !current ||
      locked ||
      current.conflict ||
      current.job.status !== "review_required"
    )
      return;
    try {
      const next = fn(structuredClone(current.draft));
      jobSchema.parse({ ...current.job, masks: next.masks });
      current.change(() => next, record);
      setMsg("");
      refresh();
    } catch (e) {
      setMsg(errText(e));
    }
  };
  async function save(complete = false) {
    const current = editor.current;
    if (!current || mutation.current || current.conflict || locked) return;
    let snap: ReturnType<Editor["snapshot"]>;
    try {
      snap = current.snapshot(complete);
    } catch (e) {
      setMsg(errText(e));
      return;
    }
    const token = epoch.current;
    mutation.current = true;
    setSaving(true);
    setMsg("Saving…");
    pollController.current?.abort();
    try {
      const result = await api.save(jobId, snap.payload);
      if (!alive.current || token !== epoch.current) return;
      current.saved(snap, result.job);
      setMsg(
        current.dirty
          ? "Saved snapshot. Newer edits are still unsaved."
          : complete
            ? result.job.review_complete
              ? "Review marked complete by the server."
              : "Saved; the server still requires review."
            : "Saved.",
      );
      refresh();
    } catch (e) {
      if (!alive.current || token !== epoch.current) return;
      setMsg("Save failed: " + errText(e));
      if (e instanceof ApiFail && e.code === "REVISION_CONFLICT") {
        try {
          current.conflict = await api.job(jobId);
        } catch {
          current.conflict = current.job;
        }
        refresh();
      }
      if (expired(e)) setLocked(true);
    } finally {
      mutation.current = false;
      if (alive.current) setSaving(false);
    }
  }
  async function cancel() {
    if (mutation.current) return;
    mutation.current = true;
    setSaving(true);
    try {
      await api.cancel(jobId);
      if (vref.current) {
        vref.current.pause();
        vref.current.removeAttribute("src");
        vref.current.load();
      }
      setLocked(true);
      epoch.current++;
      pollController.current?.abort();
      setMsg(
        "Job cancelled by server. Private files are removed by its cleanup policy.",
      );
      setCancelAsk(false);
      if (editor.current)
        editor.current = new Editor({
          ...editor.current.job,
          status: "cancelled",
        });
      refresh();
    } catch (e) {
      setMsg(errText(e));
    } finally {
      mutation.current = false;
      setSaving(false);
    }
  }
  if (!job || !draft || !ed)
    return (
      <div className="page">
        <div className="card">
          {loadError ? (
            <p role="alert" className="err">
              {loadError}
            </p>
          ) : (
            <Loading>Loading job…</Loading>
          )}
          {!locked && loadError && (
            <button onClick={() => setRetry((n) => n + 1)}>
              Retry loading
            </button>
          )}
        </div>
      </div>
    );
  const V = job.video,
    st = { vw: V?.width ?? 1280, vh: V?.height ?? 720, ...size },
    dur = V?.duration_ms ?? 1,
    editable = job.status === "review_required" && !locked && !ed.conflict;
  const masks = draft.masks,
    cur = masks.find((m) => m.mask_id === sel) ?? null,
    curBox = cur ? (boxAt(cur, t) ?? cur.keyframes[0]?.box ?? null) : null;
  const upd = (id: string, fn: (m: Mask) => Mask, record = true) =>
    change((d) => editMask(d, id, fn), record);
  const manual = (time = t): Mask => {
    const start = Math.max(0, Math.min(dur - 1, Math.round(time)));
    return {
      mask_id: crypto.randomUUID(),
      source_detection_id: null,
      track_id: null,
      category: null,
      proposed_category: null,
      style: "solid",
      strength: 1,
      start_ms: start,
      end_ms: Math.min(dur, start + 3000),
      keyframes: [
        {
          time_ms: start,
          box: {
            x: 0,
            y: 0,
            width: Math.min(200, st.vw),
            height: Math.min(80, st.vh),
          },
          source: "user",
        },
      ],
      review_status: "edited",
    };
  };
  const addNumeric = () => {
    const m = manual();
    change((d) => ({ ...d, masks: [...d.masks, m] }));
    setSel(m.mask_id);
  };
  const remove = () => {
    if (!cur) return;
    if (cur.source_detection_id) {
      setMsg("Dismiss the linked detection with a reason to remove its mask.");
      return;
    }
    change((d) => ({
      ...d,
      masks: d.masks.filter((m) => m.mask_id !== cur.mask_id),
    }));
    setSel(null);
  };
  const act = (
    d: Detection,
    action: "accepted" | "dismissed",
    category?: "PHONE" | "ADDRESS" | null,
  ) =>
    change((draft) =>
      decision(
        job,
        draft,
        d.detection_id,
        action,
        category,
        notes[d.detection_id] ?? "",
      ),
    );
  const pt = (event: PointerEvent<SVGSVGElement>) => {
    const r = event.currentTarget.getBoundingClientRect();
    return { x: event.clientX - r.left, y: event.clientY - r.top };
  };
  const down = (event: PointerEvent<SVGSVGElement>) => {
    if (!editable || !V) return;
    const p = pt(event),
      target = event.target as SVGElement,
      id = target.dataset.mask;
    if (id) {
      const m = masks.find((m) => m.mask_id === id),
        b = m && boxAt(m, t);
      setSel(id);
      if (!b) return;
      drag.current = {
        mode: target.dataset.handle ? "resize" : "move",
        id,
        px: p.x,
        py: p.y,
        orig: b,
        changed: false,
      };
      event.currentTarget.setPointerCapture(event.pointerId);
    } else if (tool === "add") {
      const m = manual();
      m.keyframes[0].box = toOriginal(
        { x: p.x, y: p.y, width: 1, height: 1 },
        st,
      );
      change((d) => ({ ...d, masks: [...d.masks, m] }));
      setSel(m.mask_id);
      drag.current = {
        mode: "draw",
        id: m.mask_id,
        px: p.x,
        py: p.y,
        orig: m.keyframes[0].box,
        changed: true,
      };
      event.currentTarget.setPointerCapture(event.pointerId);
    } else setSel(null);
  };
  const move = (event: PointerEvent<SVGSVGElement>) => {
    const d = drag.current;
    if (!d || !editable || !V) return;
    const p = pt(event),
      scale = fit(st).scale,
      dx = (p.x - d.px) / scale,
      dy = (p.y - d.py) / scale;
    let b: Box;
    if (d.mode === "move")
      b = clipBox(
        { ...d.orig, x: d.orig.x + dx, y: d.orig.y + dy },
        V.width,
        V.height,
      );
    else if (d.mode === "resize")
      b = clipBox(
        {
          ...d.orig,
          width: Math.max(1, d.orig.width + dx),
          height: Math.max(1, d.orig.height + dy),
        },
        V.width,
        V.height,
      );
    else
      b = toOriginal(
        {
          x: Math.min(p.x, d.px),
          y: Math.min(p.y, d.py),
          width: Math.max(1, Math.abs(p.x - d.px)),
          height: Math.max(1, Math.abs(p.y - d.py)),
        },
        st,
      );
    upd(d.id, (m) => setBoxAt(m, t, b), !d.changed);
    d.changed = true;
  };
  const up = () => {
    drag.current = null;
    if (tool === "add") setTool("select");
  };
  const retime = (m: Mask, key: "start_ms" | "end_ms", value: number) => {
    if (!Number.isInteger(value)) return;
    const start = key === "start_ms" ? value : m.start_ms,
      end = key === "end_ms" ? value : m.end_ms;
    if (start < 0 || start >= end || end > dur) {
      setMsg("Use integer times inside the video, with start before end.");
      return;
    }
    upd(m.mask_id, (old) => {
      const keys = old.keyframes.filter(
        (k) => k.time_ms >= start && k.time_ms < end,
      );
      if (!keys.length)
        keys.push({
          time_ms: start,
          box: boxAt(old, start) ?? old.keyframes[0].box,
          source: "user",
        });
      return { ...old, start_ms: start, end_ms: end, keyframes: keys };
    });
  };
  const frameTime = (index: number, value: number) => {
    if (!cur) return;
    const copy = structuredClone(cur.keyframes);
    if (
      !Number.isInteger(value) ||
      value < cur.start_ms ||
      value >= cur.end_ms ||
      copy.some((k, i) => i !== index && k.time_ms === value)
    ) {
      setMsg("Keyframe time must be unique and inside the mask interval.");
      return;
    }
    copy[index].time_ms = value;
    upd(cur.mask_id, (m) => ({
      ...m,
      keyframes: copy.sort((a, b) => a.time_ms - b.time_ms),
    }));
  };
  const filterDetection = (d: Detection) =>
    filter === "all"
      ? d.category !== "NON_SENSITIVE" || d.review_status === "unreviewed"
      : filter === "unresolved"
        ? !draft.decisions.some((r) => r.detection_id === d.detection_id)
        : d.category === filter;
  const reviewItems = remaining(job, draft);
  const pendingMasks = masks.filter(
    (m) => m.review_status === "unreviewed",
  ).length;
  const pendingIntervals = job.review_intervals.filter(
    (r) => !draft.resolved.includes(r.interval_id),
  ).length;
  const pendingDetections = reviewItems - pendingMasks - pendingIntervals;
  const visibleSources = new Set(
    masks
      .filter((m) => t >= m.start_ms && t < m.end_ms)
      .map((m) => m.source_detection_id),
  );
  return (
    <>
      <div className="workflow-shell">
        <WorkflowSteps
          active={dirty && job.status === "review_required" ? 2 : jobStep(job)}
        />
      </div>
      <div className="job-strip" role="status">
        <PanelsTopLeft aria-hidden size={16} />
        <strong>{labels[job.status]}</strong> · Revision {job.revision} ·{" "}
        {saving ? "Saving…" : dirty ? "Unsaved changes" : "Saved"}
        {V && ` · ${V.width}×${V.height} · ${sec(V.duration_ms)}`}
      </div>
      {(loadError || msg) && (
        <div className={loadError ? "notice" : "toast"} role="status">
          {loadError || msg}
          {!loadError && (
            <button
              aria-label="Dismiss notification"
              onClick={() => setMsg("")}
            >
              <X />
            </button>
          )}
          {loadError && !locked && (
            <button onClick={() => setRetry((n) => n + 1)}>
              Retry loading (discard draft)
            </button>
          )}
        </div>
      )}
      {ed.conflict && (
        <section className="notice warning" role="alert">
          <h2>Revision conflict</h2>
          <p>
            Your draft remains in memory. Explicitly discard it to reload the
            latest server revision; automatic merging is not supported.
          </p>
          <button
            onClick={() => {
              editor.current = new Editor(ed.conflict!);
              setMsg("Reloaded latest server version.");
              refresh();
            }}
          >
            Discard draft and reload latest
          </button>
        </section>
      )}
      {locked && (
        <p className="notice err" role="alert">
          Job/session unavailable. Return to Upload to start again.
        </p>
      )}
      {cancelAsk && (
        <section className="dialog" role="alertdialog" aria-label="Cancel job">
          <p>Cancel this job and remove its private media?</p>
          <button onClick={() => void cancel()}>Confirm cancellation</button>
          <button onClick={() => setCancelAsk(false)}>Keep job</button>
        </section>
      )}
      <div className="studio">
        <main className="panel studio-player" aria-label="Video preview">
          <div className="stage" ref={stage}>
            {V && (
              <video
                ref={vref}
                src={sourceUrl(jobId)}
                preload="metadata"
                playsInline
                onError={() => setNoVideo(true)}
                onLoadedData={() => setNoVideo(false)}
                onPlay={() => setPlaying(true)}
                onPause={() => setPlaying(false)}
                onTimeUpdate={(e) =>
                  setT(
                    Math.min(
                      dur - 1,
                      Math.round(e.currentTarget.currentTime * 1000),
                    ),
                  )
                }
              />
            )}
            <svg
              aria-label="Mask overlay"
              onPointerDown={down}
              onPointerMove={move}
              onPointerUp={up}
              onPointerCancel={up}
              style={{
                touchAction: "none",
                cursor: tool === "add" ? "crosshair" : "default",
              }}
            >
              {job.detections
                .filter(
                  (d) =>
                    d.category !== "NON_SENSITIVE" &&
                    !visibleSources.has(d.detection_id) &&
                    t >= d.start_ms &&
                    t < d.end_ms &&
                    !draft.decisions.some(
                      (r) =>
                        r.detection_id === d.detection_id &&
                        r.decision === "dismissed",
                    ),
                )
                .map((d) => {
                  const b = toDisplay(d.box, st);
                  return (
                    <g key={d.detection_id}>
                      <rect
                        {...b}
                        className={
                          d.category === "UNCERTAIN"
                            ? "unc"
                            : "candidate " + d.category
                        }
                      />
                      <text x={b.x + 4} y={Math.max(14, b.y - 5)}>
                        {d.category === "UNCERTAIN"
                          ? "! UNCERTAIN"
                          : d.category}
                      </text>
                    </g>
                  );
                })}
              {masks.map((m) => {
                const b = boxAt(m, t);
                if (!b) return null;
                const d = toDisplay(b, st),
                  on = m.mask_id === sel;
                return (
                  <g key={m.mask_id}>
                    <rect
                      data-mask={m.mask_id}
                      {...d}
                      className={`mk ${m.category ?? "UNCERTAIN"}${on ? " on" : ""}`}
                      style={{ fill: preview ? "#000" : "#0002" }}
                    />
                    <text x={d.x + 4} y={Math.max(14, d.y - 5)}>
                      {m.category ?? "UNCERTAIN"} · {m.review_status}
                    </text>
                    {on && (
                      <rect
                        data-mask={m.mask_id}
                        data-handle="1"
                        x={d.x + d.width - 6}
                        y={d.y + d.height - 6}
                        width={12}
                        height={12}
                        className="hd"
                      />
                    )}
                  </g>
                );
              })}
            </svg>
            {(!V || noVideo) && (
              <p className="mu over">
                {V
                  ? "Source video unavailable. Check the server/session or choose a playable staged video."
                  : "Video is still being validated."}
              </p>
            )}
          </div>
          <div className="ctl">
            <button
              disabled={!V || noVideo}
              onClick={() => {
                const v = vref.current;
                if (v)
                  void (playing ? Promise.resolve(v.pause()) : v.play()).catch(
                    () => setMsg("This video cannot play in this browser."),
                  );
              }}
            >
              {playing ? (
                <>
                  <Pause />
                  Pause
                </>
              ) : (
                <>
                  <Play />
                  Play
                </>
              )}
            </button>
            <span className="tab">
              {sec(t)} / {sec(dur)}
            </span>
            <input
              type="range"
              aria-label="Seek"
              min={0}
              max={dur - 1}
              step={1}
              value={t}
              onChange={(e) => seek(+e.target.value)}
            />
          </div>
          <div className="preview-options">
            <label>
              <input
                type="checkbox"
                checked={preview}
                onChange={(e) => setPreview(e.target.checked)}
              />{" "}
              Solid coverage preview
            </label>
            <details className="coverage-detail">
              <summary>Analysis coverage</summary>
              <p className="mu">
                Outlines show source regions. Solid fill approximates all
                styles. Inspect the rendered video for actual blur, pixelation
                and coverage.
              </p>
              <p>
                With candidates: {job.analysis.completed_with_candidates} ·
                Empty: {job.analysis.completed_empty} · Low quality:{" "}
                {job.analysis.low_quality} · Skipped: {job.analysis.skipped} ·
                Failed: {job.analysis.failed} · Rules fallback:{" "}
                {job.analysis.rules_fallback} · Unscanned intervals:{" "}
                {job.analysis.unscanned_intervals}
              </p>
              {job.analysis.warnings.length > 0 && (
                <p className="warning">
                  {job.analysis.warnings
                    .map((warning) =>
                      warning === "FIXED_SAMPLES_NO_TRACKING"
                        ? "Masks use sampled positions. Inspect movement between samples."
                        : warning === "SLOW_OCR"
                          ? "Text recognition is slow. Required full scans continue while optional retries are limited."
                          : warning,
                    )
                    .join(" ")}
                </p>
              )}
              <p className="mu">
                Empty or skipped scans are not proof that the video is clear.
              </p>
            </details>
          </div>
        </main>
        <aside className="panel studio-tools" aria-label="Tools">
          <h2>Tools</h2>
          <fieldset
            className="tool-buttons"
            disabled={!editable}
            aria-label="Mask tools"
          >
            <button
              aria-pressed={tool === "select"}
              onClick={() => setTool("select")}
            >
              <MousePointer2 aria-hidden />
              Select / move
            </button>
            <button
              aria-pressed={tool === "add"}
              onClick={() => setTool("add")}
            >
              <SquareDashed aria-hidden />
              Add mask
            </button>
            <button onClick={addNumeric}>
              <ListPlus aria-hidden />
              Add mask at playhead
            </button>
            <button disabled={!cur} onClick={remove}>
              <Trash2 aria-hidden />
              Delete mask
            </button>

            <button
              disabled={!ed.past.length || saving}
              onClick={() => {
                ed.undo();
                refresh();
              }}
            >
              <Undo2 aria-hidden />
              Undo
            </button>
            <button
              disabled={!ed.future.length || saving}
              onClick={() => {
                ed.redo();
                refresh();
              }}
            >
              <Redo2 aria-hidden />
              Redo
            </button>
          </fieldset>
          <button
            disabled={locked || saving}
            onClick={() => setCancelAsk(true)}
          >
            <CircleX aria-hidden />
            Cancel job
          </button>
        </aside>
        <section className="panel tl" aria-label="Timeline">
          <div className="track-title">
            <h2>
              <Layers />
              Timeline
            </h2>
            <small>
              Drag to move or resize masks. Use Mask settings for numeric edits.
            </small>
          </div>
          <div className="rows">
            <div className="row">
              <span className="head">Video</span>
              <button
                className="bar vid"
                aria-label="Seek on timeline"
                onClick={(e) => {
                  const bounds = e.currentTarget.getBoundingClientRect();
                  seek(
                    e.detail
                      ? ((e.clientX - bounds.left) / bounds.width) * dur
                      : 0,
                  );
                }}
              >
                {[0, 0.25, 0.5, 0.75, 1].map((p) => (
                  <span key={p}>{sec(p * dur)}</span>
                ))}
              </button>
            </div>
            {masks.map((m) => (
              <div className="row" key={m.mask_id}>
                <span className="head">{m.category ?? "UNCERTAIN"}</span>
                <button
                  className={`bar ${m.category ?? "warn"}${m.mask_id === sel ? " on" : ""}`}
                  title={`${m.keyframes.length} keyframes · ${sec(m.start_ms)} to ${sec(m.end_ms)}`}
                  aria-label={`${m.category ?? "Uncertain"} mask ${sec(m.start_ms)} to ${sec(m.end_ms)}`}
                  style={{
                    left: `${(m.start_ms / dur) * 100}%`,
                    width: `${((m.end_ms - m.start_ms) / dur) * 100}%`,
                  }}
                  onClick={() => {
                    setSel(m.mask_id);
                    seek(m.start_ms);
                  }}
                >
                  {m.keyframes.map((k) => (
                    <i
                      key={k.time_ms}
                      className="diamond"
                      title={sec(k.time_ms)}
                      style={{
                        left: `${(100 * (k.time_ms - m.start_ms)) / (m.end_ms - m.start_ms)}%`,
                      }}
                    />
                  ))}
                  <span className="key-count">
                    {m.keyframes.length}{" "}
                    {m.keyframes.length === 1 ? "keyframe" : "keyframes"}
                  </span>
                </button>
              </div>
            ))}
            {job.review_intervals.map((r) => (
              <div className="row" key={r.interval_id}>
                <span className="head">
                  {r.reason === "tracking_gap" ? "Tracking gap" : "Review"}
                </span>
                <button
                  className={
                    "bar warn interval" +
                    (draft.resolved.includes(r.interval_id) ? " resolved" : "")
                  }
                  title={r.reason.replaceAll("_", " ")}
                  aria-label={`${r.reason} ${sec(r.start_ms)}`}
                  style={{
                    left: `${(r.start_ms / dur) * 100}%`,
                    width: `${((r.end_ms - r.start_ms) / dur) * 100}%`,
                  }}
                  onClick={() => {
                    seek(r.start_ms);
                    if (intervalSection.current) {
                      intervalSection.current.open = true;
                      intervalSection.current.scrollIntoView({
                        block: "nearest",
                      });
                    }
                  }}
                >
                  {draft.resolved.includes(r.interval_id) ? (
                    <Check />
                  ) : (
                    <TriangleAlert />
                  )}{" "}
                  {r.reason.replaceAll("_", " ")}
                </button>
              </div>
            ))}
            <div
              className="play"
              style={{ left: `calc(90px + (100% - 90px) * ${t / dur})` }}
            />
          </div>
        </section>
        <aside className="panel review-panel" aria-label="Review">
          <div className="review-actions">
            <h2>
              <ScanLine /> Review <span>{reviewItems} left</span>
            </h2>
            <p className="mu">
              {countLabel(pendingDetections, "detection")} ·{" "}
              {countLabel(pendingMasks, "mask")} ·{" "}
              {countLabel(pendingIntervals, "interval")}
            </p>
            <div className="acts" role="group" aria-label="Review actions">
              <button
                className={dirty ? "pri" : undefined}
                disabled={!dirty || saving || !editable}
                onClick={() => void save(false)}
              >
                <Save aria-hidden />
                Save
              </button>
              <button
                className={!dirty && reviewItems === 0 ? "pri" : undefined}
                disabled={
                  dirty ||
                  reviewItems > 0 ||
                  saving ||
                  !editable ||
                  job.review_complete
                }
                onClick={() => void save(true)}
              >
                <CheckCheck aria-hidden />
                Mark review complete
              </button>
            </div>
            {editable && !job.review_complete && (
              <p className="mu">
                {reviewItems > 0
                  ? pendingDetections
                    ? "Accept or dismiss each detection."
                    : pendingIntervals
                      ? "Check each open interval on the timeline."
                      : "Review unconfirmed masks in Mask settings."
                  : dirty
                    ? "Save your edits before completing review."
                    : "Mark review complete to enable rendering."}
              </p>
            )}
          </div>
          <div className="review-sections">
            <details className="inspector-section" open>
              <summary aria-label="Detections">
                <ScanLine />
                Detections <span>{job.detections.length}</span>
              </summary>
              <p className="mu">
                Scores are model outputs with no calibrated probability.
              </p>
              <label>
                Filter detections
                <select
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option value="all">All review candidates</option>
                  <option value="PHONE">Phone</option>
                  <option value="ADDRESS">Address</option>
                  <option value="UNCERTAIN">Uncertain</option>
                  <option value="unresolved">Unresolved</option>
                </select>
              </label>
              {!job.detections.length && (
                <p>
                  No detections returned. Inspect the full video and coverage;
                  add manual masks if needed.
                </p>
              )}
              <ul className="list">
                {job.detections.filter(filterDetection).map((d) => {
                  const mask = masks.find(
                      (m) => m.source_detection_id === d.detection_id,
                    ),
                    review = draft.decisions.find(
                      (r) => r.detection_id === d.detection_id,
                    ),
                    status =
                      review?.decision ??
                      mask?.review_status ??
                      d.review_status;
                  return (
                    <li
                      key={d.detection_id}
                      className={mask && mask.mask_id === sel ? "selected" : ""}
                    >
                      <button
                        className="item"
                        onClick={() => {
                          seek(d.start_ms);
                          setSel(mask?.mask_id ?? null);
                        }}
                      >
                        <span className="item-title">
                          <Category name={d.category} />
                          <small>
                            {sec(d.start_ms)}–{sec(d.end_ms)}
                          </small>
                        </span>
                        Score {d.confidence.toFixed(2)} {d.text_preview}
                        <br />
                        <small>
                          {d.evidence
                            .map((e) => evidenceLabels[e.code])
                            .join(", ")}{" "}
                          · {status}
                        </small>
                      </button>
                      {d.category === "UNCERTAIN" && (
                        <p className="mu">
                          Suggested category: {d.proposed_category ?? "none"}
                        </p>
                      )}
                      <fieldset
                        className="detection-actions"
                        disabled={!editable}
                        aria-label="Detection actions"
                      >
                        <span className="acts">
                          {d.category === "UNCERTAIN" ? (
                            <>
                              <button onClick={() => act(d, "accepted", null)}>
                                Keep uncertain mask
                              </button>
                              <button
                                onClick={() => act(d, "accepted", "PHONE")}
                              >
                                Mask as phone
                              </button>
                              <button
                                onClick={() => act(d, "accepted", "ADDRESS")}
                              >
                                Mask as address
                              </button>
                            </>
                          ) : (
                            <button onClick={() => act(d, "accepted")}>
                              Accept
                            </button>
                          )}
                          <button
                            aria-expanded={dismissId === d.detection_id}
                            onClick={() =>
                              setDismissId(
                                dismissId === d.detection_id
                                  ? null
                                  : d.detection_id,
                              )
                            }
                          >
                            Dismiss
                          </button>
                        </span>
                        {dismissId === d.detection_id && (
                          <>
                            <label>
                              Dismissal reason (no personal details)
                              <input
                                maxLength={300}
                                value={notes[d.detection_id] ?? ""}
                                onChange={(e) =>
                                  setNotes({
                                    ...notes,
                                    [d.detection_id]: e.target.value,
                                  })
                                }
                              />
                            </label>
                            <button
                              disabled={!notes[d.detection_id]?.trim()}
                              onClick={() => {
                                act(d, "dismissed");
                                setDismissId(null);
                              }}
                            >
                              Confirm dismissal
                            </button>
                          </>
                        )}
                      </fieldset>
                    </li>
                  );
                })}
              </ul>
            </details>
            <details className="inspector-section" ref={intervalSection}>
              <summary>
                <Timer />
                Review intervals <span>{pendingIntervals} open</span>
              </summary>
              {!job.review_intervals.length && (
                <p className="mu">No review intervals.</p>
              )}
              <ul className="list">
                {job.review_intervals.map((r) => {
                  const ok = draft.resolved.includes(r.interval_id);
                  return (
                    <li key={r.interval_id}>
                      <button className="item" onClick={() => seek(r.start_ms)}>
                        {ok ? "✓" : "!"} {r.reason.replaceAll("_", " ")}{" "}
                        {sec(r.start_ms)}–{sec(r.end_ms)} ·{" "}
                        {ok ? "resolved" : "needs action"}
                      </button>
                      <button
                        disabled={!editable}
                        onClick={() =>
                          change((d) => ({
                            ...d,
                            resolved: ok
                              ? d.resolved.filter((id) => id !== r.interval_id)
                              : [...d.resolved, r.interval_id],
                          }))
                        }
                      >
                        {ok ? "Reopen interval" : "I checked this"}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </details>
            <details className="inspector-section" ref={maskSection}>
              <summary>
                <SlidersHorizontal />
                Mask settings <span>{masks.length}</span>
              </summary>
              {masks.length > 0 && (
                <label>
                  Selected region
                  <select
                    value={sel ?? ""}
                    onChange={(e) => setSel(e.target.value || null)}
                  >
                    <option value="">No selection</option>
                    {masks.map((m, i) => (
                      <option key={m.mask_id} value={m.mask_id}>
                        Mask {i + 1} · {m.category ?? "UNCERTAIN"}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {cur && curBox && (
                <fieldset disabled={!editable}>
                  <legend>Selected mask</legend>
                  <div className="property-grid">
                    {(["x", "y", "width", "height"] as const).map((k) => (
                      <label key={k}>
                        {k}
                        <input
                          type="number"
                          step={1}
                          value={curBox[k]}
                          onChange={(e) => {
                            const value = Number(e.target.value);
                            if (Number.isFinite(value))
                              upd(cur.mask_id, (m) =>
                                setBoxAt(
                                  m,
                                  t,
                                  clipBox(
                                    { ...curBox, [k]: value },
                                    st.vw,
                                    st.vh,
                                  ),
                                ),
                              );
                          }}
                        />
                      </label>
                    ))}
                    <label>
                      start ms
                      <input
                        type="number"
                        step={1}
                        value={cur.start_ms}
                        onChange={(e) =>
                          retime(cur, "start_ms", +e.target.value)
                        }
                      />
                    </label>
                    <label>
                      end ms
                      <input
                        type="number"
                        step={1}
                        value={cur.end_ms}
                        onChange={(e) => retime(cur, "end_ms", +e.target.value)}
                      />
                    </label>
                    <label>
                      style
                      <select
                        value={cur.style}
                        onChange={(e) =>
                          upd(cur.mask_id, (m) => ({
                            ...m,
                            style: e.target.value as Mask["style"],
                            strength:
                              e.target.value === "solid" ? 1 : m.strength,
                          }))
                        }
                      >
                        <option value="solid">Solid</option>
                        <option value="blur">Blur</option>
                        <option value="pixelate">Pixelate</option>
                      </select>
                    </label>
                    <label>
                      strength (1–10)
                      <input
                        type="number"
                        min={1}
                        max={10}
                        step={1}
                        disabled={cur.style === "solid"}
                        value={cur.strength}
                        onChange={(e) =>
                          upd(cur.mask_id, (m) => ({
                            ...m,
                            strength: +e.target.value,
                          }))
                        }
                      />
                    </label>
                    <label>
                      type
                      <select
                        value={cur.category ?? ""}
                        onChange={(e) =>
                          upd(cur.mask_id, (m) => ({
                            ...m,
                            category: (e.target.value ||
                              null) as Mask["category"],
                            proposed_category: (e.target.value ||
                              null) as Mask["category"],
                          }))
                        }
                      >
                        <option value="">UNCERTAIN / unresolved</option>
                        <option>PHONE</option>
                        <option>ADDRESS</option>
                      </select>
                    </label>
                  </div>
                  <h3>Keyframes</h3>
                  <button
                    onClick={() => {
                      const time = Math.max(
                        cur.start_ms,
                        Math.min(cur.end_ms - 1, t),
                      );
                      if (cur.keyframes.some((k) => k.time_ms === time)) {
                        setMsg("A keyframe already exists at this time.");
                        return;
                      }
                      upd(cur.mask_id, (m) => ({
                        ...m,
                        keyframes: [
                          ...m.keyframes,
                          {
                            time_ms: time,
                            box: curBox,
                            source: "user" as const,
                          },
                        ].sort((a, b) => a.time_ms - b.time_ms),
                      }));
                    }}
                  >
                    Add keyframe at playhead
                  </button>
                  {cur.keyframes.map((k, i) => (
                    <div className="keyframe" key={k.time_ms}>
                      <button onClick={() => seek(k.time_ms)}>
                        Seek keyframe {i + 1}
                      </button>
                      <label>
                        Keyframe {i + 1} time (ms)
                        <input
                          type="number"
                          step={1}
                          value={k.time_ms}
                          onChange={(e) => frameTime(i, +e.target.value)}
                        />
                      </label>
                      <button
                        disabled={cur.keyframes.length === 1}
                        onClick={() =>
                          upd(cur.mask_id, (m) => ({
                            ...m,
                            keyframes: m.keyframes.filter(
                              (_, index) => index !== i,
                            ),
                          }))
                        }
                      >
                        Remove keyframe {i + 1}
                      </button>
                    </div>
                  ))}
                  <p className="mu">
                    Solid is the default. Blur and pixelation are less robust.
                    Keyframes interpolate within the mask interval; known
                    tracking gaps still require review.
                  </p>
                </fieldset>
              )}
              {!cur && (
                <p className="mu">
                  Select a mask on the video or timeline to edit it.
                </p>
              )}
            </details>
            <details className="inspector-section" ref={outputSection}>
              <summary>
                <FileVideo />
                Output{" "}
                <span>{job.verification.status.replaceAll("_", " ")}</span>
              </summary>
              <OutputFlow
                job={job}
                dirty={dirty}
                disabled={locked || !!ed.conflict || saving}
                onJob={(next) => {
                  ed.poll(next);
                  refresh();
                }}
                onBusy={(value) => {
                  mutation.current = value;
                  setSaving(value);
                }}
                onError={(e) => {
                  if (expired(e)) setLocked(true);
                }}
                onSeek={seek}
              />
            </details>
          </div>
        </aside>
      </div>
    </>
  );
}
