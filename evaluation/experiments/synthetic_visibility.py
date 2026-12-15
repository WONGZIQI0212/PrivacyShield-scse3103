"""Measure address exposure on named synthetic frames, separately from API upload smoke."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path

from backend.app.ai.types import BoundingBox
from evaluation.data.synthetic_video import SyntheticClip, load_batch
from evaluation.experiments.synthetic_video_smoke import report_path_allowed


PROJECT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS = PROJECT / "evaluation/labels/synthetic_parcel_smoke_v1.json"
KIND = {"recipient_address", "parcel_out", "address_out"}
SCANS = {"completed", "low_quality", "skipped", "failed"}
COVERAGE = {"full_frame", "region_only", "unscanned", "incomplete"}
METHODS = {"format_only", "rules", "ml_only", "hybrid"}
ENGINES = {"rapidocr", "easyocr"}
MATCH_IOU = .5


@dataclass(frozen=True)
class Target:
    clip: SyntheticClip
    frame_index: int
    time_ms: int
    kind: str
    box: BoundingBox | None


def read_targets(label_path: Path, clips: tuple[SyntheticClip, ...]) -> tuple[Target, ...]:
    if not 0 < label_path.stat().st_size < 1024 * 1024:
        raise ValueError("INVALID_SYNTHETIC_LABEL_SIZE")
    raw = json.loads(label_path.read_text(encoding="utf-8-sig"))
    if (not isinstance(raw, dict) or raw.get("schema_version") != 1
            or raw.get("partition") != "synthetic_smoke_only"):
        raise ValueError("INVALID_SYNTHETIC_LABEL_SCOPE")
    records = raw.get("points")
    if not isinstance(records, list) or not 1 <= len(records) <= 200:
        raise ValueError("INVALID_SYNTHETIC_LABEL_COUNT")
    found = []
    seen = set()
    index = {clip.clip_id: clip for clip in clips}
    for record in records:
        if not isinstance(record, dict) or set(record) != {
            "clip_id", "sha256", "frame_index", "time_ms", "kind", "box_xywh",
        }:
            raise ValueError("INVALID_SYNTHETIC_LABEL_POINT")
        clip_id, i, ms = (record[k] for k in ("clip_id", "frame_index", "time_ms"))
        kind, box = record["kind"], record["box_xywh"]
        if (not isinstance(clip_id, str) or clip_id not in index
                or type(i) is not int or type(ms) is not int
                or not isinstance(kind, str) or kind not in KIND or (clip_id, i) in seen):
            raise ValueError("INVALID_SYNTHETIC_LABEL_POINT")
        clip = index[clip_id]
        if (clip.sha256 != record["sha256"] or not 0 <= i < clip.decoded_frames
                or not 0 <= ms < clip.duration_s * 1000):
            raise ValueError("SYNTHETIC_LABEL_MEDIA_MISMATCH")
        if kind == "recipient_address":
            if not isinstance(box, list) or len(box) != 4 or any(type(x) is not int for x in box):
                raise ValueError("INVALID_SYNTHETIC_LABEL_BOX")
            roi = BoundingBox(*box)
            roi.validate(clip.width, clip.height)
        elif box is not None:
            raise ValueError("INVALID_SYNTHETIC_NEGATIVE_BOX")
        else:
            roi = None
        seen.add((clip_id, i))
        found.append(Target(clip, i, ms, kind, roi))
    return tuple(sorted(found, key=lambda row: (row.clip.clip_id, row.frame_index)))


def fixed_grid_indices(times: list[int], duration_ms: int) -> set[int]:
    """Studio's uncued upload grid; deliberately excludes optional recording hints."""
    return {min(bisect_left(times, t), len(times) - 1) for t in range(0, duration_ms, 1000)}


