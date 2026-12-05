// Temporary contract-v3 schemas transcribed from CONTRACTS.md.
// Replace with P3's generated OpenAPI types and provider fixtures when published.
import { z } from "zod";

const id = z.uuid().refine((value) => value[14] === "4", "UUIDv4 required");
const integer = z.number().int().nonnegative();
const score = z.number().min(0).max(1);
export const sensitive = z.enum(["PHONE", "ADDRESS"]);
const category = z.enum(["PHONE", "ADDRESS", "NON_SENSITIVE", "UNCERTAIN"]);
const method = z.enum(["format_only", "rules", "ml_only", "hybrid"]);
export const boxSchema = z.object({
  x: integer,
  y: integer,
  width: z.number().int().positive(),
  height: z.number().int().positive(),
});
export const evidenceLabels = {
  PHONE_FORMAT_MY: "Malaysian phone format",
  ADDRESS_COMPONENT_MY: "Address component",
  CUE_PHONE_EN: "Phone label",
  CUE_TELEFON_MS: "Telefon label",
  CUE_ADDRESS_EN: "Address label",
  CUE_ALAMAT_MS: "Alamat label",
  NEGATIVE_PRICE: "Price context",
  NEGATIVE_DATE: "Date context",
  NEGATIVE_ORDER_ID: "Order reference",
  NEGATIVE_INVOICE: "Invoice context",
  NEGATIVE_REFERENCE: "Reference context",
  PUBLIC_LOCATION: "Public location",
  SPATIAL_LABEL_VALUE: "Nearby label",
  MULTILINE_ADDRESS: "Multiline address",
  OCR_LOW_CONFIDENCE: "Unclear text",
  RULE_ML_AGREEMENT: "Rules and model agree",
  RULE_ML_CONFLICT: "Rules and model disagree",
  ML_SUPPORT: "Model support",
  TRACK_PROPAGATED: "Tracked region",
  TRACK_GAP: "Tracking gap",
  USER_ADDED: "Added by reviewer",
} as const;
const evidence = z.object({
  code: z.enum(
    Object.keys(evidenceLabels) as [
      keyof typeof evidenceLabels,
      ...Array<keyof typeof evidenceLabels>,
    ],
  ),
  strength: z.enum(["strong", "moderate", "weak"]),
  polarity: z.enum(["positive", "negative", "uncertainty"]),
  detail: z.string(),
});
export const detectionSchema = z.object({
  detection_id: id,
  track_id: id.nullable(),
  category,
  proposed_category: sensitive.nullable(),
  confidence: score,
  method,
  box: boxSchema,
  start_ms: integer,
  end_ms: integer,
  evidence: z.array(evidence),
  review_status: z.enum(["unreviewed", "accepted", "edited", "dismissed"]),
  text_preview: z.string().nullable(),
  needs_review: z.boolean(),
});
export const maskSchema = z.object({
  mask_id: id,
  source_detection_id: id.nullable(),
  track_id: id.nullable(),
  category: sensitive.nullable(),
  proposed_category: sensitive.nullable(),
  style: z.enum(["solid", "blur", "pixelate"]),
  start_ms: integer,
  end_ms: integer,
  keyframes: z
    .array(
      z.object({
        time_ms: integer,
        box: boxSchema,
        source: z.enum(["detected", "tracked", "user"]),
      }),
    )
    .min(1),
  review_status: z.enum(["unreviewed", "accepted", "edited"]),
  strength: z.number().int().min(1).max(10),
});
const interval = z.object({
  interval_id: id,
  start_ms: integer,
  end_ms: integer,
  reason: z.enum([
    "low_ocr_confidence",
    "tracking_gap",
    "uncertain_classification",
    "verification_candidate",
    "unscanned_interval",
    "scan_failure",
  ]),
  related_detection_id: id.nullable(),
  resolved: z.boolean(),
  resolution_note: z.string().optional(),
});
export const apiErrorSchema = z.object({
  code: z.string(),
  message: z.string(),
  retryable: z.boolean(),
  request_id: id,
});
export const verificationSchema = z.object({
  status: z.enum(["not_run", "running", "passed", "needs_review", "failed"]),
  checked_frame_count: integer,
  checked_interval_count: integer,
  issues: z.array(
    z.object({
      issue_id: id,
      start_ms: integer,
      end_ms: integer,
      category: z.enum(["PHONE", "ADDRESS", "UNCERTAIN"]),
      proposed_category: sensitive.nullable(),
      box: boxSchema,
      reason: z.enum([
        "residual_ocr",
        "mask_gap",
        "render_mismatch",
        "scan_failure",
      ]),
      confidence: score,
      resolved: z.boolean(),
    }),
  ),
  method_versions: z.record(z.string(), z.string()),
  started_at: z.iso.datetime({ offset: true }).nullable(),
  finished_at: z.iso.datetime({ offset: true }).nullable(),
  limitations: z.array(z.string()),
});
export const jobSchema = z
  .object({
    schema_version: z.literal(3),
    job_id: id,
    status: z.enum([
      "queued",
      "validating",
      "analyzing",
      "review_required",
      "rendering",
      "verifying",
      "verification_review",
      "ready_for_confirmation",
      "ready",
      "failed",
      "cancelled",
    ]),
    progress: score,
    revision: integer,
    review_complete: z.boolean(),
    user_confirmed: z.boolean(),
    video: z
      .object({
        width: z.number().int().positive(),
        height: z.number().int().positive(),
        duration_ms: z.number().int().positive(),
        fps_nominal: z.number().positive(),
        variable_frame_rate: z.boolean(),
        has_audio: z.boolean(),
        audio_preservation: z.enum([
          "preserved",
          "unsupported",
          "not_present",
          "pending",
        ]),
        container: z.enum(["mp4", "webm"]),
        video_codec: z.string(),
        rotation_applied: z.boolean(),
      })
      .nullable(),
    detections: z.array(detectionSchema),
    masks: z.array(maskSchema),
    review_intervals: z.array(interval),
    tracks: z.array(
      z.object({
        track_id: id,
        category: sensitive.nullable(),
        proposed_category: sensitive.nullable(),
        start_ms: integer,
        end_ms: integer,
        last_seen_ms: integer,
        confidence: score,
        state: z.enum(["active", "occluded", "lost", "expired"]),
        detection_ids: z.array(id),
        gap_interval_ids: z.array(id),
      }),
    ),
    capture_events: z.array(
      z.object({
        event_id: id,
        category: z.enum(["PHONE", "ADDRESS", "UNCERTAIN"]),
        proposed_category: sensitive.nullable(),
        recording_time_ms: integer,
        frame_seq: integer,
        confidence: score,
      }),
    ),
    analysis: z.object({
      completed_with_candidates: integer,
      completed_empty: integer,
      low_quality: integer,
      skipped: integer,
      failed: integer,
      rules_fallback: integer,
      unscanned_intervals: integer,
      methods_used: z.array(method),
      engines_used: z.array(z.enum(["easyocr", "rapidocr"])),
      warnings: z.array(z.string()),
    }),
    verification: verificationSchema,
    error: apiErrorSchema.nullable(),
    created_at: z.iso.datetime({ offset: true }),
    expires_at: z.iso.datetime({ offset: true }),
  })
  .superRefine((job, ctx) => {
    const fail = (message: string) => ctx.addIssue({ code: "custom", message });
    const time = (start: number, end: number) => {
      if (start >= end || (job.video && end > job.video.duration_ms))
        fail("Invalid time interval");
    };
    const box = (b: z.infer<typeof boxSchema>) => {
      if (
        job.video &&
        (b.x + b.width > job.video.width || b.y + b.height > job.video.height)
      )
        fail("Box exceeds source frame");
    };
    const ids = [
      ...job.detections.map((x) => x.detection_id),
      ...job.masks.map((x) => x.mask_id),
      ...job.review_intervals.map((x) => x.interval_id),
    ];
    if (new Set(ids).size !== ids.length) fail("Duplicate review IDs");
    job.detections.forEach((d) => {
      time(d.start_ms, d.end_ms);
      box(d.box);
      if (
        (d.category === "PHONE" || d.category === "ADDRESS") &&
        d.proposed_category !== d.category
      )
        fail("Confirmed category mismatch");
      if (d.category === "NON_SENSITIVE" && d.proposed_category !== null)
        fail("Non-sensitive category mismatch");
    });
    job.masks.forEach((m) => {
      time(m.start_ms, m.end_ms);
      if (m.style === "solid" && m.strength !== 1)
        fail("Solid mask strength must be 1");
      if (
        m.source_detection_id &&
        !job.detections.some((d) => d.detection_id === m.source_detection_id)
      )
        fail("Unknown source detection");
      m.keyframes.forEach((k, i) => {
        box(k.box);
        if (
          k.time_ms < m.start_ms ||
          k.time_ms >= m.end_ms ||
          (i > 0 && k.time_ms <= m.keyframes[i - 1].time_ms)
        )
          fail("Invalid keyframe order/time");
      });
    });
    job.review_intervals.forEach((i) => time(i.start_ms, i.end_ms));
    if (
      job.status === "ready" &&
      (!job.review_complete ||
        !job.user_confirmed ||
        job.verification.status !== "passed" ||
        job.verification.issues.some((i) => !i.resolved))
    )
      fail(
        "Ready requires passed verification, completed review and user confirmation",
      );
    if (
      job.status === "ready_for_confirmation" &&
      (!job.review_complete ||
        job.verification.status !== "passed" ||
        job.verification.issues.some((i) => !i.resolved))
    )
      fail(
        "Confirmation requires passed verification and no unresolved issues",
      );
    if (
      job.video &&
      job.capture_events.some(
        (e) => e.recording_time_ms > job.video!.duration_ms,
      )
    )
      fail("Capture event exceeds video duration");
  });
