"""P1-only source-domain support bounds for independently verified text lines.

Return None instead of shrinking a detector box on busy, clipped, low-contrast,
or mixed-polarity paper. Inference uses native BGR samples, not rendered labels.
No threshold, field classification or mask rendering takes place in this module.
"""
from __future__ import annotations

import cv2
import numpy as np

from backend.app.ai.types import BoundingBox


def source_support(frame_bgr: np.ndarray, original_quad: np.ndarray) -> BoundingBox | None:
    """Return a half-open envelope for a complete line on locally flat paper.

    Require all four sides to have an unprinted rim; include punctuation and
    disconnected components. A single quantization-step residual at the edge of
    a bicubic ringing halo is not treated as an independent glyph. This operation
    cannot make a decision about the line's role or its personal-data category.
    """
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3 or frame_bgr.dtype != np.uint8:
        return None
    q = np.asarray(original_quad, np.float32)
    if q.shape != (4, 2) or not np.isfinite(q).all() or not cv2.isContourConvex(q):
        return None
    h, w = frame_bgr.shape[:2]
    if np.any(q < 0) or np.any(q[:, 0] >= w) or np.any(q[:, 1] >= h):
        return None
    x, y = np.floor(q.min(axis=0)).astype(int)
    u, v = np.ceil(q.max(axis=0)).astype(int) + 1
    if u > w or v > h or not 120 <= (u-x)*(v-y) <= 200_000:
        return None
    local = frame_bgr[y:v, x:u]
    hull = np.zeros(local.shape[:2], dtype=np.uint8)
    cv2.fillConvexPoly(hull, np.rint((q-(x,y))*16).astype(np.int32), 1, shift=4)
    keep = hull.astype(bool)
    inner = cv2.erode(hull, np.ones((3,3), np.uint8),
                       borderType=cv2.BORDER_CONSTANT, borderValue=0)
    rim = keep & (inner == 0)
    if rim.sum() < 40 or inner.sum() < 48:
        return None
    raw = local.astype(np.int16)
    paper = np.median(raw[rim], axis=0)
    if (np.max(np.abs(raw[rim]-paper)) > 1 or
            np.mean(np.all(raw[rim] == paper, axis=1)) < .95):
        return None
    diff = (paper - raw) * (1 if paper.mean() >= 128 else -1)
    dark = np.min(diff, axis=2)
    polarity = np.max(diff, axis=2)
    strength = float(np.percentile(dark[keep], 94))
    if strength < 30:
        return None
    # Strong opposite-polarity or colored edge is a competing stroke.
    if np.min(polarity[keep]) < -.20*strength:
        return None
    support = keep & (polarity > 1.)
    core = keep & (dark > max(12., .15*strength))
    if core.sum() < 18 or np.any(support & rim):
        return None

    def bounds(mask):
        yy, xx = np.nonzero(mask)
        return np.array((xx.min(), yy.min(), xx.max()+1, yy.max()+1), int)

    edges = bounds(support)
    thickness = min(np.linalg.norm(q[0]-q[3]), np.linalg.norm(q[1]-q[2]))
    if np.max(np.abs(edges-bounds(core))) > max(2, round(.09*thickness)):
        return None
    # Keep even a one-level positive remnant unless there is direct evidence
    # of a matching low-contrast ringing lobe on the same scan line. Do not
    # crop a coherent edge, an isolated speck or a separate punctuation mark.
    weak = keep & (polarity > 0) & ~support
    if weak.any():
        ring = keep & (dark < -1.)
        coupled = cv2.dilate(ring.astype(np.uint8), np.ones((3,7), np.uint8)).astype(bool)
        near = cv2.dilate(support.astype(np.uint8), np.ones((3,3), np.uint8)).astype(bool)
        isolated = weak & ~(coupled & near)
        if isolated.any():
            edges = bounds(support | isolated)
    a, b, c, d = map(int, edges)
    return BoundingBox(int(x+a), int(y+b), c-a, d-b)
