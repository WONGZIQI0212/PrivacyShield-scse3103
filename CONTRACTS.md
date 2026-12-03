# PrivacyShield shared contracts — v3

This is the single source of truth for member P1's Python boundary, member P3's API/worker and member P2's TypeScript client. Coordinate cross-module changes with affected owners; update the version, OpenAPI/JSON schemas, fixtures and consumer/provider tests together. JSON keys use `snake_case`. Required fields are written without `?`; optional fields explicitly use `?`. Unknown enum values are errors, never interpreted as safe.

## Units, IDs and invariants

- Video time is integer milliseconds relative to the first **presentation timestamp** after decoding; `0 <= start_ms < end_ms <= duration_ms`; intervals are half-open. Decode variable-frame-rate video using presentation timestamps, not `frame_number/fps` alone. `fps_nominal` is informational.
- `BoundingBox = {x,y,width,height}` uses finite integer pixels in the **rotation-applied, original-resolution decoded frame**. `x,y >= 0`, `width,height > 0`, `x+width <= frame_width`, `y+height <= frame_height`. OpenCV/engine/preprocessing/display coordinates must be transformed back before persistence. No CSS-pixel boxes in the API.
- UUIDv4 strings identify sessions, jobs, detections, tracks, masks, intervals and risk events. IDs never encode paths. Same ID remains stable across polling/editing; re-analysis may create a new job/version.
- Confidence is finite `[0,1]` but is not a calibrated probability until calibration evidence exists. `UNCERTAIN` is a review decision, not a fourth trained ML class. Model classes are `PHONE`, `ADDRESS`, `NON_SENSITIVE`.
- Internal OCR tokens may contain fictitious/full text only in transient memory and private evaluation labels. API `text_preview` is redacted and never included in reports/logs/evaluation public artifacts. Evidence details identify cues, not full values.
- `schema_version: 3` appears in Job, PrivacySafetyReport, EvaluationArtifact and the evaluation manifest; health/live handshake carry `contract_version: 3`. Reject incompatible major versions with `CONTRACT_VERSION_MISMATCH`.

## Canonical TypeScript shapes