export const healthSchema = z.object({
  status: z.string(),
  contract_version: z.literal(3),
  easyocr_ready: z.boolean(),
  rapidocr_ready: z.boolean(),
  ml_ready: z.boolean(),
  ffmpeg_ready: z.boolean(),
});
export const reviewSchema = z.object({
  revision: integer,
  detection_reviews: z.array(
    z.object({
      detection_id: id,
      decision: z.enum(["accepted", "edited", "dismissed"]),
      resolved_category: sensitive.nullable().optional(),
      note: z.string().optional(),
    }),
  ),
  masks: z.array(maskSchema),
  resolved_interval_ids: z.array(id),
  review_complete: z.boolean(),
});
export type Job = z.infer<typeof jobSchema>;
export type Mask = z.infer<typeof maskSchema>;
export type Detection = z.infer<typeof detectionSchema>;
export type Review = z.infer<typeof reviewSchema>;
export type Health = z.infer<typeof healthSchema>;

export const captureEventSchema = z.object({
  event_id: id,
  category: z.enum(["PHONE", "ADDRESS", "UNCERTAIN"]),
  proposed_category: sensitive.nullable(),
  recording_time_ms: integer,
  frame_seq: integer,
  confidence: score,
});
export const scanMetadataSchema = z.object({
  status: z.enum(["completed", "low_quality", "skipped", "failed"]),
  coverage: z.enum(["full_frame", "region_only", "unscanned", "incomplete"]),
  requested_method: method,
  actual_method: method.nullable(),
  ocr_engine: z.enum(["easyocr", "rapidocr"]).nullable(),
  model_version: z.string().nullable(),
  rules_version: z.string().nullable(),
  processing_ms: z.number().nonnegative(),
  fallback_used: z.boolean(),
  warnings: z.array(z.string()),
});
export const liveResultSchema = z
  .object({
    type: z.literal("result"),
    seq: integer,
    frame_width: z.number().int().positive().max(1280),
    frame_height: z.number().int().positive().max(720),
    detections: z.array(
      z.object({
        category: z.enum(["PHONE", "ADDRESS", "UNCERTAIN"]),
        proposed_category: sensitive.nullable(),
        confidence: score,
        box: boxSchema,
        evidence: z.array(evidence),
      }),
    ),
    scan: scanMetadataSchema,
  })
  .superRefine((value, ctx) => {
    for (const d of value.detections)
      if (
        d.box.x + d.box.width > value.frame_width ||
        d.box.y + d.box.height > value.frame_height
      )
        ctx.addIssue({ code: "custom", message: "Live box outside frame" });
    if (value.scan.status === "skipped" && value.detections.length)
      ctx.addIssue({
        code: "custom",
        message: "Skipped scan contains detections",
      });
  });
