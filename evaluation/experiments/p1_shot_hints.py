"""Offline P1 experiment. Propose stable shot midpoints without OCR or labels."""
import cv2
import numpy as np


def shot_midpoints(frames, *, threshold=10.0, limit=12):
    """Return decoded frame indices. Rank transitions by mean absolute luma change."""
    if limit < 1 or not 0 < threshold <= 255:
        raise ValueError("invalid transition budget or threshold")
    previous = None
    cuts = []
    count = 0
    for index, frame in enumerate(frames):
        gray = cv2.cvtColor(cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA),
                            cv2.COLOR_BGR2GRAY)
        if previous is not None:
            delta = float(np.mean(cv2.absdiff(gray, previous)))
            if delta >= threshold:
                cuts.append((delta, index))
        previous = gray
        count += 1
    starts = sorted(i for _, i in sorted(cuts, key=lambda item: -item[0])[:limit])
    return [(start + stop - 1) // 2 for start, stop in zip(starts, starts[1:] + [count])]
