"""Internal contract v3 values. OCR text must remain transient."""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass(frozen=True)
class BoundingBox:
    x: int
    y: int
    width: int
    height: int

    def validate(self, width: int, height: int) -> None:
        if min(self.x, self.y) < 0 or min(self.width, self.height) <= 0 or self.x + self.width > width or self.y + self.height > height:
            raise ValueError("INVALID_BOX")

    def union(self, other: BoundingBox) -> BoundingBox:
        x, y = min(self.x, other.x), min(self.y, other.y)
        return BoundingBox(x, y, max(self.x + self.width, other.x + other.width) - x,
                           max(self.y + self.height, other.y + other.height) - y)

    def iou(self, other: BoundingBox) -> float:
        x1, y1 = max(self.x, other.x), max(self.y, other.y)
        x2, y2 = min(self.x + self.width, other.x + other.width), min(self.y + self.height, other.y + other.height)
        area = max(0, x2 - x1) * max(0, y2 - y1)
        return area / (self.width * self.height + other.width * other.height - area) if area else 0.0


@dataclass(frozen=True)
class FrameMeta:
    time_ms: int
    width: int
    height: int
    source_frame_index: int
    rotation_applied: bool
    source_pts_ms: int


@dataclass(frozen=True)
class OCRToken:
    token_id: str
    text: str
    confidence: float
    box: BoundingBox
    frame: FrameMeta
    engine: str


@dataclass(frozen=True)
class Evidence:
    code: str
    strength: str
    polarity: str
    detail: str


@dataclass
class Detection:
    detection_id: str
    track_id: str | None
    category: str
    proposed_category: str | None
    confidence: float
    method: str
    box: BoundingBox
    start_ms: int
    end_ms: int
    evidence: list[Evidence]
    review_status: str = "unreviewed"
    text_preview: str | None = None
    needs_review: bool = True


@dataclass(frozen=True)
class ScanMetadata:
    status: str
    coverage: str
    requested_method: str
    actual_method: str | None
    ocr_engine: str | None
    model_version: str | None
    rules_version: str | None
    processing_ms: float
    fallback_used: bool
    warnings: list[str]


@dataclass(frozen=True)
class AssociationHint:
    detection_id: str
    normalized_text: str
    token_boxes: list[BoundingBox]
    quality: float


@dataclass(frozen=True)
class ScanResult:
    frame: FrameMeta
    detections: list[Detection]
    metadata: ScanMetadata
    private_association_hints: list[AssociationHint] = field(default_factory=list, repr=False)


def new_id() -> str:
    return str(uuid4())
