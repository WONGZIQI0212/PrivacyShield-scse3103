"""Fixed and adaptive video analysis. No inference result guarantees between-frame coverage."""
from dataclasses import asdict
from uuid import uuid4

from ..ai import scan_frame
from ..ai.types import FrameMeta, BoundingBox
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


def record(job, result, start, end, targeted=False):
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
    elif info.coverage != "full_frame" and not (targeted and info.coverage == "region_only"):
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


def close_active_intervals(job, next_sample_ms):
    """Close stale point-scan proposals before a later source sample is processed."""
    for detection in job.detections:
        if detection.start_ms < next_sample_ms < detection.end_ms:
            detection.end_ms = next_sample_ms
            for mask in job.masks:
                if (mask.source_detection_id == detection.detection_id
                        and mask.start_ms < next_sample_ms < mask.end_ms):
                    mask.end_ms = next_sample_ms
    for interval in job.review_intervals:
        if interval.start_ms < next_sample_ms < interval.end_ms:
            interval.end_ms = next_sample_ms


def _retry_roi(b, video):
    # Include nearby left/above label cues so targeted retries preserve classification context.
    pad_left = max(round(b.height * 3.5), round(b.width * .6), 24)
    pad_right = max(round(b.width * .25), 16)
    pad_y = max(round(b.height * 1.2), 16)
    x = max(0, b.x - pad_left)
    y = max(0, b.y - pad_y)
    return BoundingBox(x, y, max(1, min(video.width, b.x + b.width + pad_right) - x),
                       max(1, min(video.height, b.y + b.height + pad_y) - y))


def analyze(job, path, probe, engine, save, cancelled):
    from datetime import datetime, timezone
    import cv2
    from .sampling import Scheduler
    from .tracking import Tracker

    job.status = "analyzing"
    job.timings["analysis_started_at"] = datetime.now(timezone.utc)
    schedule, tracker = Scheduler(job, probe.times), Tracker(job)
    if not save(job):
        return
    duration = probe.video.duration_ms
    last = 0
    for index, frame in decoded(path, probe, cancelled):
        start = probe.times[index]
        end = probe.times[index+1] if index+1 < len(probe.times) else duration
        close_active_intervals(job, start)
        image = oriented(frame, probe.angle)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        weak = next((key for key, (tr, _, _) in tracker.active.items()
                     if tr.confidence < .6 or tr.category is None), None)
        reason, cut = schedule.step(gray, start, weak)
        if cut:
            job.cuts.append(start)
        tracker.advance(gray, start, end, cut)
        if reason:
            job.scans[start] = reason
            meta = FrameMeta(start, job.video.width, job.video.height, index, True,
                             round(frame.pts * frame.time_base * 1000))
            target = weak if reason == "retry" and weak in tracker.active else None
            roi = None
            if target:
                roi = _retry_roi(tracker.active[target][1].keyframes[-1].box, job.video)
            result = scan_frame(image, meta, engine, "hybrid", roi=roi)
            if cancelled():
                return
            info = result.metadata
            job.versions.update(model=info.model_version or "unavailable",
                                rules=info.rules_version or "unavailable", ocr=info.ocr_engine or "unavailable",
                                tracking="bidirectional-lk-v2", sampling=job.sampling)
            before = len(job.detections)
            if target is None:
                schedule.slow = info.processing_ms > 1000
                if schedule.slow and "SLOW_OCR" not in job.analysis.warnings:
                    job.analysis.warnings.append("SLOW_OCR")
            record(job, result, start, end, targeted=target is not None)
            tracker.associate(list(zip(job.detections[before:], job.masks[before:])), result, start, end, target)
            del result
            if not target:
                last = start
            if len(job.masks) > 1000 or len(tracker.active) > 64:
                raise ValueError("Too many regions")
        if end > last+1000:
            job.analysis.unscanned_intervals += 1
            job.review_intervals.append(Interval(start_ms=max(start, last+1000), end_ms=end,
                                                 reason="unscanned_interval"))
        if reason or index % 30 == 0:
            job.progress = (index+1)/len(probe.times)
            if not save(job):
                return
    if not cancelled():
        for d, m in zip(job.detections, job.masks):
            d.end_ms = m.end_ms
        job.baseline = [m.model_copy(deep=True) for m in job.masks]
        job.timings["analysis_finished_at"] = datetime.now(timezone.utc)
        job.status = "review_required"
        job.progress = 1.0
        save(job)
