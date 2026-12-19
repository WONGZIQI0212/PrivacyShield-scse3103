"""Bounded OpenCV variants with explicit source-pixel mapping."""
from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np

from .types import BoundingBox, FrameMeta


@dataclass(frozen=True)
class CoordinateTransform:
    scale_x: float
    scale_y: float
    offset_x: float = 0
    offset_y: float = 0

    def to_source(self, box: BoundingBox, width: int, height: int) -> BoundingBox:
        x1 = max(0, min(width - 1, math.floor(box.x / self.scale_x + self.offset_x)))
        y1 = max(0, min(height - 1, math.floor(box.y / self.scale_y + self.offset_y)))
        x2 = max(x1 + 1, min(width, math.ceil((box.x + box.width) / self.scale_x + self.offset_x)))
        y2 = max(y1 + 1, min(height, math.ceil((box.y + box.height) / self.scale_y + self.offset_y)))
        return BoundingBox(x1, y1, x2 - x1, y2 - y1)

    def from_source(self, box: BoundingBox) -> BoundingBox:
        x1 = round((box.x - self.offset_x) * self.scale_x)
        y1 = round((box.y - self.offset_y) * self.scale_y)
        x2 = round((box.x + box.width - self.offset_x) * self.scale_x)
        y2 = round((box.y + box.height - self.offset_y) * self.scale_y)
        return BoundingBox(x1, y1, max(1, x2 - x1), max(1, y2 - y1))


def validate_frame(frame: np.ndarray, meta: FrameMeta, roi: BoundingBox | None = None, max_side: int | None = None) -> None:
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("INVALID_FRAME")
    if frame.shape[:2] != (meta.height, meta.width) or meta.width <= 0 or meta.height <= 0:
        raise ValueError("INVALID_DIMENSIONS")
    if max_side is not None and (meta.width > max_side or meta.height > max_side):
        raise ValueError("INVALID_DIMENSIONS")
    if roi:
        roi.validate(meta.width, meta.height)


def assess_frame(frame: np.ndarray) -> dict[str, float]:
    import cv2
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    scale = min(1., 320 / max(height, width))
    small = (cv2.resize(gray, (max(1, round(width * scale)), max(1, round(height * scale))),
                        interpolation=cv2.INTER_AREA) if scale < 1 else gray)
    edges = cv2.Canny(small, 40, 120)
    # Estimate the height of narrow edge-dense bands; this is a heuristic,
    # not a text detector. Return zero when there is no usable estimate.
    active = np.count_nonzero(edges, axis=1) >= max(2, round(small.shape[1] * .02))
    boundaries = np.flatnonzero(np.diff(np.r_[False, active, False]))
    runs = boundaries[1::2] - boundaries[::2]
    runs = runs[(runs >= 2) & (runs <= max(2, small.shape[0] // 3))]
    return {"sharpness": float(cv2.Laplacian(small, cv2.CV_64F).var()),
            "luminance": float(small.mean()), "contrast": float(small.std()),
            "text_size_estimate": float(np.median(runs) * height / small.shape[0]) if runs.size else 0.}


def prepare_frame(frame_bgr: np.ndarray, meta: FrameMeta, mode: str,
                  roi: BoundingBox | None = None) -> tuple[np.ndarray, CoordinateTransform, dict]:
    import cv2
    validate_frame(frame_bgr, meta, roi)
    x = y = 0
    image = frame_bgr
    if roi:
        pad_x, pad_y = max(1, round(roi.width * .1)), max(1, round(roi.height * .1))
        x, y = max(0, roi.x - pad_x), max(0, roi.y - pad_y)
        right, bottom = min(meta.width, roi.x + roi.width + pad_x), min(meta.height, roi.y + roi.height + pad_y)
        image = frame_bgr[y:bottom, x:right]
    if image.size == 0:
        raise ValueError("EMPTY_ROI")
    if mode not in {"original", "capped", "clahe", "unsharp", "roi_upscale"}:
        raise ValueError("INVALID_PREPROCESS_MODE")
    if mode == "clahe":
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        image = cv2.cvtColor(cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray), cv2.COLOR_GRAY2BGR)
    elif mode == "unsharp":
        blurred = cv2.GaussianBlur(image, (0, 0), 1.0)
        image = cv2.addWeighted(image, 1.5, blurred, -.5, 0)
    old_h, old_w = image.shape[:2]
    if mode == "capped":
        scale = min(1.0, 1280 / max(old_h, old_w))
    elif mode == "roi_upscale":
        # Upscale small ROIs without ballooning wide context crops.
        max_scale = 2.5 if max(old_h, old_w) < 120 else 2.0
        scale = min(max_scale, 960 / max(old_h, old_w))
    else:
        scale = 1.0
    if scale != 1:
        interp = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        image = cv2.resize(image, (max(1, round(old_w * scale)), max(1, round(old_h * scale))), interpolation=interp)
    transform = CoordinateTransform(image.shape[1] / old_w, image.shape[0] / old_h, x, y)
    return image, transform, {"mode": mode, "roi": roi is not None, **assess_frame(frame_bgr)}


def choose_variants(frame: np.ndarray, roi: BoundingBox | None = None) -> list[str]:
    if roi is not None:
        return ["roi_upscale"]
    quality = assess_frame(frame)
    if quality["contrast"] < 1:
        return ["original"]
    if quality["sharpness"] < 30:
        return ["original", "unsharp"]
    if quality["contrast"] < 35:
        return ["original", "clahe"]
    if max(frame.shape[:2]) > 1280 and quality["text_size_estimate"] >= 16:
        return ["original", "capped"]
    return ["original"]
