import cv2
import numpy as np
import pytest

from backend.app.ai import fusion, preprocess, scan_frame
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken


PHONE = "012-345 6789"
FRAME = np.zeros((120, 240, 3), dtype=np.uint8)
META = FrameMeta(0, 240, 120, 0, True, 0)
LABEL = BoundingBox(10, 20, 90, 20)
VALUE = BoundingBox(110, 20, 110, 20)


class RetryOCR:
    engine_id = "rapidocr"

    def __init__(self, label="Phone:", confidence=.35):
        self.label = label
        self.confidence = confidence
        self.reads = 0

    def read(self, frame, meta, roi=None):
        self.reads += 1
        if self.reads == 1:
            return [OCRToken("label", self.label, .96, LABEL, meta, self.engine_id),
                    OCRToken("original", PHONE, self.confidence, VALUE, meta, self.engine_id)]
        # VALUE in the padded 2x ROI. The source location and text are the same.
        return [OCRToken("retry", PHONE, .94, BoundingBox(22, 4, 220, 40), meta, self.engine_id)]


@pytest.mark.parametrize("enabled", [True, False], ids=["adaptive", "original-only"])
def test_targeted_retry_can_raise_confidence_without_adding_duplicate(monkeypatch, enabled):
    monkeypatch.setattr(fusion, "choose_variants", lambda _: ["original"])
    engine = RetryOCR()
    result = scan_frame(FRAME, META, engine, "rules", preprocess=enabled)
    assert engine.reads == (2 if enabled else 1)
    detection, = result.detections
    assert detection.box == VALUE
    assert detection.proposed_category == "PHONE"
    assert detection.category == ("PHONE" if enabled else "UNCERTAIN")
    assert result.metadata.status == ("completed" if enabled else "low_quality")
    assert result.private_association_hints[0].quality == (.94 if enabled else .35)


def test_spatial_ablation_keeps_raw_token_coordinates_but_removes_neighbour_cue():
    grouped = scan_frame(FRAME, META, RetryOCR("Order ID:", .96), "rules", preprocess=False)
    ungrouped = scan_frame(FRAME, META, RetryOCR("Order ID:", .96), "rules",
                           preprocess=False, spatial=False)
    assert grouped.metadata.status == ungrouped.metadata.status == "completed"
    assert not grouped.detections
    detection, = ungrouped.detections
    assert (detection.category, detection.box) == ("PHONE", VALUE)
    assert "SPATIAL_LABEL_VALUE" not in {item.code for item in detection.evidence}


@pytest.mark.parametrize("top_score,expected", [(.69, "UNCERTAIN"), (.70, "PHONE")])
def test_model_agreement_requires_direct_support(monkeypatch, tmp_path, top_score, expected):
    model_path = tmp_path / "explicit-model"
    seen = []

    def predict(observation, directory):
        seen.append(directory)
        return {"PHONE": top_score, "ADDRESS": .05, "NON_SENSITIVE": .95 - top_score}, "fixed"

    monkeypatch.setattr(fusion, "load_model", lambda _: (None, "fixed"))
    monkeypatch.setattr(fusion, "predict", predict)
    result = scan_frame(FRAME, META, RetryOCR(confidence=.96), "hybrid",
                        preprocess=False, model_dir=model_path)
    assert seen == [model_path]
    detection, = result.detections
    assert detection.category == expected
    assert detection.proposed_category == "PHONE"


def test_empty_hybrid_scan_retains_loaded_model_version(monkeypatch):
    class EmptyOCR:
        engine_id = "test"

        def read(self, *_):
            return []

    monkeypatch.setattr(fusion, "load_model", lambda _: (None, "fixed"))
    result = scan_frame(FRAME, META, EmptyOCR(), "hybrid", preprocess=False)
    assert result.metadata.model_version == "fixed"
    assert result.metadata.actual_method == "hybrid"
    assert result.metadata.status == "completed"
    assert not result.detections


def test_quality_estimate_uses_frame_content():
    blank = np.full((240, 480, 3), 255, dtype=np.uint8)
    text = blank.copy()
    cv2.putText(text, "Private text fixture", (24, 120), cv2.FONT_HERSHEY_SIMPLEX,
                1.25, (0, 0, 0), 2, cv2.LINE_AA)
    assert preprocess.assess_frame(blank)["text_size_estimate"] == 0
    assert preprocess.assess_frame(text)["text_size_estimate"] > 0
    assert preprocess.choose_variants(blank) == ["original"]


def test_large_frame_with_large_text_keeps_original_and_can_add_capped_variant(monkeypatch):
    monkeypatch.setattr(preprocess, "assess_frame",
                        lambda _: {"sharpness": 100., "contrast": 45., "text_size_estimate": 33.})
    assert preprocess.choose_variants(np.zeros((900, 1600, 3), dtype=np.uint8)) == ["original", "capped"]
