"""Validate the complete replacement before the store performs a revision CAS."""
from .models import Job, Review


def apply_review(job: Job, review: Review):
    by_id = {d.detection_id: d for d in job.detections}
    decisions = {r.detection_id: r for r in review.detection_reviews}
    intervals = {i.interval_id: i for i in job.review_intervals}
    resolved = set(review.resolved_interval_ids)
    ids = set(by_id) | set(intervals)
    linked = {}
    if (len(decisions) != len(review.detection_reviews) or not decisions.keys() <= by_id.keys()
            or len(resolved) != len(review.resolved_interval_ids) or not resolved <= intervals.keys()):
        raise ValueError("INVALID_MASK")
    for m in review.masks:
        if m.mask_id in ids or m.end_ms > job.video.duration_ms:
            raise ValueError("INVALID_MASK")
        ids.add(m.mask_id)
        for key in m.keyframes:
            key.box.check(job.video)
        source = by_id.get(m.source_detection_id)
        if m.track_id != (source.track_id if source else None):
            raise ValueError("INVALID_MASK")
        if m.source_detection_id:
            if m.source_detection_id not in by_id or m.source_detection_id in linked:
                raise ValueError("INVALID_MASK")
            linked[m.source_detection_id] = m
        if review.review_complete and m.review_status == "unreviewed":
            raise ValueError("REVIEW_REQUIRED")

    for key, d in by_id.items():
        r, mask = decisions.get(key), linked.get(key)
        if r is None:
            if review.review_complete or mask is None or mask.review_status != "unreviewed":
                raise ValueError("REVIEW_REQUIRED")
            d.review_status = "unreviewed"
        elif r.decision == "dismissed":
            if mask or (d.review_status != "dismissed" and not (r.note or "").strip()):
                raise ValueError("INVALID_MASK")
            d.review_status = "dismissed"
        else:
            if not mask or mask.review_status != r.decision:
                raise ValueError("INVALID_MASK")
            if d.category == "UNCERTAIN" and mask.category != r.resolved_category:
                raise ValueError("INVALID_MASK")
            if d.category != "UNCERTAIN" and mask.category != d.category:
                raise ValueError("INVALID_MASK")
            d.review_status = r.decision
        d.needs_review = r is None
    if review.review_complete and resolved != intervals.keys():
        raise ValueError("REVIEW_REQUIRED")
    for key, interval in intervals.items():
        interval.resolved = key in resolved
    job.masks = review.masks
    job.review_complete = review.review_complete
    job.revision += 1
    return job
