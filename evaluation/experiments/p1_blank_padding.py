"""Review-only strip recovery when a guard touches verified blank padding.

Do not use this to change the detected category, the original proposal or
its score. Only exactly paper-coloured pixels on the outside of a source
footprint can be omitted, and never a private glyph, an interior hole or an
uncertain contrast pattern. Ambiguity leaves the original review unchanged.
"""
import cv2
import numpy as np

from evaluation.experiments.p1_grouped_regions import partition


def partition_blank_padding(frame, required, protected, *, budget=24):
    if (not all(isinstance(v, np.ndarray) for v in (frame, required, protected))
            or frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8
            or required.shape != frame.shape[:2] or required.shape != protected.shape
            or required.dtype != bool or protected.dtype != bool
            or required.size > 2500000 or min(required.shape) < 3
            or max(required.shape) > 1920):
        raise ValueError('INVALID_SOURCE_PLANE')
    contact = required & protected
    if not contact.any():
        return partition(required, protected, budget=budget)

    interior = cv2.erode(required.astype(np.uint8), np.ones((5, 5), np.uint8),
                         borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    if np.any(interior & contact):
        raise ValueError('INTERIOR_CONTACT')
    if contact.sum() > .025 * required.sum():
        raise ValueError('EXTENDED_CONTACT')
    support = frame[required]
    paper = np.median(support, axis=0)
    if (len(support) < 100 or paper.min() < 140
            or np.mean((support == paper).all(axis=1)) <= .50):
        raise ValueError('UNSTABLE_PAPER')
    strength = np.min(paper - support, axis=1)
    if (strength < -4).mean() > .025:
        raise ValueError('OPPOSING_STROKES')
    if (strength > 45).sum() < 18:
        raise ValueError('MISSING_STROKES')
    if not np.all(frame[contact] == paper):
        raise ValueError('NONBLANK_CONTACT')
    return partition(required & ~contact, protected, budget=budget)
