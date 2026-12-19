"""Offline P1-only motion evidence. Never invoked by the production scheduler."""
from __future__ import annotations

import cv2
import numpy as np


def transition_samples(frames, *, threshold: float = 10.0, budget: int = 12,
                       burst: int = 3) -> tuple[int, ...]:
    """Reserve interior evidence for both edges of short appearances.

    Bound CPU/memory and select deterministically by support from both cuts.
    Keep one in-shot sample before adding extra frames. No assumptions about
    label location, card dimensions, text, language, timestamps, or frame rate.
    For variable-rate clips map decoded indices to their actual PTS afterwards.
    """
    if (not 0 < threshold <= 255 or type(budget) is not int or not 1 <= budget <= 64
            or type(burst) is not int or not 1 <= burst <= 8):
        raise ValueError("INVALID_SCAN_BUDGET")
    prev = None
    cuts = []
    count = 0
    for frame in frames:
        if (not isinstance(frame, np.ndarray) or frame.ndim != 3 or frame.shape[-1] != 3
                or frame.dtype != np.uint8 or not frame.size):
            raise ValueError("INVALID_BGR_FRAME")
        now = cv2.cvtColor(cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA),
                          cv2.COLOR_BGR2GRAY)
        if prev is not None:
            strength = float(cv2.absdiff(now, prev).mean())
            if strength >= threshold:
                cuts.append((strength, count))
                if len(cuts) > budget * 2:
                    cuts.remove(min(cuts, key=lambda pair: (pair[0], -pair[1])))
        prev = now
        count += 1
    if not cuts:
        return ()
    edges = [(0, 0.0), *sorted((i, delta) for delta, i in cuts), (count, 0.0)]
    proposals = []
    for (first, a), (end, b) in zip(edges, edges[1:]):
        length = end-first
        middle = (first+end-1)//2
        if length <= burst:
            order = sorted(range(first, end), key=lambda i: (abs(i-middle), i))
            proposals.extend((step, -min(a,b), -max(a,b), i) for step,i in enumerate(order))
        else:
            proposals.append((burst, -min(a,b), -max(a,b), middle))
    return tuple(sorted(p[-1] for p in sorted(proposals)[:budget]))