def covered_area_fraction(target: BoundingBox, proposals: list[BoundingBox]) -> float:
    """Exact rectangular union intersected with the reviewed target, not render evidence."""
    pieces = []
    for box in proposals:
        x0, y0 = max(target.x, box.x), max(target.y, box.y)
        x1 = min(target.x + target.width, box.x + box.width)
        y1 = min(target.y + target.height, box.y + box.height)
        if x0 < x1 and y0 < y1:
            pieces.append((x0, y0, x1, y1))
    x_edges = sorted({x for left, _, right, _ in pieces for x in (left, right)})
    area = 0
    for left, right in zip(x_edges, x_edges[1:]):
        spans = sorted((top, bottom) for x0, top, x1, bottom in pieces if x0 <= left and right <= x1)
        floor = 0
        for top, bottom in spans:
            area += (right - left) * max(0, bottom - max(floor, top))
            floor = max(floor, bottom)
    return area / (target.width * target.height)


def suggest_review_region(detection, width: int, height: int) -> BoundingBox | None:
    """Opt-in diagnostic suggestion for a reviewer, never a classification upgrade."""
    address = detection.category == "ADDRESS" or (
        detection.category == "UNCERTAIN" and detection.proposed_category == "ADDRESS"
    )
    if not address:
        return None
    codes = {item.code for item in getattr(detection, "evidence", ())}
    if (not codes & {"CUE_ADDRESS_EN", "CUE_ALAMAT_MS"}
            or "ADDRESS_COMPONENT_MY" not in codes
            or not codes & {"SPATIAL_LABEL_VALUE", "MULTILINE_ADDRESS"}
            or codes & {"PUBLIC_LOCATION", "NEGATIVE_ORDER_ID", "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE"}):
        return None
    box = detection.box
    box.validate(width, height)
    # Bound to modest OCR-line margins rather than expanding to a neighboring
    # field's box. These experimental limits are not a release policy.
    px = max(4, min(18, math.ceil(.06 * box.width)))
    py = max(4, min(18, math.ceil(.16 * box.height)))
    left, top = max(0, box.x-px), max(0, box.y-py)
    right = min(width, box.x + box.width + px)
    bottom = min(height, box.y + box.height + py)
    return BoundingBox(left, top, right-left, bottom-top)


def snapshot(target: Target, result, on_upload_grid: bool) -> dict:
    """Only allowlisted fields leave inference; never export text or association hints."""
    info = result.metadata
    completed = (
        info.status == "completed" and info.coverage == "full_frame"
        and info.actual_method == "hybrid" and not info.fallback_used
    )
    categories = Counter(d.category for d in result.detections)
    views = {"ADDRESS": None, "UNCERTAIN": None}
    union = suggested_union = None
    suggestions = []
    review_boxes = []
    analysis_available = info.status in {"completed", "low_quality"} and info.coverage == "full_frame"
    if analysis_available:
        for d in result.detections:
            if d.category == "ADDRESS" or (d.category == "UNCERTAIN" and d.proposed_category in (None, "ADDRESS")):
                review_boxes.append(d.box)
                proposal = suggest_review_region(d, target.clip.width, target.clip.height)
                if proposal is not None and proposal != d.box:
                    suggestions.append((d, proposal))
    if target.box is not None:
        union = covered_area_fraction(target.box, review_boxes)
        suggested_union = covered_area_fraction(target.box, [*review_boxes, *(box for _, box in suggestions)])
        views = {
            category: max((
                target.box.iou(d.box) for d in result.detections if d.category == category
                and (category == "ADDRESS" or d.proposed_category in (None, "ADDRESS"))
            ), default=0.0)
            for category in views
        }
    return {
        "clip_id": target.clip.clip_id,
        "source_frame_index": target.frame_index,
        "time_ms": target.time_ms,
        "kind": target.kind,
        "on_nominal_studio_upload_grid": on_upload_grid,
        "scan_status": info.status if info.status in SCANS else "unknown",
        "coverage": info.coverage if info.coverage in COVERAGE else "unknown",
        "actual_method": info.actual_method if info.actual_method in METHODS else None,
        "ocr_engine": info.ocr_engine if info.ocr_engine in ENGINES else None,
        "fallback_used": info.fallback_used,
        "processing_ms": info.processing_ms,
        "address_candidates": categories["ADDRESS"],
        "uncertain_candidates": categories["UNCERTAIN"],
        "phone_candidates": categories["PHONE"],
        "best_address_iou": round(views["ADDRESS"], 4) if target.box else None,
        "best_uncertain_address_iou": round(views["UNCERTAIN"], 4) if target.box else None,
        "auto_address_hit": completed and views["ADDRESS"] >= MATCH_IOU if target.box else None,
        "uncertain_coverage": views["UNCERTAIN"] >= MATCH_IOU if target.box else None,
        "review_proposal_area_fraction": round(union, 6) if union is not None else None,
        "review_proposals_cover_target": union == 1.0 if union is not None else None,
        "review_suggestions": [{"category": detection.category, "source_box": asdict(detection.box),
                                "suggested_box": asdict(expanded)} for detection, expanded in suggestions],
        "review_suggested_area_fraction": round(suggested_union, 6) if suggested_union is not None else None,
        "review_suggestions_cover_target": suggested_union == 1.0 if suggested_union is not None else None,
    }


