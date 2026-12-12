"""Fixed-cadence Design baseline. No inference result guarantees between-frame coverage."""
from dataclasses import asdict
from uuid import uuid4

from ..ai import scan_frame
from ..ai.types import FrameMeta
from ..api.models import Box, Detection, Evidence, Interval, Keyframe, LiveDetection, Mask
from .ingest import decoded, oriented


def public_detection(raw, video):
    box = Box(**asdict(raw.box))
    box.check(video)
    # Rebuild from an allowlist. Never serialize a ScanResult or a private hint.
    return LiveDetection(category=raw.category, proposed_category=raw.proposed_category,
                         confidence=raw.confidence, box=box,
                         evidence=[Evidence(code=e.code, strength=e.strength,
                                            polarity=e.polarity, detail=e.code)
                                   for e in raw.evidence])


def record(job, result, start, end):
    summary = job.analysis
    info = result.metadata
    if info.actual_method and info.actual_method not in summary.methods_used:
        summary.methods_used.append(info.actual_method)
    if info.ocr_engine and info.ocr_engine not in summary.engines_used:
        summary.engines_used.append(info.ocr_engine)
    if info.fallback_used:
        summary.rules_fallback += 1
    for warning in info.warnings:
        code = warning if warning in ("MODEL_UNAVAILABLE", "OCR_INFERENCE_FAILED",
                                      "FRAME_DROPPED") else "OCR_WARNING"
        if code not in summary.warnings:
            summary.warnings.append(code)
    reason = None
    if info.status == "failed":
        summary.failed += 1
        reason = "scan_failure"
    elif info.status == "skipped":
        summary.skipped += 1
        reason = "unscanned_interval"
    elif info.status == "low_quality":
        summary.low_quality += 1
        reason = "low_ocr_confidence"
    elif info.coverage != "full_frame":
        summary.skipped += 1
        reason = "unscanned_interval"
    elif result.detections:
        summary.completed_with_candidates += 1
    else:
        summary.completed_empty += 1
    if reason:
        if reason == "unscanned_interval":
            summary.unscanned_intervals += 1
        job.review_intervals.append(Interval(start_ms=start, end_ms=end, reason=reason))
    if info.status in ("failed", "skipped"):
        return
    for raw in result.detections:
        if raw.category == "NON_SENSITIVE":
            continue
        d = Detection(**public_detection(raw, job.video).model_dump(),
                      detection_id=raw.detection_id, method=raw.method,
                      start_ms=start, end_ms=end)
        job.detections.append(d)
        uncertain = d.category == "UNCERTAIN"
        if uncertain:
            job.review_intervals.append(Interval(start_ms=start, end_ms=end,
                                                 reason="uncertain_classification",
                                                 related_detection_id=d.detection_id))
        job.masks.append(Mask(mask_id=uuid4(), source_detection_id=d.detection_id, track_id=None,
                              category=None if uncertain else d.category, proposed_category=d.proposed_category,
                              style="solid", strength=1, review_status="unreviewed",
                              start_ms=start, end_ms=end,
                              keyframes=[Keyframe(time_ms=start, box=d.box, source="detected")]))


def analyze(job, path, probe, engine, save, cancelled):
    from bisect import bisect_left

    job.status = "analyzing"
    job.analysis.warnings.append("FIXED_SAMPLES_NO_TRACKING")
    if not save(job):
        return
    duration = probe.video.duration_ms
    # Hints supplement the fixed grid. Keep the last frame when a target is near EOF.
    targets = set(range(0, duration, 1000))
    targets.update(e.recording_time_ms for e in job.capture_events)
    indices = sorted({min(bisect_left(probe.times, t), len(probe.times)-1) for t in targets})
    ends = dict(zip(indices, [probe.times[i] for i in indices[1:]] + [duration]))
    for index, frame in decoded(path, probe, cancelled):
        if index not in ends:
            continue
        start = probe.times[index]
        end = ends[index]
        meta = FrameMeta(start, job.video.width, job.video.height, index, True,
                         round(frame.pts * frame.time_base * 1000))
        result = scan_frame(oriented(frame, probe.angle), meta, engine, "hybrid")
        if cancelled():
            return
        record(job, result, start, min(end, start + 1000))
        del result
        if end > start + 1000:
            job.analysis.unscanned_intervals += 1
            job.review_intervals.append(Interval(start_ms=start + 1000, end_ms=end,
                                                 reason="unscanned_interval"))
        job.progress = (index + 1) / len(probe.times)
        if not save(job):
            return
    if not cancelled():
        job.status = "review_required"
        job.progress = 1.0
        save(job)
