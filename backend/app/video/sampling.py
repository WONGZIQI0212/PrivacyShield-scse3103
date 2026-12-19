"""Scheduling uses source time, independent of decoder wall time."""
from bisect import bisect_left
from collections import deque

import cv2
import numpy as np


def thumbnail(gray):
    scale = min(1, 320 / max(gray.shape))
    return cv2.resize(gray, (max(1, round(gray.shape[1]*scale)), max(1, round(gray.shape[0]*scale))),
                      interpolation=cv2.INTER_AREA)


def new_detail(prev, small):
    """Detect local arrivals of high contrast strokes even on a mostly static frame."""
    if prev is None:
        return False
    def edges(image):
        return cv2.Canny(image, 45, 120)
    old = cv2.dilate(edges(prev), np.ones((5, 5), np.uint8))
    arrivals = (edges(small) != 0) & (old == 0)
    if arrivals.sum() < 16:
        return False
    density = cv2.boxFilter(arrivals.astype(np.float32), -1, (28, 12), normalize=False,
                            borderType=cv2.BORDER_CONSTANT)
    return density.max() >= 16


class Scheduler:
    def __init__(self, job, times):
        self.mode = job.sampling
        self.grid = set()
        if self.mode != "adaptive":
            for t in range(0, job.video.duration_ms, 500 if self.mode == "fixed2" else 1000):
                self.grid.add(times[min(bisect_left(times, t), len(times)-1)])
        self.hints = {times[min(bisect_left(times, e.recording_time_ms), len(times)-1)]
                      for e in job.capture_events}
        self.prev = None
        self.last = -1000
        self.last_baseline = -1000
        self.recent = deque()
        self.recent_extra = deque()
        self.last_call = -1000
        self.slow = False
        self.urgent = None

    def step(self, gray, t, weak):
        small = thumbnail(gray)
        arrival = self.mode == "adaptive" and new_detail(self.prev, small)
        motion = 0
        cut = False
        if self.prev is not None:
            delta = cv2.absdiff(small, self.prev)
            motion = delta.mean()/255
            def hist(image):
                return cv2.calcHist([image], [0], None, [32], [0, 256])/np.float32(image.size)
            cut = motion > .18 or cv2.compareHist(hist(small), hist(self.prev), cv2.HISTCMP_BHATTACHARYYA) > .35
            if cut or np.count_nonzero(delta > 55) > .003 * delta.size:
                self.urgent = "cut" if cut else "change"
        self.prev = small
        while self.recent and t-self.recent[0] >= 1000:
            self.recent.popleft()
        while self.recent_extra and t-self.recent_extra[0] >= 1000:
            self.recent_extra.popleft()
        reason = "hint" if t in self.hints else "fixed" if t in self.grid else None
        gap = t-self.last
        if self.mode == "adaptive" and not reason:
            extra_budget = len(self.recent_extra) < 2
            if t-self.last_baseline >= 1000:
                reason = "max_gap"
            elif arrival and extra_budget and t-self.last_call >= 100:
                # A new label can vanish inside the usual 250 ms spacing.
                reason = "local_detail"
            elif t-self.last_call >= 250:
                if self.urgent and extra_budget:
                    reason = self.urgent
                elif extra_budget:
                    if weak and not self.slow:
                        reason = "retry"
                    elif (motion > .015 and gap >= 500) or (motion > .001 and gap >= 750):
                        reason = "motion"
        if reason:
            self.last_call = t
            if reason != "retry":
                self.last = t
            if reason in {"max_gap", "hint"}:
                self.last_baseline = t
            self.recent.append(t)
            if reason in {"local_detail", "cut", "change", "motion", "retry"}:
                self.recent_extra.append(t)
                self.urgent = None
        return reason, cut
