"""Unit regression for anchored evidence and frozen model features, not OCR accuracy."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.ai import fusion
from backend.app.ai.ml.features import make_observation
from backend.app.ai.rules import evidence
from backend.app.ai.spatial import Candidate
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken


FRAME = FrameMeta(0, 440, 140, 0, True, 0)
VALUE = BoundingBox(130, 40, 190, 26)


def run(monkeypatch, label, text, scores, confidence=.94, *, verified_value=False,
        require_value_geometry=False):
    def mock_predict(observation, unused_model_directory):
        return dict(zip(("PHONE", "ADDRESS", "NON_SENSITIVE"), scores)), "test-model"
    monkeypatch.setattr(fusion, "predict", mock_predict)
    token = OCRToken("value", text, confidence, VALUE, FRAME, "rapidocr")
    c = Candidate([token], text, label, VALUE, confidence, .4 if label else None, bool(label))
    return fusion._decide(c, "hybrid", Path("unused/model"),
                          verified_value=verified_value,
                          require_value_geometry=require_value_geometry)


@pytest.mark.parametrize(("label", "text", "scores", "category", "hint"), [
    ("Tel:", "(04) 240 1700", (.78, .07, .15), "PHONE", "PHONE"),
    ("Tel:", "(04) 240 1700", (.48, .09, .43), "UNCERTAIN", "PHONE"),
    ("Delivery Address:", "No. 21 Persiaran Ujian", (.08, .49, .43), "ADDRESS", "ADDRESS"),
    ("Address:", "Unit B-31 Jalan Demo", (.11, .47, .42), "ADDRESS", "ADDRESS"),
    ("Phone:", "0147824900", (.50, .45, .05), "UNCERTAIN", "PHONE"),
    ("", "0147824900", (.91, .04, .05), "UNCERTAIN", "PHONE"),
    ("Tracking:", "0147824900", (.48, .06, .46), "NON_SENSITIVE", None),
    ("Tracking: Phone:", "0147824900", (.72, .06, .22), "UNCERTAIN", "PHONE"),
    ("", "81731", (.05, .49, .46), "NON_SENSITIVE", None),
    ("", "No. 21 Persiaran Ujian", (.07, .44, .49), "UNCERTAIN", None),
    ("", "University campus Persiaran Ujian", (.10, .52, .38), "NON_SENSITIVE", None),
    ("Address:", "No. 29 Jalan Demo, Singapore 249001", (.03, .94, .03), "UNCERTAIN", "ADDRESS"),
])
def test_anchored_and_negative_precedence(monkeypatch, label, text, scores, category, hint):
    result = run(monkeypatch, label, text, scores)
    assert result[:2] == (category, hint)


def test_low_quality_is_not_negative_evidence(monkeypatch):
    category, hint, *_ = run(monkeypatch, "Tracking:", "0147824900", (.48, .06, .46), .37)
    assert (category, hint) == ("UNCERTAIN", "PHONE")


def test_evidence_v2_does_not_silently_change_fitted_boolean_features():
    assert "PHONE_FORMAT_MY" in {e.code for e in evidence("(04) 240 1700", "Tel:")}
    assert "NEGATIVE_REFERENCE" in {e.code for e in evidence("0147824900", "Tracking:")}
    assert not make_observation("(04) 240 1700", "Tel:").regex_phone
    assert not make_observation("0147824900", "Tracking:").cue_negative


@pytest.mark.parametrize(("label", "text"), [
    ("Mobile:", "012-345 6789"),
    ("Telefon:", "016 246 8135"),
    ("Telephone:", "(03) 2468 1357"),
])
def test_verified_explicit_phone_field_stays_reviewable_on_model_conflict(
        monkeypatch, label, text):
    result = run(monkeypatch, label, text, (.05, .08, .87),
                 verified_value=True, require_value_geometry=True)
    assert result[:2] == ("UNCERTAIN", "PHONE")
    assert any(item.code == "RULE_ML_CONFLICT" for item in result[3])


def test_explicit_phone_value_stays_reviewable_without_verified_geometry(monkeypatch):
    result = run(monkeypatch, "Mobile:", "012-345 6789", (.05, .08, .87),
                 require_value_geometry=True)
    assert result[:2] == ("UNCERTAIN", "PHONE")


def test_verified_complete_phone_field_resolves_small_model_margin(monkeypatch):
    result = run(monkeypatch, "Recipient Mobile:", "014-782 4900", (.48, .09, .43),
                 verified_value=True, require_value_geometry=True)
    assert result[:2] == ("PHONE", "PHONE")
    assert any(item.code == "SPATIAL_LABEL_VALUE"
               and item.detail == fusion.STRUCTURED_FIELD_CONFIRMATION for item in result[3])


def test_spatially_associated_field_label_reaches_rule_and_model_context(monkeypatch):
    def mock_predict(observation, unused_model_directory):
        assert observation.cue_phone_ms
        return {"PHONE": .48, "ADDRESS": .09, "NON_SENSITIVE": .43}, "test-model"
    monkeypatch.setattr(fusion, "predict", mock_predict)
    token = OCRToken("value", "016-246 8135", .94, VALUE, FRAME, "rapidocr")
    candidate = Candidate([token], token.text, "", VALUE, .94, .4, True,
                          field_label="Telefon untuk penghantaran")
    result = fusion._decide(candidate, "hybrid", Path("unused/model"), verified_value=True,
                            require_value_geometry=True)
    assert result[:2] == ("PHONE", "PHONE")
    assert "CUE_TELEFON_MS" in {item.code for item in result[3]}


@pytest.mark.parametrize(("label", "text", "scores", "category"), [
    ("Recipient Mobile:", "014-782 4900", (.12, .18, .70), "UNCERTAIN"),
    ("Delivery Address:", "No. 21 Persiaran Ujian", (.12, .18, .70), "UNCERTAIN"),
])
def test_background_score_at_support_floor_keeps_review(monkeypatch, label, text, scores, category):
    result = run(monkeypatch, label, text, scores, verified_value=True,
                 require_value_geometry=True)
    assert result[0] == category


@pytest.mark.parametrize(("label", "text", "scores", "category"), [
    ("Recipient Mobile:", "014-782 4900", (.12, .18, .69), "PHONE"),
    ("Delivery Address:", "No. 21 Persiaran Ujian", (.12, .18, .69), "ADDRESS"),
])
def test_exact_field_and_geometry_can_override_weak_background_score(
        monkeypatch, label, text, scores, category):
    result = run(monkeypatch, label, text, scores, verified_value=True,
                 require_value_geometry=True)
    assert result[:2] == (category, category)


def test_inline_address_does_not_confirm_when_value_box_is_unverified(monkeypatch):
    result = run(monkeypatch, "Delivery Address:", "No. 21 Persiaran Ujian",
                 (.05, .90, .05), require_value_geometry=True)
    assert result[:2] == ("UNCERTAIN", "ADDRESS")


def test_verified_phone_anchor_preserves_negative_and_conflicting_field_guards(monkeypatch):
    negative = run(monkeypatch, "Tracking:", "012-345 6789", (.05, .08, .87),
                   verified_value=True, require_value_geometry=True)
    conflict = run(monkeypatch, "Phone: Address:", "No. 18 Jalan Contoh", (.05, .08, .87),
                    verified_value=True, require_value_geometry=True)
    assert negative[0] != "PHONE"
    assert conflict[0] == "UNCERTAIN"


def test_inline_postcode_label_and_five_digits_do_not_become_address(monkeypatch):
    result = run(monkeypatch, "", "Postcode: 43000", (.03, .94, .03))
    assert result[:2] == ("NON_SENSITIVE", None)


def test_verified_class_drops_only_same_region_duplicate_review_proposal():
    box = BoundingBox(55, 170, 476, 63)
    other = BoundingBox(570, 170, 250, 60)
    candidates = [
        Candidate([], "full address", "Address", box, .96, 0, True),
        Candidate([], "same row fragment", "Address", box, .92, 0, True),
        Candidate([], "neighboring address", "Address", other, .92, 0, True),
    ]
    detections = [SimpleNamespace(category="ADDRESS", proposed_category="ADDRESS"),
                  SimpleNamespace(category="UNCERTAIN", proposed_category="ADDRESS"),
                  SimpleNamespace(category="UNCERTAIN", proposed_category="ADDRESS")]
    assert fusion._keep_detection_candidates(detections, candidates) == [True, False, True]


def test_narrow_verified_address_box_replaces_same_label_broad_review_box():
    broad = BoundingBox(82, 298, 757, 165)
    precise = BoundingBox(366, 334, 453, 111)
    candidates = [
        Candidate([], "Alamat rumah Unit 16-B Lorong Sampel", "Alamat rumah",
                  broad, .96, 0, True, multiline=True, field_label="Alamat rumah"),
        Candidate([], "Unit 16-B Lorong Sampel", "Alamat rumah",
                  BoundingBox(102, 316, 717, 129), .96, 0, True,
                  multiline=True, field_label="Alamat rumah"),
    ]
    detections = [SimpleNamespace(category="UNCERTAIN", proposed_category="ADDRESS", box=broad),
                  SimpleNamespace(category="ADDRESS", proposed_category="ADDRESS", box=precise)]
    assert fusion._keep_detection_candidates(detections, candidates) == [False, True]


def test_exact_duplicate_phone_reads_keep_one_and_preserve_distinct_fields():
    box = BoundingBox(100, 40, 180, 28)
    overlap = BoundingBox(102, 41, 178, 27)
    candidates = [
        Candidate([], "012-345 6789", "Hubungi penerima", box, .91, 0, True,
                  field_label="Hubungi penerima"),
        Candidate([], "0123456789", "Hubungi penerima", overlap, .97, 0, True,
                  field_label="Hubungi penerima"),
        Candidate([], "012-345 6789", "Telefon pengirim", box, .96, 0, True,
                  field_label="Telefon pengirim"),
    ]
    detections = [SimpleNamespace(category="PHONE", proposed_category="PHONE", box=box)
                  for _ in candidates]
    assert fusion._keep_detection_candidates(detections, candidates) == [False, True, True]



def test_local_phone_reread_replaces_only_a_nearby_observed_whole_value():
    def reading(text, context, box, score=.96):
        token = OCRToken(text, text, score, box, FRAME, "rapidocr")
        return Candidate([token], text, context, box, score, .3 if context else None, bool(context))

    original = reading("014-782 49001", "Phone", VALUE)
    colleague = reading("03-2468 1357", "Phone", BoundingBox(129, 103, 190, 26))
    order = reading(original.candidate_text, "Tracking: Phone", VALUE)
    recovered = reading("014-782 4900", "", BoundingBox(145, 40, 180, 26))
    unrelated = reading("014-782 4900", "", colleague.box)
    weak = reading("014-782 4900", "", recovered.box, .73)
    conflict = reading("014-782 4901", "", recovered.box)
    assert fusion._phone_retry_region([order, colleague, original], FRAME)[0] == original
    assert fusion._phone_retry_region([order, colleague], FRAME) is None
    assert fusion._replace_phone_with_reread([order, colleague, original], original, [unrelated, weak])[-1] == original
    assert fusion._replace_phone_with_reread([original], original, [recovered, conflict]) == [original]
    updated = fusion._replace_phone_with_reread([colleague, original], original, [recovered, unrelated])
    assert updated[0] == colleague and updated[1].candidate_text == recovered.candidate_text
    assert updated[1].context_text == original.context_text
    assert updated[1].box == original.box.union(recovered.box)