export const reportSchema = z.object({
  schema_version: z.literal(3),
  job_id: id,
  generated_at: z.iso.datetime({ offset: true }),
  input_video: z.object({
    duration_ms: integer,
    width: integer,
    height: integer,
  }),
  audio_preservation: z.enum(["preserved", "unsupported", "not_present"]),
  counts: z.object({
    phone_detections: integer,
    address_detections: integer,
    uncertain_candidates: integer,
    applied_masks: integer,
    reviewed_regions: integer,
    unresolved_risks: integer,
    reviewed_false_positives: integer,
  }),
  method_versions: z.record(z.string(), z.string()),
  verification: verificationSchema,
  user_review_complete: z.boolean(),
  user_confirmed: z.boolean(),
  timeline: z.object({
    analysis_started_at: z.iso.datetime({ offset: true }).nullable(),
    analysis_finished_at: z.iso.datetime({ offset: true }).nullable(),
    render_finished_at: z.iso.datetime({ offset: true }).nullable(),
    verification_finished_at: z.iso.datetime({ offset: true }).nullable(),
  }),
  processing_ms: z.object({
    analysis: z.number().nonnegative(),
    render: z.number().nonnegative(),
    verification: z.number().nonnegative(),
  }),
  limitations: z.array(z.string()),
});
export const metricSchema = z
  .object({
    tp: integer,
    fp: integer,
    fn: integer,
    precision_denominator: integer,
    recall_denominator: integer,
    precision: score.nullable(),
    recall: score.nullable(),
    f1: score.nullable(),
  })
  .superRefine((m, c) => {
    if (
      m.precision_denominator !== m.tp + m.fp ||
      m.recall_denominator !== m.tp + m.fn
    )
      c.addIssue({
        code: "custom",
        message: "Metric denominators do not match counts",
      });
    if (
      (m.precision_denominator === 0) !== (m.precision === null) ||
      (m.recall_denominator === 0) !== (m.recall === null)
    )
      c.addIssue({
        code: "custom",
        message: "Undefined metrics must remain null",
      });
  });