```ts
type UUID = string;
type Category = 'PHONE' | 'ADDRESS' | 'NON_SENSITIVE' | 'UNCERTAIN';
type SensitiveCategory = 'PHONE' | 'ADDRESS';
type ClassificationMethod = 'format_only' | 'rules' | 'ml_only' | 'hybrid';
type ScanStatus = 'completed'|'low_quality'|'skipped'|'failed';
type CoverageStatus = 'full_frame'|'region_only'|'unscanned'|'incomplete';
type EvidenceCode =
  'PHONE_FORMAT_MY' | 'ADDRESS_COMPONENT_MY' | 'CUE_PHONE_EN' |
  'CUE_TELEFON_MS' | 'CUE_ADDRESS_EN' | 'CUE_ALAMAT_MS' |
  'NEGATIVE_PRICE' | 'NEGATIVE_DATE' | 'NEGATIVE_ORDER_ID' |
  'NEGATIVE_INVOICE' | 'NEGATIVE_REFERENCE' | 'PUBLIC_LOCATION' |
  'SPATIAL_LABEL_VALUE' | 'MULTILINE_ADDRESS' | 'OCR_LOW_CONFIDENCE' |
  'RULE_ML_AGREEMENT' | 'RULE_ML_CONFLICT' | 'ML_SUPPORT' |
  'TRACK_PROPAGATED' | 'TRACK_GAP' | 'USER_ADDED';
type BoundingBox = {x:number; y:number; width:number; height:number};
type FrameMeta = {time_ms:number; width:number; height:number;
  source_frame_index:number; rotation_applied:boolean; source_pts_ms:number};
type VideoMeta = {width:number; height:number; duration_ms:number;
  fps_nominal:number; variable_frame_rate:boolean; has_audio:boolean;
  audio_preservation:'preserved'|'unsupported'|'not_present'|'pending';
  container:'mp4'|'webm'; video_codec:string; rotation_applied:boolean};
// Internal P1/P3 type only; never serialized to the browser API.
type OCRToken = {token_id:UUID; text:string; confidence:number;
  box:BoundingBox; frame:FrameMeta; engine:'easyocr'|'rapidocr'};
type Evidence = {code:EvidenceCode; strength:'strong'|'moderate'|'weak';
  polarity:'positive'|'negative'|'uncertainty'; detail:string};
type Detection = {detection_id:UUID; track_id:UUID|null;
  category:Category; proposed_category:SensitiveCategory|null;
  confidence:number; method:ClassificationMethod;
  box:BoundingBox; start_ms:number; end_ms:number; evidence:Evidence[];
  review_status:'unreviewed'|'accepted'|'edited'|'dismissed';
  text_preview:string|null; needs_review:boolean};
type DetectionReview = {detection_id:UUID;
  decision:'accepted'|'edited'|'dismissed';
  resolved_category?:SensitiveCategory|null; note?:string};
type Track = {track_id:UUID; category:SensitiveCategory|null;
  proposed_category:SensitiveCategory|null;
  start_ms:number; end_ms:number; last_seen_ms:number;
  confidence:number; state:'active'|'occluded'|'lost'|'expired';
  detection_ids:UUID[]; gap_interval_ids:UUID[]};
type MaskKeyframe = {time_ms:number; box:BoundingBox;
  source:'detected'|'tracked'|'user'};
type Mask = {mask_id:UUID; source_detection_id:UUID|null;
  track_id:UUID|null; category:SensitiveCategory|null;
  proposed_category:SensitiveCategory|null;
  style:'solid'|'blur'|'pixelate'; start_ms:number; end_ms:number;
  keyframes:MaskKeyframe[]; review_status:'unreviewed'|'accepted'|'edited';
  strength:number}; // strength 1 for solid; blur/pixelate 1..10
type ReviewInterval = {interval_id:UUID; start_ms:number; end_ms:number;
  reason:'low_ocr_confidence'|'tracking_gap'|'uncertain_classification'|
    'verification_candidate'|'unscanned_interval'|'scan_failure';
  related_detection_id:UUID|null; resolved:boolean; resolution_note?:string};
type CaptureRiskEvent = {event_id:UUID; category:SensitiveCategory|'UNCERTAIN';
  proposed_category:SensitiveCategory|null;
  recording_time_ms:number; frame_seq:number; confidence:number};
type LiveDetection = {category:SensitiveCategory|'UNCERTAIN';
  proposed_category:SensitiveCategory|null; confidence:number;
  box:BoundingBox; evidence:Evidence[]};
type JobStatus = 'queued'|'validating'|'analyzing'|'review_required'|
  'rendering'|'verifying'|'verification_review'|
  'ready_for_confirmation'|'ready'|'failed'|'cancelled';
type VerificationStatus = 'not_run'|'running'|'passed'|'needs_review'|'failed';
type VerificationIssue = {issue_id:UUID; start_ms:number; end_ms:number;
  category:SensitiveCategory|'UNCERTAIN'; proposed_category:SensitiveCategory|null;
  box:BoundingBox;
  reason:'residual_ocr'|'mask_gap'|'render_mismatch'|'scan_failure';
  confidence:number; resolved:boolean};
type VerificationResult = {status:VerificationStatus;
  checked_frame_count:number; checked_interval_count:number;
  issues:VerificationIssue[]; method_versions:Record<string,string>;
  started_at:string|null; finished_at:string|null;
  limitations:string[]};
type ApiError = {code:string; message:string; retryable:boolean;
  request_id:UUID};
type ScanMetadata = {status:ScanStatus; coverage:CoverageStatus;
  requested_method:ClassificationMethod; actual_method:ClassificationMethod|null;
  ocr_engine:'easyocr'|'rapidocr'|null; model_version:string|null;
  rules_version:string|null; processing_ms:number;
  fallback_used:boolean; warnings:string[]};
type LiveResult = {type:'result'; seq:number; frame_width:number;
  frame_height:number; detections:LiveDetection[]; scan:ScanMetadata};
// Internal P1 training/inference observation; no raw text reaches API or storage.
type CandidateObservation = {candidate_text:string; context_text:string;
  regex_phone:boolean; regex_address:boolean;
  cue_phone_en:boolean; cue_phone_ms:boolean;
  cue_address_en:boolean; cue_address_ms:boolean;
  cue_negative:boolean; ocr_confidence:number|null;
  spatial_distance_normalized:number|null;
  ocr_confidence_missing:boolean; spatial_distance_missing:boolean};
// Private P1→P3 memory only: never serialize, log or persist this type.
type AssociationHint = {detection_id:UUID; normalized_text:string;
  token_boxes:BoundingBox[]; quality:number};
type ScanResult = {frame:FrameMeta; detections:Detection[];
  metadata:ScanMetadata; private_association_hints:AssociationHint[]};
type AnalysisSummary = {completed_with_candidates:number;
  completed_empty:number; low_quality:number; skipped:number;
  failed:number; rules_fallback:number; unscanned_intervals:number;
  methods_used:ClassificationMethod[]; engines_used:('easyocr'|'rapidocr')[];
  warnings:string[]};
type Job = {schema_version:3; job_id:UUID; status:JobStatus;
  progress:number; revision:number; review_complete:boolean;
  user_confirmed:boolean; video:VideoMeta|null; detections:Detection[];
  tracks:Track[]; masks:Mask[]; review_intervals:ReviewInterval[];
  capture_events:CaptureRiskEvent[]; analysis:AnalysisSummary;
  verification:VerificationResult;
  error:ApiError|null; created_at:string; expires_at:string};
type PrivacySafetyReport = {schema_version:3; job_id:UUID;
  generated_at:string; input_video:Pick<VideoMeta,'duration_ms'|'width'|'height'>;
  audio_preservation:'preserved'|'unsupported'|'not_present';
  counts:{phone_detections:number; address_detections:number;
    uncertain_candidates:number;
    applied_masks:number; reviewed_regions:number; unresolved_risks:number;
    reviewed_false_positives:number};
  method_versions:Record<string,string>; verification:VerificationResult;
  user_review_complete:boolean; user_confirmed:boolean;
  timeline:{analysis_started_at:string|null; analysis_finished_at:string|null;
    render_finished_at:string|null; verification_finished_at:string|null};
  processing_ms:{analysis:number; render:number; verification:number};
  limitations:string[]};
type Metric = {tp:number; fp:number; fn:number;
  precision_denominator:number; recall_denominator:number;
  precision:number|null; recall:number|null; f1:number|null};
type EvaluationArtifact = {schema_version:3; artifact_id:string;
  experiment_id:string; created_at:string; status:'complete';
  dataset_version:string; split_manifest_hash:string; method_versions:Record<string,string>;
  evaluation_partition:'synthetic_validation'|'synthetic_test'|
    'recorded_validation'|'recorded_final_test';
  partition_counts:{synthetic_train:number; synthetic_validation:number;
    synthetic_test:number; recorded_validation:number; recorded_final_test:number};
  frozen_configuration_hash:string;
  machine:{cpu:string; ram_gb:number; os:string; gpu_used:false};
  dataset_composition:Record<string,number>;
  configuration:Record<string,string|number|boolean>;
  selection:{validation_dataset_version:string;
    selected_configuration:string; candidate_results:Record<string,number|null>}|null;
  calibration:{metric:string; value:number|null;
    bins:{mean_confidence:number; observed_frequency:number; count:number}[]}|null;
  ocr_benchmarks:{engine:'easyocr'|'rapidocr'; accuracy:number;
    box_recall:number; latency_p50_ms:number; latency_p95_ms:number;
    peak_memory_mb:number}[];
  tracking_results:Record<string,number|null>;
  sampling_results:Record<string,number|null>;
  verification_results:Record<string,number|null>;
  cross_validation:{fold_id:string; train_count:number; validation_count:number;
    metrics:Record<string,Metric>}[];
  protocol:{unit:'text_instance'|'frame_instance'|'track_instance';
    iou_threshold:number|null; uncertainty_policy:string; seed:number};
  metrics:Record<string,Metric>; confusion_matrix?:{labels:string[]; values:number[][]};
  comparisons:Record<string,number|null>; latency_ms:Record<string,number|null>;
  memory_mb:Record<string,number|null>; slices:Record<string,Record<string,Metric>>;
  sanitized_failures:{case_id:string; kind:string; explanation:string}[];
  limitations:string[]};
type EvaluationManifestEntry = {experiment_id:string;
  status:'pending'|'complete'|'failed'; artifact_id:string|null;
  created_at:string|null; dataset_version:string|null;
  failure_summary?:string};
type ErrorResponse = {error:ApiError};
```

