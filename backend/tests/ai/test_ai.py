import numpy as np

from backend.app.ai.fusion import scan_frame
from backend.app.ai.ml.features import make_observation, ml_row
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken


class FakeEngine:
    engine_id = "easyocr"
    model_version = "test"

    def __init__(self, text=None, fail=False):
        self.text, self.fail = text, fail

    def read(self, frame_bgr, meta, roi=None):
        if self.fail:
            raise RuntimeError("test failure")
        return [] if self.text is None else [OCRToken("fake", self.text, .95,
                                                       BoundingBox(10, 10, min(120, meta.width - 10), 20), meta, self.engine_id)]


def test_empty_failure_and_rules_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("PRIVACYSHIELD_MODEL_DIR", str(tmp_path / "missing_model"))
    frame = np.zeros((100, 200, 3), dtype=np.uint8)
    meta = FrameMeta(0, 200, 100, 0, True, 0)
    assert scan_frame(frame, meta, FakeEngine(), "rules").metadata.status == "completed"
    assert scan_frame(frame, meta, FakeEngine(fail=True), "rules").metadata.status == "failed"
    result = scan_frame(frame, meta, FakeEngine("Tel: 012-345 6789"), "hybrid")
    assert result.metadata.fallback_used
    assert result.metadata.actual_method == "rules"
    assert result.detections[0].category == "PHONE"
    assert "012-345" not in repr(result.metadata)


def test_feature_parity_and_missing_flags():
    generated = make_observation("012-345 6789", "Telefon penerima")
    live = make_observation("012-345 6789", "Telefon penerima", .9, 1.2)
    assert ml_row(generated) == ml_row(live)
    assert generated.ocr_confidence_missing and not live.ocr_confidence_missing


def test_roi_coverage_and_low_quality():
    frame = np.zeros((100, 200, 3), dtype=np.uint8)
    meta = FrameMeta(0, 200, 100, 0, True, 0)
    roi = BoundingBox(5, 5, 150, 50)
    result = scan_frame(frame, meta, FakeEngine("Tel: 012-345 6789"), "rules", roi)
    assert result.metadata.coverage == "region_only"