const numbers = z.record(z.string(), z.number().nullable());
const metrics = z.record(z.string(), metricSchema);
export const evaluationArtifactSchema = z
  .object({
    schema_version: z.literal(3),
    artifact_id: z.string().min(1),
    experiment_id: z.string().min(1),
    created_at: z.iso.datetime({ offset: true }),
    status: z.literal("complete"),
    dataset_version: z.string(),
    split_manifest_hash: z.string(),
    method_versions: z.record(z.string(), z.string()),
    evaluation_partition: z.enum([
      "synthetic_validation",
      "synthetic_test",
      "recorded_validation",
      "recorded_final_test",
    ]),
    partition_counts: z.object({
      synthetic_train: integer,
      synthetic_validation: integer,
      synthetic_test: integer,
      recorded_validation: integer,
      recorded_final_test: integer,
    }),
    frozen_configuration_hash: z.string(),
    machine: z.object({
      cpu: z.string(),
      ram_gb: z.number().nonnegative(),
      os: z.string(),
      gpu_used: z.literal(false),
    }),
    dataset_composition: z.record(z.string(), integer),
    configuration: z.record(
      z.string(),
      z.union([z.string(), z.number(), z.boolean()]),
    ),
    selection: z
      .object({
        validation_dataset_version: z.string(),
        selected_configuration: z.string(),
        candidate_results: numbers,
      })
      .nullable(),
    calibration: z
      .object({
        metric: z.string(),
        value: z.number().nullable(),
        bins: z.array(
          z.object({
            mean_confidence: score,
            observed_frequency: score,
            count: integer,
          }),
        ),
      })
      .nullable(),
    ocr_benchmarks: z.array(
      z.object({
        engine: z.enum(["easyocr", "rapidocr"]),
        accuracy: score,
        box_recall: score,
        latency_p50_ms: z.number().nonnegative(),
        latency_p95_ms: z.number().nonnegative(),
        peak_memory_mb: z.number().nonnegative(),
      }),
    ),
    tracking_results: numbers,
    sampling_results: numbers,
    verification_results: numbers,
    cross_validation: z.array(
      z.object({
        fold_id: z.string(),
        train_count: integer,
        validation_count: integer,
        metrics,
      }),
    ),
    protocol: z.object({
      unit: z.enum(["text_instance", "frame_instance", "track_instance"]),
      iou_threshold: score.nullable(),
      uncertainty_policy: z.string(),
      seed: integer,
    }),
    metrics,
    confusion_matrix: z
      .object({
        labels: z.array(z.string()),
        values: z.array(z.array(integer)),
      })
      .optional(),
    comparisons: numbers,
    latency_ms: numbers,
    memory_mb: numbers,
    slices: z.record(z.string(), metrics),
    sanitized_failures: z.array(
      z.object({
        case_id: z.string(),
        kind: z.string(),
        explanation: z.string(),
      }),
    ),
    limitations: z.array(z.string()),
  })
  .superRefine((a, c) => {
    if (
      a.confusion_matrix &&
      (a.confusion_matrix.values.length !== a.confusion_matrix.labels.length ||
        a.confusion_matrix.values.some(
          (r) => r.length !== a.confusion_matrix!.labels.length,
        ))
    )
      c.addIssue({
        code: "custom",
        message: "Invalid confusion matrix dimensions",
      });
  });
