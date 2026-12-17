"""Design-stage provider types. Integers are source pixels or milliseconds."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, UUID4, model_validator

Nat = Annotated[int, Field(strict=True, ge=0)]
Pos = Annotated[int, Field(strict=True, gt=0)]
Score = Annotated[float, Field(ge=0, le=1, strict=True)]
Sensitive = Literal["PHONE", "ADDRESS"]
Category = Literal["PHONE", "ADDRESS", "UNCERTAIN"]
Method = Literal["format_only", "rules", "ml_only", "hybrid"]
Engine = Literal["easyocr", "rapidocr"]


class DTO(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Health(DTO):
    status: Literal["ready", "degraded"]
    contract_version: Literal[3] = 3
    easyocr_ready: bool
    rapidocr_ready: bool
    ml_ready: bool
    ffmpeg_ready: bool


class Session(DTO):
    session_ready: Literal[True] = True


class Error(DTO):
    code: str
    message: str
    retryable: bool = False
    request_id: UUID4 = Field(default_factory=uuid4)


class Failure(DTO):
    error: Error


class Video(DTO):
    width: Pos
    height: Pos
    duration_ms: Pos
    fps_nominal: float = Field(gt=0)
    variable_frame_rate: bool
    has_audio: bool
    audio_preservation: Literal["pending", "not_present", "preserved", "unsupported"]
    container: Literal["mp4", "webm"]
    video_codec: str
    rotation_applied: bool


class CaptureEvent(DTO):
    event_id: UUID4
    category: Category
    proposed_category: Sensitive | None
    recording_time_ms: Nat
    frame_seq: Nat
    confidence: Score


class Box(DTO):
    x: Nat
    y: Nat
    width: Pos
    height: Pos

    def check(self, video):
        if self.x + self.width > video.width or self.y + self.height > video.height:
            raise ValueError("INVALID_MASK")


class Evidence(DTO):
    code: Literal["PHONE_FORMAT_MY", "ADDRESS_COMPONENT_MY", "CUE_PHONE_EN", "CUE_TELEFON_MS",
                  "CUE_ADDRESS_EN", "CUE_ALAMAT_MS", "NEGATIVE_PRICE", "NEGATIVE_DATE",
                  "NEGATIVE_ORDER_ID", "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE", "PUBLIC_LOCATION",
                  "SPATIAL_LABEL_VALUE", "MULTILINE_ADDRESS", "OCR_LOW_CONFIDENCE", "RULE_ML_AGREEMENT",
                  "RULE_ML_CONFLICT", "ML_SUPPORT", "TRACK_PROPAGATED", "TRACK_GAP", "USER_ADDED"]
    strength: Literal["strong", "moderate", "weak"]
    polarity: Literal["positive", "negative", "uncertainty"]
    detail: str


class LiveDetection(DTO):
    category: Category
    proposed_category: Sensitive | None
    confidence: Score
    box: Box
    evidence: list[Evidence]


class Detection(LiveDetection):
    detection_id: UUID4
    track_id: UUID4 | None = None
    method: Method
    start_ms: Nat
    end_ms: Pos
    review_status: Literal["unreviewed", "accepted", "edited", "dismissed"] = "unreviewed"
    text_preview: None = None
    needs_review: bool = True


class Keyframe(DTO):
    time_ms: Nat
    box: Box
    source: Literal["detected", "tracked", "user"]


class Mask(DTO):
    mask_id: UUID4
    source_detection_id: UUID4 | None
    track_id: UUID4 | None
    category: Sensitive | None
    proposed_category: Sensitive | None
    style: Literal["solid", "blur", "pixelate"]
    start_ms: Nat
    end_ms: Pos
    keyframes: list[Keyframe] = Field(min_length=1, max_length=3600)
    review_status: Literal["unreviewed", "accepted", "edited"]
    strength: int = Field(ge=1, le=10, strict=True)

    @model_validator(mode="after")
    def check_times(self):
        last = self.start_ms - 1
        for key in self.keyframes:
            if not last < key.time_ms < self.end_ms:
                raise ValueError("INVALID_MASK")
            last = key.time_ms
        if self.style == "solid" and self.strength != 1:
            raise ValueError("INVALID_MASK")
        return self


class Interval(DTO):
    interval_id: UUID4 = Field(default_factory=uuid4)
    start_ms: Nat
    end_ms: Pos
    reason: Literal["low_ocr_confidence", "tracking_gap", "uncertain_classification",
                    "verification_candidate", "unscanned_interval", "scan_failure"]
    related_detection_id: UUID4 | None = None
    resolved: bool = False


class Analysis(DTO):
    completed_with_candidates: Nat = 0
    completed_empty: Nat = 0
    low_quality: Nat = 0
    skipped: Nat = 0
    failed: Nat = 0
    rules_fallback: Nat = 0
    unscanned_intervals: Nat = 0
    methods_used: list[Method] = []
    engines_used: list[Engine] = []
    warnings: list[str] = []


class Track(DTO):
    track_id: UUID4 = Field(default_factory=uuid4)
    category: Sensitive | None
    proposed_category: Sensitive | None
    start_ms: Nat
    end_ms: Pos
    last_seen_ms: Nat
    confidence: Score
    state: Literal["active", "occluded", "lost", "expired"] = "active"
    detection_ids: list[UUID4] = []
    gap_interval_ids: list[UUID4] = []


class Issue(DTO):
    issue_id: UUID4 = Field(default_factory=uuid4)
    start_ms: Nat
    end_ms: Pos
    category: Category
    proposed_category: Sensitive | None
    box: Box
    reason: Literal["residual_ocr", "mask_gap", "render_mismatch", "scan_failure"]
    confidence: Score
    resolved: bool = False


class Verification(DTO):
    status: Literal["not_run", "running", "passed", "needs_review", "failed"] = "not_run"
    checked_frame_count: Nat = 0
    checked_interval_count: Nat = 0
    issues: list[Issue] = []
    method_versions: dict[str, str] = {}
    started_at: datetime | None = None
    finished_at: datetime | None = None
    limitations: list[str] = ["Sampled OCR may miss text. Inspect the rendered video before confirmation."]


class Revision(DTO):
    revision: Nat


class Confirmation(Revision):
    confirm_reviewed: bool = Field(strict=True)


class Resolution(Revision):
    issue_ids: list[UUID4] = Field(min_length=1)
    action: Literal["re_edit", "dismiss_false_positive"]
    note: str = Field(default="", max_length=500)


class Created(DTO):
    job_id: UUID4
    status: Literal["queued"] = "queued"


class Job(DTO):
    schema_version: Literal[3] = 3
    job_id: UUID4
    status: Literal["queued", "validating", "analyzing", "review_required", "rendering",
                    "verifying", "verification_review", "ready_for_confirmation", "ready", "failed"] = "queued"
    progress: Score = 0.0
    revision: Nat = 0
    review_complete: bool = False
    user_confirmed: bool = False
    video: Video
    detections: list[Detection] = []
    tracks: list[Track] = []
    masks: list[Mask] = []
    review_intervals: list[Interval] = []
    capture_events: list[CaptureEvent] = []
    analysis: Analysis = Field(default_factory=Analysis)
    verification: Verification = Field(default_factory=Verification)
    error: Error | None = None
    created_at: datetime
    expires_at: datetime


class Decision(DTO):
    detection_id: UUID4
    decision: Literal["accepted", "edited", "dismissed"]
    resolved_category: Sensitive | None = None
    note: str = Field(default="", max_length=500, exclude_if=lambda value: not value)


class Review(DTO):
    revision: Nat
    detection_reviews: list[Decision]
    masks: list[Mask]
    resolved_interval_ids: list[UUID4]
    review_complete: bool = Field(strict=True)


class Saved(DTO):
    revision: Nat
    job: Job


class StoredJob(Job):
    """Private metadata persisted in SQLite, filtered from public Job responses."""
    baseline: list[Mask] = []
    sampling: Literal["fixed", "fixed2", "adaptive"] = "fixed"
    scans: dict[int, str] = {}
    cuts: list[int] = []
    timings: dict[str, datetime] = {}
    versions: dict[str, str] = {}
    dispositions: list[Issue] = []
    output_hash: str | None = None


class Report(DTO):
    schema_version: Literal[3] = 3
    job_id: UUID4
    generated_at: datetime
    input_video: dict[str, int]
    audio_preservation: Literal["preserved", "unsupported", "not_present"]
    counts: dict[str, Nat]
    method_versions: dict[str, str]
    verification: Verification
    user_review_complete: bool
    user_confirmed: bool
    timeline: dict[str, datetime | None]
    processing_ms: dict[str, Nat]
    limitations: list[str]