`precision_denominator=tp+fp` and `recall_denominator=tp+fn`; `Metric.precision/recall/f1=null` means undefined due to zero denominator; display N/A. A confusion matrix is required for classification experiments and absent for experiments where it does not apply, such as latency-only runs. A required result that has not been measured is absent/pending, never encoded as zero. No frontend calculation may turn null into zero or an invented score. `NON_SENSITIVE` decisions may be retained in private evaluation data; normal job responses may omit them unless needed to explain a dismissed candidate.

## Mask, track and review rules

Mask intervals are half-open; the final output frame is included when its presentation time is less than `end_ms = duration_ms`. Keyframes are sorted, within the interval, and at least one exists. Between keyframes use linear box interpolation in source pixels; use constant position before the first and after the last keyframe inside the interval. Never interpolate across a known tracking gap without a visible `ReviewInterval`. P3 clips interpolation to frame bounds and rejects zero-size masks. A user-added mask has `source_detection_id=null`. Dismissing a detection removes its proposed mask but retains a sanitized decision audit. Every proposed detection/mask and mandatory interval requires an explicit decision before `review_complete=true`. A new edit increments `revision` and invalidates an earlier verification result.

For a confirmed PHONE/ADDRESS detection, `proposed_category` equals `category`. For NON_SENSITIVE it is null. An `UNCERTAIN` detection has `category='UNCERTAIN'` and `proposed_category=PHONE|ADDRESS|null`. A proposed category is a hint, **not a confirmed classification**. Its track and conservative mask have `category=null` and may carry that proposed category; rendering applies the mask regardless of category. The UI labels it uncertain, displays its evidence and requires a review decision. The reviewer may keep the mask without resolving the category, resolve it to PHONE/ADDRESS, or dismiss it with a reason. Verification retains uncertainty and checks the rendered region. Counts of confirmed PHONE/ADDRESS exclude unresolved uncertain candidates; the report counts them separately. No component coerces null/UNCERTAIN into PHONE or ADDRESS merely to satisfy a type.

