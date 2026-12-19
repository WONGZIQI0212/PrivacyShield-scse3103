"""Deterministic checks for the P1 frame-scan entry point.

Only OCR readings and classifier scores are simulated. Spatial grouping,
rules, fusion, coordinate mapping and scan metadata run unchanged.
"""
import numpy as np
import pytest

from backend.app.ai import fusion, scan_frame
from backend.app.ai.ocr.base import OCRModelError
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken


PHONE = "012-345 6789"  # Fictitious fixture from the rule catalogue.
ADDRESS = "No. 18 Jalan Contoh"
LABEL_BOX = BoundingBox(10, 20, 90, 20)
VALUE_BOX = BoundingBox(110, 20, 110, 20)
PHONE_SCORES = (.92, .05, .03)
MODEL_VERSION = "test-classifier"


class FieldOCR:
    engine_id = "rapidocr"

    def __init__(self, label, value, confidence=.96):
        self.label = label
        self.value = value
        self.confidence = confidence
        self.read_sizes = []

    def read(self, frame_bgr, meta, roi=None):
        self.read_sizes.append((meta.width, meta.height))
        if len(self.read_sizes) > 1:
            # A targeted re-read ran but did not find usable text.
            return []
        tokens = []
        if self.label is not None:
            tokens.append(OCRToken("label", self.label, .96, LABEL_BOX, meta, self.engine_id))
        tokens.append(OCRToken("value", self.value, self.confidence, VALUE_BOX, meta, self.engine_id))
        return tokens


@pytest.fixture
def scan(monkeypatch):
    frame = np.zeros((120, 240, 3), dtype=np.uint8)
    meta = FrameMeta(180, 240, 120, 7, True, 180)
    # Isolate fusion and ROI behavior from whole-frame variant selection.
    monkeypatch.setattr(fusion, "choose_variants", lambda _: ["original"])

    def run(engine, method="hybrid"):
        return scan_frame(frame, meta, engine, method)

    return run


@pytest.fixture
def model_scores(monkeypatch):
    def set_scores(scores):
        observations = []
        monkeypatch.setattr(fusion, "load_model", lambda _: (None, MODEL_VERSION))

        def predict(observation, _):
            observations.append(observation)
            return dict(zip(("PHONE", "ADDRESS", "NON_SENSITIVE"), scores)), MODEL_VERSION

        monkeypatch.setattr(fusion, "predict", predict)
        return observations

    return set_scores


@pytest.mark.parametrize(
    "label,value,scores,expected,proposed,evidence",
    [
        pytest.param("Phone:", PHONE, PHONE_SCORES, "PHONE", "PHONE",
                     "RULE_ML_AGREEMENT", id="phone-agreement"),
        pytest.param("Alamat:", ADDRESS, (.03, .92, .05), "ADDRESS", "ADDRESS",
                     "RULE_ML_AGREEMENT", id="malay-address-agreement"),
        pytest.param("Phone:", PHONE, (.05, .91, .04), "UNCERTAIN", "PHONE",
                     "RULE_ML_CONFLICT", id="different-sensitive-class"),
        pytest.param("Phone:", PHONE, (.05, .04, .91), "UNCERTAIN", "PHONE",
                     "RULE_ML_CONFLICT", id="model-says-nonsensitive"),
        pytest.param("Phone:", PHONE, (.48, .44, .08), "UNCERTAIN", "PHONE",
                     "CUE_PHONE_EN", id="close-model-scores"),
        pytest.param(None, ADDRESS, (.03, .04, .93), "UNCERTAIN", None,
                     "ADDRESS_COMPONENT_MY", id="unlabelled-address"),
    ],
)
def test_hybrid_decisions(scan, model_scores, label, value, scores, expected, proposed, evidence):
    observed = model_scores(scores)
    result = scan(FieldOCR(label, value))
    assert len(observed) == 1
    assert result.metadata.status == "completed"
    assert result.metadata.actual_method == "hybrid"
    assert result.metadata.model_version == MODEL_VERSION
    assert not result.metadata.fallback_used
    detection, = result.detections
    assert (detection.category, detection.proposed_category) == (expected, proposed)
    assert detection.box == VALUE_BOX
    assert detection.needs_review
    assert (detection.start_ms, detection.end_ms) == (180, 181)
    assert evidence in {item.code for item in detection.evidence}


@pytest.mark.parametrize("label", ["Order ID:", "Invoice:", "Rujukan:"])
def test_negative_field_overrides_phone_shaped_digits(scan, model_scores, label):
    observed = model_scores(PHONE_SCORES)
    baseline = scan(FieldOCR(label, PHONE), "format_only")
    assert [d.category for d in baseline.detections] == ["PHONE"]

    hybrid = scan(FieldOCR(label, PHONE))
    assert len(observed) == 1 and observed[0].cue_negative
    assert hybrid.metadata.status == "completed"
    assert hybrid.metadata.coverage == "full_frame"
    assert hybrid.metadata.actual_method == "hybrid"
    assert not hybrid.detections


