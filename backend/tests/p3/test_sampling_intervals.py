from types import SimpleNamespace
from uuid import uuid4

from backend.app.video.analyze import close_active_intervals


def test_next_motion_scan_closes_prior_detection_mask_and_review_interval():
    detection_id = uuid4()
    detection = SimpleNamespace(detection_id=detection_id, start_ms=1000, end_ms=2000)
    mask = SimpleNamespace(source_detection_id=detection_id, start_ms=1000, end_ms=2000)
    review = SimpleNamespace(start_ms=1000, end_ms=2000)
    done = SimpleNamespace(start_ms=0, end_ms=1000)
    job = SimpleNamespace(detections=[detection], masks=[mask], review_intervals=[review, done])

    close_active_intervals(job, 1200)

    assert detection.end_ms == mask.end_ms == review.end_ms == 1200
    assert done.end_ms == 1000