## P1 Python adapter (no web dependency)

```python
class OCREngine(Protocol):
    engine_id: Literal["easyocr", "rapidocr"]
    model_version: str
    def read(self, frame_bgr: np.ndarray, meta: FrameMeta,
             roi: BoundingBox | None = None) -> list[OCRToken]: ...

def load_ocr_engine(engine_id: Literal["easyocr","rapidocr"],
                    model_dir: Path, cpu_only: bool = True) -> OCREngine: ...
def prepare_frame(frame_bgr: np.ndarray, meta: FrameMeta,
                  mode: str, roi: BoundingBox | None = None
                  ) -> tuple[np.ndarray, CoordinateTransform, dict]: ...
def classify(tokens: list[OCRToken], frame: FrameMeta,
             method: ClassificationMethod, context: dict
             ) -> list[Detection]: ...
def scan_frame(frame_bgr: np.ndarray, meta: FrameMeta,
               engine: OCREngine, method: ClassificationMethod,
               roi: BoundingBox | None = None) -> ScanResult: ...
def ai_versions() -> dict[str, str]: ...
```

P1 supports all four methods. `ScanResult.metadata.status='completed'` with nonempty detections means successful candidates; the same status with `[]` means a successful scan with no candidates **in that scanned region only**. `low_quality` means OCR/input uncertainty, `skipped` means no inference was attempted, and `failed` means inference failed. `coverage` distinguishes full frame, ROI, unscanned and incomplete. A missing/corrupt ML artifact may trigger an explicit rules-only safety fallback: `requested_method='hybrid'`, `actual_method='rules'`, `fallback_used=true`, warning `MODEL_UNAVAILABLE`, and degraded readiness. The final release still fails until the trained model works. An OCR engine failure returns `failed` with a typed warning, never an empty successful scan. P3 creates review intervals for low-quality/failed scans or unobserved gaps; a planned skipped frame with trustworthy tracking is recorded but need not create a separate interval. None of these is negative evidence. P3 injects this adapter into video/live workers and owns DTO serialization; no P3 duplicate classifier.

