from __future__ import annotations

from pathlib import Path
import numpy as np

from .base import OCRModelError, decode_results, require_package_version, verify_manifest
from ..types import BoundingBox, FrameMeta, OCRToken
from ..preprocess import CoordinateTransform, validate_frame


class RapidOCREngine:
    engine_id = "rapidocr"

    def __init__(self, model_dir: Path):
        record = verify_manifest(model_dir, self.engine_id)
        require_package_version("rapidocr-onnxruntime", record["version"])
        try:
            import onnxruntime as ort
            if "CPUExecutionProvider" not in ort.get_available_providers():
                raise OCRModelError("CPU_PROVIDER_MISSING")
            from rapidocr_onnxruntime import RapidOCR
            self.reader = RapidOCR(det_model_path=str(model_dir / record["det"]),
                                   cls_model_path=str(model_dir / record["cls"]),
                                   rec_model_path=str(model_dir / record["rec"]),
                                   det_use_cuda=False, cls_use_cuda=False, rec_use_cuda=False,
                                   det_use_dml=False, cls_use_dml=False, rec_use_dml=False)
            # Inspect the three sessions that actually run inference in the
            # pinned RapidOCR distribution, not separate disposable sessions.
            sessions = (self.reader.text_det.infer.session, self.reader.text_cls.infer.session,
                        self.reader.text_rec.session.session)
            if any(session.get_providers() != ["CPUExecutionProvider"] for session in sessions):
                raise OCRModelError("CPU_PROVIDER_MISSING")
            self.model_version = record["version"]
            self.reader(np.zeros((32, 128, 3), dtype=np.uint8))
        except OCRModelError:
            raise
        except Exception as exc:
            raise OCRModelError("RAPIDOCR_INIT_FAILED") from exc

    def read(self, frame_bgr: np.ndarray, meta: FrameMeta, roi: BoundingBox | None = None) -> list[OCRToken]:
        validate_frame(frame_bgr, meta, roi)
        image = frame_bgr if roi is None else frame_bgr[roi.y:roi.y + roi.height, roi.x:roi.x + roi.width]
        transform = CoordinateTransform(1, 1, roi.x if roi else 0, roi.y if roi else 0)
        try:
            result, _ = self.reader(image)
            return decode_results([(quad, text, score) for quad, text, score in (result or [])], meta, self.engine_id, transform)
        except Exception as exc:
            raise OCRModelError("RAPIDOCR_INFERENCE_FAILED") from exc
