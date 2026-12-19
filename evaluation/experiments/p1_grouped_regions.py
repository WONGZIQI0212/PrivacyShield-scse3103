"""Bounded P1-only source-grid partition for tilted multiline review proposals.

No OCR, labels, tracking or category promotion here. A caller must supply verified
source regions and pixels reserved for other fields. Returns disjoint rectangles
that can be reviewed together, never a certificate of automatic masking.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from backend.app.ai.types import BoundingBox


@dataclass(frozen=True)
class RegionPartition:
    rectangles: tuple[BoundingBox, ...]
    required_pixels: int
    covered_pixels: int


def _partition(need: np.ndarray, forbidden: np.ndarray, budget: int):
    """Minimise rectangle count, then covered area, for one sweep direction.

    Each strip spans consecutive nonempty rows. All supersets of a strip
    touching a protected pixel also touch that pixel, so can be pruned.
    """
    height, width = need.shape
    lines = np.flatnonzero(need.any(axis=1))
    left = need.argmax(axis=1)[lines]
    right = width - need[:, ::-1].argmax(axis=1)[lines]
    integral = np.zeros((height+1, width+1), dtype=np.int32)
    np.cumsum(forbidden, axis=0, dtype=np.int32, out=integral[1:, 1:])
    np.cumsum(integral, axis=1, dtype=np.int32, out=integral)
    # The table stores the cheapest lexicographic prefix (count, area, path).
    costs = [(0, 0, ())]
    for stop, last in enumerate(lines, start=1):
        xs = np.minimum.accumulate(left[:stop][::-1])
        us = np.maximum.accumulate(right[:stop][::-1])
        ys = lines[:stop][::-1]
        v = int(last+1)
        overlaps = integral[v, us]-integral[ys, us]-integral[v, xs]+integral[ys, xs]
        if overlaps[0]:
            return None
        count = int(np.searchsorted(overlaps, 0, side="right"))
        # A shortest path to a prefix never uses fewer strips as it grows.
        # Prefer the first group of equally short prefixes, minimising area.
        start = stop-count
        k = costs[start][0] + 1
        if k > budget:
            return None
        best = None
        for s in range(start, stop):
            if costs[s][0] != k-1:
                break
            i = stop-s-1
            x, y, u = int(xs[i]), int(ys[i]), int(us[i])
            total = costs[s][1]+(v-y)*(u-x)
            if best is None or total < best[0]:
                best = (total, s, (x, y, u, v))
        total, start, rect = best
        costs.append((k, total, (*costs[start][2], rect)))
    return costs[-1]


def partition(required: np.ndarray, protected: np.ndarray, *, budget: int = 24) -> RegionPartition:
    """Return a fail-closed disjoint strip cover in absolute source pixels.

    This is an internal P1 proposal. Do not label it a public Detection, a
    reviewed mask, a temporal track, or a verified export. If impossible,
    retain the original conservative review rather than silently clipping.
    """
    if (not isinstance(required, np.ndarray) or not isinstance(protected, np.ndarray)
            or required.ndim != 2 or required.shape != protected.shape
            or required.dtype != bool or protected.dtype != bool
            or type(budget) is not int or not 1 <= budget <= 64
            or not 0 < required.size <= 2_500_000 or max(required.shape) > 1920):
        raise ValueError("INVALID_GRID_OR_BUDGET")
    rows = np.flatnonzero(required.any(axis=1))
    cols = np.flatnonzero(required.any(axis=0))
    if not rows.size:
        raise ValueError("EMPTY_TARGET")
    if np.any(required & protected):
        raise ValueError("CONFLICTING_PIXELS")
    x0, y0 = int(cols[0]), int(rows[0])
    ys, xs = slice(y0, rows[-1]+1), slice(x0, cols[-1]+1)
    need, avoid = required[ys, xs], protected[ys, xs]
    options = []
    for flipped, x, y in ((False, need, avoid), (True, need.T, avoid.T)):
        result = _partition(x, y, budget)
        if result:
            count, area, rects = result
            if flipped:
                rects = tuple((y, x, v, u) for x, y, u, v in rects)
            options.append((count, area, rects))
    if not options:
        raise ValueError("UNSAFE_WITHIN_BUDGET")
    _, area, rects = min(options)
    boxes = []
    covered = np.zeros_like(need)
    for x, y, u, v in rects:
        box = BoundingBox(x0+x, y0+y, u-x, v-y)
        box.validate(required.shape[1], required.shape[0])
        covered[y:v, x:u] = True
        boxes.append(box)
    if area != covered.sum() or np.any(covered & avoid) or np.any(need & ~covered):
        raise ValueError("INCOMPLETE_OR_NONDISJOINT_COVER")
    return RegionPartition(tuple(boxes), int(need.sum()), int(area))