`private_association_hints` is a Python in-memory side channel keyed by detection ID for P3's temporal text-similarity matching. It may contain normalized full text and token boxes only during the current job/live frame window. Exclude it from Pydantic/JSON serialization, SQLite, logs, reports and browser responses; discard it when the track expires or job ends. Persist only sanitized detection IDs, boxes, scores and evidence codes. Tests must scan serialized jobs, live messages, logs and reports for fixture raw values.

`CandidateObservation` is produced by the **same normalization and feature-extraction function** for synthetic training rows and live OCR candidates. Logistic Regression consumes `candidate_text` character n-grams, `context_text` word n-grams, and the seven regex/cue booleans only. The booleans are computed from those same strings and the versioned rules, never hand-labelled differently for training. `ocr_confidence` and `spatial_distance_normalized` are **not ML input columns**; they enter deterministic hybrid fusion only. Synthetic rows therefore do not need invented OCR scores or pixel geometry. At inference, unavailable OCR confidence/distance is `null` with its `*_missing=true` flag; fusion treats missing as uncertainty, not as zero or strong negative evidence. On recorded validation clips, compare synthetic-text and OCR-derived feature distributions and document drift; final held-out clips are never used to tune this representation.

## P3 worker boundary

```python
def analyze_video(job_id: UUID, sampler: SamplingPolicy, ai: AIAdapter) -> AnalysisResult: ...
def render_video(job_id: UUID, revision: int, masks: list[Mask]) -> RenderResult: ...
def verify_video(job_id: UUID, render_path: Path, ai: AIAdapter) -> VerificationResult: ...
def publish_evaluation_artifact(path: Path) -> EvaluationArtifact: ...
```

The worker reads a validated private file, normalizes rotation once, uses presentation timestamps, calls P1's `scan_frame` adapter only through the boundary, persists sanitized job metadata plus aggregated `AnalysisSummary`, and checks cancellation between bounded steps. P3 owns optical flow, associations, sampling, rendering and verification; P1 owns OCR/rules/ML/evaluation generation.

## REST API, same-origin session and errors

All routes are under `/api/v1`. P3 generates OpenAPI and contract fixtures. Production serves app/API from one trusted local HTTPS origin. `GET /session` creates a random per-browser HttpOnly/Secure/SameSite=Strict cookie. Dev Vite proxies API to localhost. Validate Origin on mutations and WebSocket handshake, use no broad CORS, bind to loopback by default, and allow explicit LAN binding only for the secured phone demo. Job/media/evaluation access is scoped to the local session or explicitly public sanitized demo artifacts. Never put a session token in a URL or JavaScript storage. JSON errors use `{ "error": ApiError }`. `request_id` ties logs to errors without logging PII.

