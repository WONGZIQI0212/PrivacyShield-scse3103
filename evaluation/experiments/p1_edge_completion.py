"""A P1-only source border proposal. No classification, rendering or I/O."""
from __future__ import annotations

import cv2
import numpy as np

from backend.app.ai.types import BoundingBox


def complete_edges(image: np.ndarray, value: BoundingBox) -> BoundingBox:
    """Extend a clipped stroke to a certified blank rim, or retain the old box.

    Only active on locally uniform light stock. The proposal cannot remove
    existing pixels or change a classification. Do not include isolated ink
    from the extra band or follow anything crossing its outer boundary.
    """
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        return value
    height, width = image.shape[:2]
    value.validate(width, height)
    x, y, w, h = value.x, value.y, value.width, value.height
    reach = max(2, min(5, round(min(w, h) * .12)))
    border = reach + 1
    if (min(x, y, width-x-w, height-y-h) < border or w*h > 200_000
            or min(w, h) < 7):
        return value
    patch = image[y-border:y+h+border, x-border:x+w+border]
    center = patch[border:-border, border:-border]
    rim = np.concatenate((patch[0], patch[-1], patch[:, 0], patch[:, -1]))
    neutral = np.median(rim, axis=0)
    if (neutral.mean() < 148 or np.mean(np.all(center == neutral, axis=2)) < .35
            or np.mean(np.all(rim == neutral, axis=1)) < .55):
        return value
    # Treat both polarities of interpolation residue as part of the ink.
    print_mask = np.any(patch != neutral, axis=2)
    n, labels = cv2.connectedComponents(print_mask.astype(np.uint8), connectivity=8)
    inside = np.zeros_like(print_mask)
    inside[border:-border, border:-border] = True
    core = (neutral - patch).min(axis=2) >= 25
    ids = np.unique(labels[inside & core])
    if n < 2 or not len(ids):
        return value
    extra = np.isin(labels, ids) & ~inside
    if not extra.any() or extra[0].any() or extra[-1].any() or extra[:, 0].any() or extra[:, -1].any():
        return value
    yy, xx = np.nonzero(inside | extra)
    a, b, u, v = int(xx.min()), int(yy.min()), int(xx.max()+1), int(yy.max()+1)
    other = print_mask & ~(inside | extra)
    if other[b:v, a:u].any():
        return value
    out = BoundingBox(x+a-border, y+b-border, u-a, v-b)
    out.validate(width, height)
    return out
def interpolation_review(image: np.ndarray, value: BoundingBox) -> BoundingBox:
    """Add a bounded interpolation fringe to strokes adjacent to neutral stock.

    Consider only sides on which printed ink approaches the predicted edge.
    Demand two additional pixels with no competing stroke in the same corridor.
    A faint quantisation residual is not itself proof of a printed character.
    """
    current = complete_edges(image, value)
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        return current
    h, w = image.shape[:2]
    x, y, u, v = current.x, current.y, current.x+current.width, current.y+current.height
    if (min(x, y, w-u, h-v) < 3 or min(current.width, current.height) < 7
            or current.width*current.height > 200_000):
        return current
    a = image[y:v, x:u]
    paper = np.median(a, axis=(0, 1))
    if paper.mean() < 148 or np.mean(np.all(a == paper, axis=2)) < .5:
        return current
    ink = np.min(paper-a, axis=2) > 25
    def clear(band):
        return np.max(np.abs(band-paper)) <= 2
    if ink[:, :2].any() and clear(image[y:v, x-3:x]):
        x -= 2
    if ink[:, -2:].any() and clear(image[y:v, u:u+3]):
        u += 2
    if ink[:2, :].any() and clear(image[y-3:y, x:u]):
        y -= 2
    if ink[-2:, :].any() and clear(image[v:v+3, x:u]):
        v += 2
    candidate = BoundingBox(x, y, u-x, v-y)
    candidate.validate(w, h)
    return candidate