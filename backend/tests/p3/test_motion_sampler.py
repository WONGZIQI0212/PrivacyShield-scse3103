import cv2
import numpy as np

from backend.app.video.motion import MotionSampler


def frame_with_label(text=False):
    image = np.full((240, 960, 3), 255, np.uint8)
    if text:
        cv2.putText(image, "Tel: 012-345 6789", (35, 145),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.65, (0, 0, 0), 3, cv2.LINE_AA)
    return image


def test_static_frames_do_not_propose_extra_ocr():
    sampler = MotionSampler()
    scheduled = {0, 1000}
    assert not sampler.observe(frame_with_label(), 0, scheduled)
    for timestamp in range(100, 1000, 100):
        assert not sampler.observe(frame_with_label(), timestamp, scheduled)


def test_one_frame_text_entry_and_exit_are_sampled_to_bound_mask_interval():
    sampler = MotionSampler()
    scheduled = {0, 1000, 2000}
    assert not sampler.observe(frame_with_label(), 0, scheduled)
    assert not sampler.observe(frame_with_label(), 1000, scheduled)
    assert sampler.observe(frame_with_label(True), 1400, scheduled)
    assert sampler.observe(frame_with_label(), 1500, scheduled)
    assert not sampler.observe(frame_with_label(), 1600, scheduled)
    assert not sampler.observe(frame_with_label(), 2000, scheduled)


def test_broad_exposure_change_is_ignored():
    sampler = MotionSampler()
    scheduled = {0}
    assert not sampler.observe(np.zeros((240, 960, 3), np.uint8), 0, scheduled)
    assert not sampler.observe(np.full((240, 960, 3), 255, np.uint8), 100, scheduled)