| Method/path | Request | Success and semantics |
| --- | --- | --- |
| `GET /health` | none | readiness: `status`, `easyocr_ready`, `rapidocr_ready`, `ml_ready`, `ffmpeg_ready`, `contract_version=3`; degraded is explicit |
| `GET /session` | none | `200 {"session_ready":true}` plus secure cookie |
| `POST /jobs` | multipart `file`; optional JSON-string `capture_events` | `201 {job_id,status:"queued"}`; content/codec/limits validated before queue |
| `GET /jobs/{id}` | none | `200 Job`; polling ≤2 Hz; progress is actual completed work in [0,1] |
| `GET /jobs/{id}/source` | Range optional | authenticated source media, no-store; 206/416 behavior |
| `PUT /jobs/{id}/review` | `{revision,detection_reviews:DetectionReview[],masks,resolved_interval_ids,review_complete}` | `200 {revision,job}`; complete replacement with atomic validation; stale revision 409 |
| `POST /jobs/{id}/render` | `{revision}` | `202 Job`; requires completed review and no unresolved mandatory interval |
| `GET /jobs/{id}/rendered-preview` | Range optional | authenticated rendered media during verification/review/confirmation; no-store; user can visually inspect before confirming |
| `GET /jobs/{id}/verification` | none | `200 VerificationResult` with timestamped issues |
| `POST /jobs/{id}/verification/resolve` | `{revision,issue_ids,action:"re_edit"|"dismiss_false_positive",note}` | `200 Job`; false-positive dismissal needs a note and remains in report; re-edit invalidates previous render; both require re-verification |
| `POST /jobs/{id}/confirm` | `{revision,confirm_reviewed:true}` | `200 Job`; only after `verification.status=passed` and no unresolved issues, moves to `ready` |
| `GET /jobs/{id}/export` | Range optional | authenticated final rendered media, only `ready`, no-store |
| `GET /jobs/{id}/report` | none | `200 PrivacySafetyReport`; no raw OCR text |
| `DELETE /jobs/{id}` | none | `204`; cancel and remove private files/state |
| `GET /evaluation/manifest` | none | `200 {schema_version:3, artifacts:EvaluationManifestEntry[]}`; pending/failed entries have null artifact ID and no scores |
| `GET /evaluation/artifacts/{artifact_id}` | none | `200 EvaluationArtifact`; 404 `ARTIFACT_NOT_FOUND` if absent, no fake empty metrics |

Job transitions: `queued → validating → analyzing → review_required → rendering → verifying → ready_for_confirmation → ready`. Verification issues move `verifying → verification_review → review_required` after edits; a new render/recheck is mandatory. Failure/cancel may occur from any active state. Revision changes reset `user_confirmed=false` and verification to `not_run`. Server rejects illegal transitions with `INVALID_JOB_STATE`. Final export exists only in `ready` after verification and explicit confirmation.

Canonical error codes: `INVALID_VIDEO`, `UNSUPPORTED_FORMAT`, `FILE_TOO_LARGE`, `DURATION_TOO_LONG`, `DECODER_FAILED`, `JOB_BUSY`, `JOB_NOT_FOUND`, `SESSION_REQUIRED`, `REVISION_CONFLICT`, `INVALID_MASK`, `REVIEW_REQUIRED`, `MODEL_UNAVAILABLE`, `RENDER_FAILED`, `VERIFICATION_FAILED`, `ARTIFACT_NOT_FOUND`, `CAMERA_FRAME_INVALID`, `CONTRACT_VERSION_MISMATCH`. Use 400/401/403/404/409/413/415/422/429/500/503 as applicable; tests assert code and status, not prose.

## Live WebSocket v2

