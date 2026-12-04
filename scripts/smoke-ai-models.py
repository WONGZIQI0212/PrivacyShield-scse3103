"""Offline CPU initialization and inference smoke without exposing OCR text."""
from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np

from backend.app.ai.ocr import load_ocr_engine
from backend.app.ai import scan_frame
from backend.app.ai.types import FrameMeta


def main() -> None:
    image = np.full((240, 960, 3), 255, np.uint8)
    cv2.putText(image, "Tel: 012-345 6789", (30, 140), cv2.FONT_HERSHEY_SIMPLEX,
                1.8, (0, 0, 0), 3, cv2.LINE_AA)
    meta = FrameMeta(0, image.shape[1], image.shape[0], 0, True, 0)
    result = {}
    for name in ("easyocr", "rapidocr"):
        start = perf_counter()
        engine = load_ocr_engine(name, Path("models"))
        startup_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        tokens = engine.read(image, meta)
        inference_ms = (perf_counter() - start) * 1000
        scan = scan_frame(image, meta, engine, "hybrid")
        result[name] = {"model_version": engine.model_version, "startup_ms": startup_ms,
                        "inference_ms": inference_ms,
                        "token_count": len(tokens), "source_boxes_valid": all(
                            0 <= t.box.x < meta.width and 0 <= t.box.y < meta.height and
                            t.box.x + t.box.width <= meta.width and t.box.y + t.box.height <= meta.height
                            for t in tokens), "hybrid_scan_status": scan.metadata.status,
                        "hybrid_actual_method": scan.metadata.actual_method,
                        "hybrid_detection_categories": [d.category for d in scan.detections]}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