def run_probe(targets: tuple[Target, ...], engine) -> dict:
    from backend.app.ai import scan_frame
    from backend.app.ai.types import FrameMeta
    from backend.app.video.ingest import decoded, inspect_video, oriented

    groups = defaultdict(dict)
    for target in targets:
        groups[target.clip][target.frame_index] = target
    rows = []
    for clip, wanted in groups.items():
        probe = inspect_video(clip.path, "mp4")
        if ((probe.video.width, probe.video.height, len(probe.times)) !=
                (clip.width, clip.height, clip.decoded_frames)
                or any(probe.times[i] != target.time_ms for i, target in wanted.items())):
            raise ValueError("SYNTHETIC_LABEL_PRESENTATION_TIME_MISMATCH")
        grid = fixed_grid_indices(probe.times, probe.video.duration_ms)
        for i, frame in decoded(clip.path, probe, lambda: False):
            if i in wanted:
                meta = FrameMeta(probe.times[i], clip.width, clip.height, i, True,
                                 round(frame.pts * frame.time_base * 1000))
                result = scan_frame(oriented(frame, probe.angle), meta, engine, "hybrid")
                rows.append(snapshot(wanted[i], result, i in grid))
    if len(rows) != len(targets):
        raise ValueError("SYNTHETIC_LABEL_DECODE_INCOMPLETE")
    present = [row for row in rows if row["kind"] == "recipient_address"]
    absent = [row for row in rows if row["kind"] != "recipient_address"]
    return {"schema_version": 1, "partition": "synthetic_smoke_only", "match_iou": MATCH_IOU,
            "address_target_frame_count": len(present),
            "auto_address_hits": sum(row["auto_address_hit"] for row in present),
            "uncertain_address_coverage": sum(row["uncertain_coverage"] for row in present),
            "target_frames_fully_in_review_proposals": sum(
                row["review_proposals_cover_target"] for row in present
            ),
            "target_frames_fully_in_review_suggestions": sum(
                row["review_suggestions_cover_target"] for row in present
            ),
            "out_frames": len(absent),
            "out_frames_with_any_review_expansion": sum(bool(row["review_suggestions"]) for row in absent),
            "out_frames_with_any_address_candidate": sum(row["address_candidates"] > 0 for row in absent),
            "rows": rows,
            "limitations": [
                "Manually checked synthetic spot samples, not recorded validation or held-out evidence.",
                "The recipient address alone is labelled, so other candidates are not called false positives.",
                "The uncued fixed upload grid is an approximation of normal Studio sampling, not masking.",
                "Review proposal coverage is rectangular geometry, not confirmation or burned-in pixels.",
                "Bounded review expansions are diagnostic hints only, not applied by Studio.",
                "No numeric phone positive and no rendered/real-time leakage measurement.",
            ]}


def main() -> None:
    from backend.app.ai.ocr import load_ocr_engine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Extracted verified synthetic batch.")
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", type=Path, default=PROJECT / "models")
    args = parser.parse_args()
    path = args.output.resolve()
    if path.exists() or not report_path_allowed(path):
        parser.error("reports must be new and outside the repo or under evaluation/private")
    targets = read_targets(args.labels, load_batch(args.input))
    report = run_probe(targets, load_ocr_engine("rapidocr", args.models, cpu_only=True))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, allow_nan=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
