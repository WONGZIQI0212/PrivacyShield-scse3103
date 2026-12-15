"""Evaluate frozen recorded frames, retaining unscanned frames in recall."""
from __future__ import annotations

from collections import Counter, defaultdict

from backend.app.ai.types import BoundingBox
from .metrics import aggregate, match_frame


def evaluate_recorded_frames(labels: list[dict], predictions: list[dict], manifest: dict) -> dict:
    from evaluation.labels.recorded import validate_labels

    validate_labels(labels, manifest)
    expected = {(row["clip_id"], row["time_ms"]) for row in labels}
    scan_by_frame = {}
    for scan in predictions:
        key = (scan["clip_id"], scan["time_ms"])
        if key not in expected or key in scan_by_frame:
            raise ValueError("UNEXPECTED_OR_DUPLICATE_SCAN")
        if scan["status"] not in {"completed", "low_quality", "skipped", "failed"}:
            raise ValueError("INVALID_SCAN_STATUS")
        if scan["status"] in {"skipped", "failed"} and scan["detections"]:
            raise ValueError("UNTRUSTWORTHY_SCAN_DETECTIONS")
        scan_by_frame[key] = scan
    clips = {row["clip_id"]: row for row in manifest["recordings"]}
    per_class = defaultdict(list)
    per_language = defaultdict(list)
    per_condition = defaultdict(list)
    all_scores = []
    statuses = Counter()
    uncertain_covered = 0
    sensitive_frames = 0
    failures = []
    for index, frame in enumerate(sorted(labels, key=lambda r: (r["clip_id"], r["time_ms"])), 1):
        key = (frame["clip_id"], frame["time_ms"])
        scan = scan_by_frame.get(key)
        status = scan["status"] if scan else "unscanned"
        statuses[status] += 1
        outputs = scan["detections"] if scan and status == "completed" else []
        review_outputs = scan["detections"] if scan and status in {"completed", "low_quality"} else []
        truth = frame["instances"]
        clip = clips[frame["clip_id"]]
        for output in review_outputs:
            if output["category"] not in {"PHONE", "ADDRESS", "UNCERTAIN", "NON_SENSITIVE"}:
                raise ValueError("INVALID_PREDICTION_CATEGORY")
            BoundingBox(**output["box"]).validate(clip["width"], clip["height"])
        score = match_frame(truth, outputs)
        all_scores.append(score)
        if len(failures) < 12 and (score["fn"] or score["fp"]):
            kind = status if status != "completed" else "detection_error"
            failures.append({"case_id": f"case_{index:05}", "kind": kind,
                             "explanation": f'{score["fn"]} missed instances; {score["fp"]} false detections.'})
        per_language[clip["language"]].append(score)
        for condition in clip["conditions"]:
            per_condition[condition].append(score)
        for category in ("PHONE", "ADDRESS"):
            per_class[category].append(match_frame([r for r in truth if r["category"] == category],
                                                   [r for r in outputs if r["category"] == category]))
        if truth:
            sensitive_frames += 1
            if any(out["category"] == "UNCERTAIN" and any(
                    BoundingBox(**out["box"]).iou(BoundingBox(**item["box"])) >= .5 for item in truth)
                   for out in review_outputs):
                uncertain_covered += 1
    return {"overall": aggregate(all_scores),
            "per_class": {key: aggregate(value) for key, value in per_class.items()},
            "per_language": {key: aggregate(value) for key, value in per_language.items()},
            "per_condition": {key: aggregate(value) for key, value in per_condition.items()},
            "scan_status_counts": dict(statuses), "labelled_frame_count": len(labels),
            "sensitive_frame_count": sensitive_frames,
            "uncertain_review_covered_sensitive_frames": uncertain_covered,
            "sanitized_failures": failures}
