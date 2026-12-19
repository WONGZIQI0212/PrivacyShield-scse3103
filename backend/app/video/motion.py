"""Low-cost candidate sampler for abrupt, localized frame changes.

It only proposes extra OCR timestamps. It never creates a detection or mask.
"""
from __future__ import annotations

import cv2
import numpy as np


class MotionSampler:
    def __init__(self, sample_width: int = 240, changed_pixels: int = 120,
                 changed_component: int = 48, min_extra_gap_ms: int = 100,
                 near_scheduled_ms: int = 100):
        self.sample_width = sample_width
        self.changed_pixels = changed_pixels
        self.changed_component = changed_component
        self.min_extra_gap_ms = min_extra_gap_ms
        self.near_scheduled_ms = near_scheduled_ms
        self.previous: np.ndarray | None = None
        self.last_extra_ms: int | None = None

    def observe(self, frame: np.ndarray, time_ms: int, scheduled_ms: set[int]) -> bool:
        height, width = frame.shape[:2]
        small = cv2.resize(frame, (self.sample_width,
                                  max(1, round(height * self.sample_width / width))),
                           interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        previous = self.previous
        self.previous = gray
        if previous is None:
            return False
        delta = cv2.absdiff(gray, previous)
        binary = (delta > 35).astype(np.uint8)
        count = int(binary.sum())
        if count < self.changed_pixels:
            return False
        # Ignore broad exposure changes and camera movement. Text-like changes
        # should form a bounded component in the thumbnail.
        if count > binary.size * 0.20:
            return False
        n, _, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        if n <= 1 or int(stats[1:, cv2.CC_STAT_AREA].max(initial=0)) < self.changed_component:
            return False
        if any(abs(time_ms - t) <= self.near_scheduled_ms for t in scheduled_ms):
            return False
        if self.last_extra_ms is not None and time_ms - self.last_extra_ms < self.min_extra_gap_ms:
            return False
        self.last_extra_ms = time_ms
        return True