export const evaluationManifestSchema = z.object({
  schema_version: z.literal(3),
  artifacts: z.array(
    z
      .object({
        experiment_id: z.string(),
        status: z.enum(["pending", "complete", "failed"]),
        artifact_id: z.string().nullable(),
        created_at: z.iso.datetime({ offset: true }).nullable(),
        dataset_version: z.string().nullable(),
        failure_summary: z.string().optional(),
      })
      .superRefine((e, c) => {
        if ((e.status === "complete") !== (e.artifact_id !== null))
          c.addIssue({
            code: "custom",
            message: "Manifest status/artifact mismatch",
          });
      }),
  ),
});
export type Box = z.infer<typeof boxSchema>;
export type DetectionReview = Review["detection_reviews"][number];
export type CaptureRiskEvent = z.infer<typeof captureEventSchema>;
export type LiveResult = z.infer<typeof liveResultSchema>;
export type LiveDetection = LiveResult["detections"][number];
export type ScanMetadata = z.infer<typeof scanMetadataSchema>;
export type VerificationResult = z.infer<typeof verificationSchema>;
export type PrivacySafetyReport = z.infer<typeof reportSchema>;
export type EvaluationArtifact = z.infer<typeof evaluationArtifactSchema>;
export type EvaluationManifest = z.infer<typeof evaluationManifestSchema>;
