from __future__ import annotations

from pathlib import Path
import numpy as np

from .base import OCRModelError, decode_results, require_package_version, verify_manifest
from ..types import BoundingBox, FrameMeta, OCRToken
from ..preprocess import CoordinateTransform, validate_frame


class EasyOCREngine:
    engine_id = "easyocr"

    def __init__(self, model_dir: Path):
        record = verify_manifest(model_dir, self.engine_id)
        require_package_version("easyocr", record["version"])
        try:
            import easyocr
            self.reader = easyocr.Reader(["en"], gpu=False, model_storage_directory=str(model_dir),
                                         download_enabled=False, verbose=False)
            self.model_version = record["version"]
            self.reader.readtext(np.zeros((32, 128, 3), dtype=np.uint8), detail=1)
        except Exception as exc:
            raise OCRModelError("EASYOCR_INIT_FAILED") from exc

    def read(self, frame_bgr: np.ndarray, meta: FrameMeta, roi: BoundingBox | None = None) -> list[OCRToken]:
        validate_frame(frame_bgr, meta, roi)
        image = frame_bgr if roi is None else frame_bgr[roi.y:roi.y + roi.height, roi.x:roi.x + roi.width]
        transform = CoordinateTransform(1, 1, roi.x if roi else 0, roi.y if roi else 0)
        try:
            return decode_results(self.reader.readtext(image, detail=1), meta, self.engine_id, transform)
        except Exception as exc:
            raise OCRModelError("EASYOCR_INFERENCE_FAILED") from exc
