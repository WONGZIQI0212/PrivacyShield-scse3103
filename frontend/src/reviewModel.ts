import {
  jobSchema,
  reviewSchema,
  type Job,
  type Mask,
  type Review,
  type DetectionReview,
} from "./contracts";
export type Draft = {
  masks: Mask[];
  decisions: DetectionReview[];
  resolved: string[];
};
export const initialDraft = (j: Job): Draft => ({
  masks: structuredClone(j.masks),
  resolved: j.review_intervals
    .filter((r) => r.resolved)
    .map((r) => r.interval_id),
  decisions: j.detections
    .filter((d) => d.review_status !== "unreviewed")
    .map((d) => ({
      detection_id: d.detection_id,
      decision: d.review_status as DetectionReview["decision"],
      ...(d.category === "UNCERTAIN"
        ? {
            resolved_category:
              j.masks.find((m) => m.source_detection_id === d.detection_id)
                ?.category ?? null,
          }
        : {}),
    })),
});
export const remaining = (j: Job, d: Draft) =>
  j.detections.filter(
    (x) => !d.decisions.some((r) => r.detection_id === x.detection_id),
  ).length +
  j.review_intervals.filter((x) => !d.resolved.includes(x.interval_id)).length +
  d.masks.filter((m) => m.review_status === "unreviewed").length;
export function decision(
  j: Job,
  draft: Draft,
  id: string,
  action: "accepted" | "dismissed",
  category?: "PHONE" | "ADDRESS" | null,
  note = "",
): Draft {
  const d = j.detections.find((d) => d.detection_id === id);
  if (!d) throw new Error("Unknown detection");
  if (action === "dismissed" && !note.trim())
    throw new Error("Enter a dismissal reason without personal details.");
  const cat =
    category !== undefined
      ? category
      : d.category === "PHONE" || d.category === "ADDRESS"
        ? d.category
        : null;
  let masks = draft.masks
    .filter((m) => action !== "dismissed" || m.source_detection_id !== id)
    .map((m) =>
      m.source_detection_id === id
        ? {
            ...m,
            category: cat,
            proposed_category: cat ?? d.proposed_category,
            review_status: "accepted" as const,
          }
        : m,
    );
  if (action === "accepted" && !masks.some((m) => m.source_detection_id === id))
    masks = [
      ...masks,
      {
        mask_id: crypto.randomUUID(),
        source_detection_id: id,
        track_id: d.track_id,
        category: cat,
        proposed_category: cat ?? d.proposed_category,
        style: "solid",
        strength: 1,
        start_ms: d.start_ms,
        end_ms: d.end_ms,
        keyframes: [{ time_ms: d.start_ms, box: d.box, source: "detected" }],
        review_status: "accepted",
      },
    ];
  return {
    ...draft,
    masks,
    decisions: [
      ...draft.decisions.filter((r) => r.detection_id !== id),
      {
        detection_id: id,
        decision: action,
        ...(d.category === "UNCERTAIN" ? { resolved_category: cat } : {}),
        ...(note.trim() ? { note: note.trim() } : {}),
      },
    ],
  };
}
export function editMask(d: Draft, id: string, fn: (m: Mask) => Mask): Draft {
  const target = d.masks.find((m) => m.mask_id === id);
  if (!target) throw new Error("Select an existing mask.");
  const changed = fn(structuredClone(target));
  return {
    ...d,
    masks: d.masks.map((m) =>
      m.mask_id === id ? { ...changed, review_status: "edited" } : m,
    ),
    decisions: target.source_detection_id
      ? [
          ...d.decisions.filter(
            (r) => r.detection_id !== target.source_detection_id,
          ),
          {
            detection_id: target.source_detection_id,
            decision: "edited",
            resolved_category: changed.category,
          },
        ]
      : d.decisions,
  };
}
export function reviewPayload(j: Job, d: Draft, complete = false): Review {
  jobSchema.parse({ ...j, masks: d.masks });
  const valid = new Set(j.detections.map((x) => x.detection_id));
  if (
    new Set(d.decisions.map((x) => x.detection_id)).size !==
      d.decisions.length ||
    d.decisions.some((x) => !valid.has(x.detection_id))
  )
    throw new Error("Review contains duplicate or unknown detections.");
  if (
    new Set(d.resolved).size !== d.resolved.length ||
    d.resolved.some((x) => !j.review_intervals.some((r) => r.interval_id === x))
  )
    throw new Error("Review contains invalid intervals.");
  for (const r of d.decisions) {
    if (
      r.decision === "dismissed" &&
      j.detections.find((x) => x.detection_id === r.detection_id)
        ?.review_status !== "dismissed" &&
      !r.note?.trim()
    )
      throw new Error("Dismissed candidates need a reason.");
  }
  if (complete && remaining(j, d) > 0)
    throw new Error(
      "Review every detection, mask and required interval first.",
    );
  return reviewSchema.parse({
    revision: j.revision,
    masks: d.masks,
    detection_reviews: d.decisions,
    resolved_interval_ids: d.resolved,
    review_complete: complete,
  });
}
export class Editor {
  job: Job;
  draft: Draft;
  conflict: Job | null = null;
  past: Draft[] = [];
  future: Draft[] = [];
  version = 0;
  private baseline: string;
  constructor(j: Job) {
    this.job = structuredClone(j);
    this.draft = initialDraft(j);
    this.baseline = JSON.stringify(this.draft);
  }
  get dirty() {
    return JSON.stringify(this.draft) !== this.baseline;
  }
  change(fn: (d: Draft) => Draft, record = true) {
    if (record) {
      this.past = [...this.past.slice(-49), structuredClone(this.draft)];
      this.future = [];
    }
    this.draft = fn(structuredClone(this.draft));
    this.version++;
  }
  undo() {
    const p = this.past.pop();
    if (p) {
      this.future.unshift(this.draft);
      this.draft = p;
      this.version++;
    }
  }
  redo() {
    const n = this.future.shift();
    if (n) {
      this.past.push(this.draft);
      this.draft = n;
      this.version++;
    }
  }
  snapshot(complete = false) {
    return {
      version: this.version,
      draft: structuredClone(this.draft),
      payload: reviewPayload(this.job, this.draft, complete),
    };
  }
  saved(s: ReturnType<Editor["snapshot"]>, job: Job) {
    this.job = job;
    const normalized = {
      ...s.draft,
      masks: structuredClone(job.masks),
      resolved: job.review_intervals
        .filter((i) => i.resolved)
        .map((i) => i.interval_id),
    };
    this.baseline = JSON.stringify(normalized);
    if (this.version === s.version) this.draft = normalized;
    this.conflict = null;
  }
  poll(next: Job) {
    if (this.dirty && this.job.revision !== next.revision) {
      this.conflict = next;
      return;
    }
    if (this.job.revision !== next.revision) {
      this.draft = initialDraft(next);
      this.baseline = JSON.stringify(this.draft);
      this.past = [];
      this.future = [];
    }
    this.job = next;
  }
}
export const canExport = (j: Job) =>
  j.status === "ready" &&
  j.review_complete &&
  j.user_confirmed &&
  j.verification.status === "passed" &&
  j.verification.issues.every((i) => i.resolved);
export const canConfirm = (j: Job) =>
  j.status === "ready_for_confirmation" &&
  j.review_complete &&
  j.verification.status === "passed" &&
  j.verification.issues.every((i) => i.resolved);