@pytest.mark.parametrize(
    "confidence,category,status,read_count",
    [
        pytest.param(.44, "UNCERTAIN", "low_quality", 2, id="below-threshold"),
        pytest.param(.45, "UNCERTAIN", "completed", 1, id="at-threshold-review"),
    ],
)
def test_ocr_confidence_controls_roi_retry_and_review(
    scan, model_scores, confidence, category, status, read_count
):
    observed = model_scores(PHONE_SCORES)
    engine = FieldOCR("Telefon:", PHONE, confidence)
    result = scan(engine)
    assert len(engine.read_sizes) == read_count
    assert engine.read_sizes[0] == (240, 120)
    if read_count == 2:
        assert engine.read_sizes[1] != engine.read_sizes[0]
    assert len(observed) == 1 and observed[0].ocr_confidence == confidence
    assert result.metadata.status == status
    assert result.metadata.coverage == "full_frame"
    detection, = result.detections
    assert (detection.category, detection.proposed_category) == (category, "PHONE")
    assert detection.box == VALUE_BOX
    assert ("OCR_LOW_CONFIDENCE" in {item.code for item in detection.evidence}) == (read_count == 2)


def test_prediction_failure_reports_rules_fallback(scan, monkeypatch):
    monkeypatch.setattr(fusion, "load_model", lambda _: (None, MODEL_VERSION))

    def unavailable(*_):
        raise fusion.ModelUnavailable("MODEL_UNAVAILABLE")

    monkeypatch.setattr(fusion, "predict", unavailable)
    result = scan(FieldOCR("Phone:", PHONE))
    assert result.metadata.requested_method == "hybrid"
    assert result.metadata.actual_method == "rules"
    assert result.metadata.fallback_used
    assert result.metadata.warnings == ["MODEL_UNAVAILABLE"]
    detection, = result.detections
    assert (detection.category, detection.method) == ("PHONE", "rules")


def test_ocr_failure_cannot_look_like_a_completed_empty_scan(scan):
    class FailedOCR(FieldOCR):
        def read(self, frame_bgr, meta, roi=None):
            raise OCRModelError("OCR_INFERENCE_FAILED")

    result = scan(FailedOCR(None, PHONE), "rules")
    assert not result.detections
    assert result.metadata.status == "failed"
    assert result.metadata.coverage == "incomplete"
    assert result.metadata.actual_method is None
    assert result.metadata.warnings == ["OCR_INFERENCE_FAILED"]


@pytest.mark.parametrize("label,value", [
    ("Phone:", "012-XXX XXXX"),
    ("Contact:", "+68 11 XXX XXXX"),
    ("Address:", "brief blurred label dispatch notes"),
])
def test_model_phone_without_number_format_stays_reviewable(scan, model_scores, label, value):
    observed = model_scores(PHONE_SCORES)
    result = scan(FieldOCR(label, value))
    detection, = result.detections
    assert not observed[0].regex_phone
    assert detection.category == "UNCERTAIN" and detection.proposed_category == "PHONE"
    assert detection.box == VALUE_BOX and detection.needs_review
    assert "RULE_ML_CONFLICT" in {e.code for e in detection.evidence}
    model_only, = scan(FieldOCR(label, value), "ml_only").detections
    assert model_only.category == "PHONE"  # The unguarded ablation remains comparable.


def test_uncertain_structured_address_has_bounded_runtime_review_margin(scan, model_scores):
    model_scores((.05, .15, .80))
    result = scan(FieldOCR("Alamat:", ADDRESS), "hybrid")
    detection, = result.detections
    assert (detection.category, detection.proposed_category) == ("UNCERTAIN", "ADDRESS")
    assert detection.needs_review
    assert detection.box == BoundingBox(100, 12, 130, 36)
    # Preserve the actual unexpanded OCR value extent for the private evidence.
    assert result.private_association_hints[0].token_boxes == [VALUE_BOX]


def test_nearly_full_frame_address_review_geometry_stays_in_frame(monkeypatch):
    from backend.app.ai.spatial import Candidate
    from backend.app.ai.types import Evidence

    frame = FrameMeta(0, 100, 100, 0, True, 0)
    box = BoundingBox(1, 1, 98, 98)
    token = OCRToken("a", ADDRESS, .92, box, frame, "rapidocr")
    candidate = Candidate([token], ADDRESS, "Alamat", box, .92, 0.0, True, True)
    evidence = [
        Evidence("ADDRESS_COMPONENT_MY", "moderate", "positive", ""),
        Evidence("CUE_ALAMAT_MS", "strong", "positive", ""),
    ]
    covered = fusion._address_review_box(candidate, frame, "UNCERTAIN", "ADDRESS", evidence)
    assert covered == BoundingBox(0, 0, 100, 100)
    evidence.append(Evidence("PUBLIC_LOCATION", "strong", "negative", ""))
    assert fusion._address_review_box(candidate, frame, "UNCERTAIN", "ADDRESS", evidence) == box
