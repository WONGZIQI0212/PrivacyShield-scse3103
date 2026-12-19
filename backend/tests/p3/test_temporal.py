"""Regression cases for the synthetic video benchmark."""
from types import SimpleNamespace
from uuid import uuid4

import cv2
import numpy as np
import pytest

from backend.app.api.models import Box, Keyframe, Mask, Track
from backend.app.video.sampling import Scheduler
from backend.app.video.tracking import Tracker, aggregate, padded


def test_local_strokes_before_normal_retry():
    scheduler = Scheduler(SimpleNamespace(sampling="adaptive", capture_events=[]), [0, 100, 200])
    blank = np.full((120, 320), 255, np.uint8)
    detail = blank.copy()
    cv2.putText(detail, "TEL", (5, 50), cv2.FONT_HERSHEY_SIMPLEX, .45, 0, 1)
    assert scheduler.step(blank, 0, False)[0] == "max_gap"
    assert scheduler.step(detail, 100, False)[0] == "local_detail"
    assert scheduler.step(detail, 200, False)[0] is None


def test_moving_detail_does_not_exceed_two_adaptive_extra_samples_per_second():
    scheduler = Scheduler(SimpleNamespace(sampling="adaptive", capture_events=[]), list(range(0, 2000, 100)))
    reasons = []
    for t in range(0, 2000, 100):
        image = np.full((120, 320), 255, np.uint8)
        cv2.putText(image, "TEL", (5+t//100, 50), cv2.FONT_HERSHEY_SIMPLEX, .7, 0, 2)
        reasons.append(scheduler.step(image, t, False)[0])
    for start in (0, 100, 200, 500, 900):
        window = reasons[start//100:(start+1000)//100]
        assert sum(reason in {"local_detail", "cut", "change", "motion", "retry"}
                   for reason in window) <= 2


def test_two_brief_sensitive_appearances_can_use_both_extra_slots():
    scheduler = Scheduler(SimpleNamespace(sampling="adaptive", capture_events=[]), list(range(0, 1000, 100)))
    blank = np.full((120, 320), 255, np.uint8)
    first = blank.copy()
    cv2.putText(first, "TEL", (5, 50), cv2.FONT_HERSHEY_SIMPLEX, .45, 0, 1)
    both = first.copy()
    cv2.putText(both, "012", (180, 50), cv2.FONT_HERSHEY_SIMPLEX, .45, 0, 1)
    reasons = [scheduler.step(blank, 0, False)[0], scheduler.step(first, 100, False)[0],
               scheduler.step(first, 200, False)[0], scheduler.step(both, 300, False)[0]]
    assert reasons[1] == "local_detail"
    assert reasons[3] == "local_detail"


def test_two_brief_events_do_not_delay_the_regular_baseline_sample():
    scheduler = Scheduler(SimpleNamespace(sampling="adaptive", capture_events=[]),
                           list(range(0, 1200, 100)))
    blank = np.full((120, 320), 255, np.uint8)
    first_event = blank.copy()
    cv2.putText(first_event, "TEL", (5, 50), cv2.FONT_HERSHEY_SIMPLEX, .45, 0, 1)
    second_event = first_event.copy()
    cv2.putText(second_event, "014", (180, 50), cv2.FONT_HERSHEY_SIMPLEX, .45, 0, 1)
    reasons = {}
    for t in range(0, 1200, 100):
        image = blank if t < 400 else first_event if t < 600 else second_event
        reasons[t] = scheduler.step(image, t, False)[0]
    assert reasons[0] == "max_gap"
    assert reasons[400] == "local_detail"
    assert reasons[600] == "local_detail"
    assert reasons[1000] == "max_gap"


def test_temporal_weight_and_dynamic_padding():
    assert aggregate([.9, .3]) == pytest.approx(.5)
    assert aggregate([.3, .9]) == pytest.approx(.7)
    video = SimpleNamespace(width=320, height=180)
    box = Box(x=0, y=40, width=135, height=30)
    base = padded(box, video)
    for bigger in (padded(box, video, .3), padded(box, video, uncertain=True),
                   padded(box, video, drift=20)):
        assert bigger.x == 0 and bigger.width > base.width and bigger.height > base.height
        bigger.check(video)


def test_backfill_stops_on_disappearance_and_cuts():
    job = SimpleNamespace(video=SimpleNamespace(width=320, height=180), review_intervals=[])
    tracker = Tracker(job)
    blank = np.zeros((180, 320), np.uint8)
    tracker.advance(blank, 0, 100, False)
    for t in (100, 200, 300):
        image = blank.copy()
        cv2.putText(image, "LABEL", (45+t//20, 95), cv2.FONT_HERSHEY_SIMPLEX, 1.2, 255, 2)
        tracker.advance(image, t, t+100, False)
    box = Box(x=48, y=48, width=150, height=60)
    tr = Track(last_seen_ms=300, start_ms=300, end_ms=400, category=None, proposed_category=None,
               confidence=.8, detection_ids=[uuid4()])
    mask = Mask(mask_id=uuid4(), source_detection_id=tr.detection_ids[0], track_id=tr.track_id,
                category=None, proposed_category=None, style="solid", start_ms=300, end_ms=400,
                review_status="unreviewed", strength=1,
                keyframes=[dict(time_ms=300, box=box, source="detected")])
    tracker.backfill(mask, tr)
    assert [k.time_ms for k in mask.keyframes] == [100, 200, 300]
    assert mask.keyframes[0].box.x < box.x
    assert mask.start_ms == tr.start_ms == 100
    tracker.active[tr.track_id] = tr, mask, None
    tracker.advance(blank, 400, 500, False)
    assert tr.state == "expired" and mask.end_ms == 400
    assert job.review_intervals[0].reason == "tracking_gap"
    tracker.advance(image, 500, 600, True)
    assert len(tracker.history) == 1


def test_uncertain_track_stays_tracked_and_upgrades_without_overlap():
    from backend.app.api.models import Detection

    job = SimpleNamespace(video=SimpleNamespace(width=320, height=180), review_intervals=[], tracks=[])
    tracker = Tracker(job)
    frame_a = np.zeros((180, 320), np.uint8)
    cv2.putText(frame_a, "012-345 6789", (40, 100), cv2.FONT_HERSHEY_SIMPLEX, .8, 255, 2)
    tracker.advance(frame_a, 0, 100, False)

    box_a = Box(x=38, y=75, width=160, height=32)
    d1 = Detection(detection_id=uuid4(), category="UNCERTAIN", proposed_category="PHONE",
                   confidence=.35, box=box_a, method="hybrid", start_ms=0, end_ms=100, evidence=[])
    m1 = Mask(mask_id=uuid4(), source_detection_id=d1.detection_id, track_id=None, category=None,
              proposed_category="PHONE", style="solid", start_ms=0, end_ms=100, review_status="unreviewed",
              strength=1, keyframes=[Keyframe(time_ms=0, box=box_a, source="detected")])
    res_empty = SimpleNamespace(private_association_hints=[])
    tracker.associate([(d1, m1)], res_empty, 0, 100)

    frame_b = np.zeros((180, 320), np.uint8)
    cv2.putText(frame_b, "012-345 6789", (46, 100), cv2.FONT_HERSHEY_SIMPLEX, .8, 255, 2)
    tracker.advance(frame_b, 100, 200, False)
    assert job.tracks[0].state == "active"

    box_b = Box(x=44, y=75, width=160, height=32)
    d2 = Detection(detection_id=uuid4(), category="PHONE", proposed_category="PHONE",
                   confidence=.92, box=box_b, method="hybrid", start_ms=100, end_ms=200, evidence=[])
    m2 = Mask(mask_id=uuid4(), source_detection_id=d2.detection_id, track_id=None, category="PHONE",
              proposed_category="PHONE", style="solid", start_ms=100, end_ms=200, review_status="unreviewed",
              strength=1, keyframes=[Keyframe(time_ms=100, box=box_b, source="detected")])
    tracker.associate([(d2, m2)], res_empty, 100, 200)

    assert len(job.tracks) == 1
    assert job.tracks[0].category == "PHONE"
    assert m1.end_ms == 100 and m2.start_ms == 100


def test_protect_scales_blur_and_pixelate_with_feathered_edges():
    from backend.app.video.output import protect

    base = np.full((180, 320, 3), 240, np.uint8)
    cv2.putText(base, "012-345 6789", (50, 105), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (10, 10, 10), 2)
    box = Box(x=40, y=65, width=230, height=55)
    for style in ("blur", "pixelate", "solid"):
        frame = base.copy()
        mask = Mask(mask_id=uuid4(), source_detection_id=None, track_id=None, category="PHONE",
                    proposed_category="PHONE", style=style, start_ms=0, end_ms=100,
                    review_status="accepted", strength=1,
                    keyframes=[Keyframe(time_ms=0, box=box, source="user")])
        protect(frame, [mask], 0)
        assert not np.array_equal(frame[65:120, 40:270], base[65:120, 40:270])
        assert np.array_equal(frame[:60, :], base[:60, :])
        if style == "solid":
            assert frame[65:120, 40:270].mean() == 0