`WS /api/v1/live` uses same-origin session/Origin validation. P2 sends `{"type":"hello","contract_version":3,"client_id":"uuid","width":1280,"height":720}`, then one in-flight `{"type":"frame","seq":7,"captured_monotonic_ms":123456,"jpeg_base64":"..."}` at a measured cadence, ≤1280×720 and ≤1 MiB decoded JPEG. P3 responds with `LiveResult`, for example `{"type":"result","seq":7,"frame_width":1280,"frame_height":720,"detections":[...],"scan":{"status":"completed","coverage":"full_frame","requested_method":"hybrid","actual_method":"hybrid","ocr_engine":"rapidocr","model_version":"v1","rules_version":"my-v1","processing_ms":182,"fallback_used":false,"warnings":[]}}`. A stale/busy frame returns `scan.status="skipped"`, `scan.coverage="unscanned"`, `detections=[]`, warning `FRAME_DROPPED`; this never means “no risk.” A low-quality or failed scan likewise carries its true status and warnings. Malformed frames return `{"type":"error","error":ApiError}`. P2 ignores out-of-order `seq`, draws boxes using returned frame dimensions, displays the scan state and deduplicates category/region/time alerts. P3 retains frames only in memory and closes queues on disconnect. No full OCR text or private association hints in live responses. The recording risk-event offset is relative to `MediaRecorder.start()`, not wall clock; P2 maps alert capture time to that offset, and P3 uses events as scan-priority hints while scanning the **whole** video.

## Example upload, edit and verification loop

```json
{"revision":3,"detection_reviews":[],"masks":[{"mask_id":"9a286703-4275-44d6-a5a2-135705b26686","source_detection_id":null,"track_id":null,"category":"PHONE","proposed_category":"PHONE","style":"solid","start_ms":1000,"end_ms":4200,"keyframes":[{"time_ms":1000,"box":{"x":72,"y":90,"width":140,"height":32},"source":"user"}],"review_status":"edited","strength":1}],"resolved_interval_ids":[],"review_complete":true}
```

After `PUT /review`, P2 calls render with returned revision, polls through rendering/verifying, presents each `VerificationIssue`, edits/resolves and re-renders until `passed`; then opens `rendered-preview`, calls confirm and downloads. A false-positive dismissal is recorded and evaluated again; the same candidate may be considered resolved only if the new verification pass explicitly associates it with the reviewed disposition, and the report retains that limitation. Report and dashboard render server data exactly. P3 must never infer human confirmation from a click on Download.

## Evaluation artifact rules

P1 writes immutable versioned JSON matching `EvaluationArtifact` plus a SHA-256 manifest. Required experiment IDs: `baseline_format_rules`, `ml_hybrid`, `ocr_easy_rapid`, `preprocess_ablation`, `spatial_ablation`, `tracking_ablation`, `sampling_ablation`, `verification_cases`, `robustness_slices`. A pending experiment has **no complete artifact**; the manifest may list it as pending with no scores. Each artifact identifies the exact partition evaluated and frozen configuration hash. P3 schema-validates and serves only published artifacts; P2 shows pending/failed honestly. Numeric metrics must derive from P1's frozen labels/splits and include denominators. No hardcoded chart values.

## JSON Schema generation and validation examples

P3 generates `shared/contracts/openapi.json` and `shared/contracts/schema/*.json` from the v2 Pydantic models; P2 generates TypeScript types from that exact OpenAPI revision. CI must validate **every** canonical object above against its generated JSON Schema and round-trip each staged fixture through the Python provider and TypeScript consumer. Core constraints include this equivalent JSON Schema fragment for a box:

```json
{"$schema":"https://json-schema.org/draft/2020-12/schema","title":"BoundingBox","type":"object","additionalProperties":false,"required":["x","y","width","height"],"properties":{"x":{"type":"integer","minimum":0},"y":{"type":"integer","minimum":0},"width":{"type":"integer","minimum":1},"height":{"type":"integer","minimum":1}}}
```

Frame-bound checks are cross-field Pydantic validation and cannot be expressed by that fragment alone. Example evaluation manifest response, with no fabricated metrics:

```json
{"schema_version":3,"artifacts":[{"experiment_id":"baseline_format_rules","status":"complete","artifact_id":"baseline-format-rules-v1","created_at":"2027-01-10T10:00:00Z","dataset_version":"clips-v1"},{"experiment_id":"ocr_easy_rapid","status":"pending","artifact_id":null,"created_at":null,"dataset_version":null}]}
```

The complete artifact behind the example ID must come from a real P1 experiment; the illustrative manifest above is a contract fixture only, never a production result.
