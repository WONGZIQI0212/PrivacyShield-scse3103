"""Integration-style checks at the existing scan_frame/Tokens API boundary."""

from pathlib import Path

import numpy as np
import pytest

from backend.app.ai import fusion, value_localize
from backend.app.ai.ocr.base import OCRModelError
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken

FRAME = FrameMeta(0, 960, 240, 0, True, 0)
IMAGE = np.full((240, 960, 3), 255, dtype=np.uint8)
LABEL = BoundingBox(35, 45, 218, 26)
VALUE = BoundingBox(270, 45, 316, 26)
FOLLOW = BoundingBox(274, 80, 255, 26)


class FakeEngine:
    engine_id = "rapidocr"


def run(monkeypatch, tokens, scores, *, localize=None):
    def read(output, frame, meta, engine, mode, roi):
        if roi is not None:
            return
        assert roi is None
        output.extend(OCRToken(str(i), text, confidence, box, FRAME, "rapidocr")
                      for i, (text, box, confidence) in enumerate(tokens))

    monkeypatch.setattr(fusion, "_read_variant", read)
    monkeypatch.setattr(fusion, "choose_variants", lambda _: ["original"])
    monkeypatch.setattr(fusion, "_address_retry_region", lambda *_: None)
    monkeypatch.setattr(fusion, "_phone_retry_region", lambda *_: None)
    monkeypatch.setattr(fusion, "load_model", lambda *_: (None, "synthetic-unit-model"))
    monkeypatch.setattr(fusion, "predict", lambda *_: (scores, "synthetic-unit-model"))
    if localize is not None:
        monkeypatch.setattr(value_localize, "localize_value", localize)
    return fusion.scan_frame(IMAGE, FRAME, FakeEngine(), "hybrid", model_dir=Path("unit/unused"))


BG = {"PHONE": .09, "ADDRESS": .11, "NON_SENSITIVE": .8}
ADDR = {"PHONE": .08, "ADDRESS": .48, "NON_SENSITIVE": .44}


def test_separate_confirmed_address_is_not_expanded_into_neighbours(monkeypatch):
    result = run(monkeypatch, [("Delivery Address:", LABEL, .98),
                              ("Unit D-12 Lorong Ujian", VALUE, .97)], ADDR)
    assert [(d.category, d.box) for d in result.detections] == [("ADDRESS", VALUE)]


@pytest.mark.parametrize("failure", ("mismatched_reread", "unavailable_crop"))
def test_merged_weak_address_without_geometry_remains_reviewable(monkeypatch, failure):
    def unresolved(*args):
        if failure == "unavailable_crop":
            raise OCRModelError("unavailable")
        return None

    merged = LABEL.union(VALUE)
    result = run(monkeypatch, [("Address: Unit D-12 Lorong Ujian", merged, .97)],
                 ADDR, localize=unresolved)
    assert [(d.category, d.proposed_category) for d in result.detections] == [
        ("UNCERTAIN", "ADDRESS")
    ]
    assert result.detections[0].box.union(VALUE) == result.detections[0].box
    assert result.metadata.status == "completed"


def test_review_does_not_confuse_valid_chinese_field_with_tracking(monkeypatch):
    number = "017-681 9024"  # Fictitious fixture; only format is tested.
    other = BoundingBox(615, 45, 300, 26)
    result = run(monkeypatch, [("\u8054\u7cfb\u7535\u8bdd:", LABEL, .98),
                              (number, VALUE, .97),
                              (f"Tracking: {number}", other, .98)], BG)
    assert [(d.category, d.box) for d in result.detections] == [("PHONE", VALUE)]


def test_chinese_exact_merged_value_requires_independent_value_box(monkeypatch):
    text = "\u7535\u8bdd: +60 18-306 6711"
    merged = LABEL.union(VALUE)
    no_geometry = run(monkeypatch, [(text, merged, .99)], BG, localize=lambda *_: None)
    assert [(d.category, d.proposed_category) for d in no_geometry.detections] == [
        ("UNCERTAIN", "PHONE")
    ]
    yes_geometry = run(monkeypatch, [(text, merged, .99)], BG, localize=lambda *_: VALUE)
    assert [(d.category, d.box) for d in yes_geometry.detections] == [("PHONE", VALUE)]


def test_bilingual_multiline_keeps_both_value_lines_not_its_label(monkeypatch):
    rows = [("Shipping Address / \u6536\u4ef6\u5730\u5740:", LABEL, .98),
            ("\u7eff\u7530\u8def18\u53f7", VALUE, .97),
            ("81400 \u67d4\u4f5b\u5dde", FOLLOW, .99)]
    result = run(monkeypatch, rows, BG)
    detection, = result.detections
    assert detection.category == "ADDRESS"
    required = VALUE.union(FOLLOW)
    assert detection.box.union(required) == detection.box
    # The line-sized guard preserves all continuations but does not
    # swallow the separate label to the left.
    assert detection.box.x >= LABEL.x + LABEL.width
    assert detection.box.width < required.width + 30


def test_foreign_phone_with_chinese_cue_is_not_confirmed(monkeypatch):
    scores = {"PHONE": .92, "ADDRESS": .04, "NON_SENSITIVE": .04}
    result = run(monkeypatch, [("\u8054\u7cfb\u7535\u8bdd:", LABEL, .98),
                              ("+86 136 0000 1283", VALUE, .97)], scores)
    assert not any(d.category in {"PHONE", "ADDRESS"} for d in result.detections)


@pytest.mark.parametrize("form", ["Tel\u7535\u8bdd:", "\u7535\u8bddTel:", "Tel \u7535\u8bdd:"])
def test_script_boundary_only_unites_same_role(form):
    from backend.app.ai.rules import chinese_label_prefix, localized_chinese_field

    label, value = chinese_label_prefix(form + " +60 12-796 8203")
    assert localized_chinese_field(value, label) == "PHONE"
    assert chinese_label_prefix("Tracking\u7535\u8bdd: 012-796 8203") is None
    assert chinese_label_prefix("Tel\u5730\u5740: 012-796 8203") is None


def test_edge_padding_can_pass_only_with_measured_blank_source_gap():
    from backend.app.ai.value_localize import _quiet_cut

    blank = IMAGE.copy()
    blank[VALUE.y:VALUE.y + VALUE.height, VALUE.x + 5:VALUE.x + 10] = 26
    assert _quiet_cut(blank, VALUE, VALUE.x + 3)
    faint = blank.copy()
    faint[VALUE.y + 8:VALUE.y + 9, VALUE.x + 3] = 232
    assert not _quiet_cut(faint, VALUE, VALUE.x + 3)
    assert not _quiet_cut(blank, VALUE, VALUE.x)



def test_multiline_restores_observed_far_edge_but_not_merged_label():
    from backend.app.ai.spatial import Candidate

    first = BoundingBox(55, 45, 430, 26)  # merged label at far left
    next_line = BoundingBox(180, 83, 290, 24)
    token1 = OCRToken("whole", "Address: Unit K-6 Jalan Ujian", .92, first, FRAME, "rapidocr")
    token2 = OCRToken("continued", "81800 Johor", .93, next_line, FRAME, "rapidocr")
    raw = first.union(next_line)
    candidate = Candidate([token1, token2], "Unit K-6 Jalan Ujian 81800 Johor",
                          "Address", raw, .92, .3, True, True, "Address")
    proved = BoundingBox(178, 47, 292, 60)
    protected = fusion._geometry_with_coverage_guard(proved, candidate, FRAME, "ADDRESS")
    assert protected.x > raw.x + 80
    assert protected.x + protected.width > raw.x + raw.width
    assert protected.union(proved) == protected



@pytest.mark.parametrize(("prefix", "value", "label"), [
    ("Recipient postal address:", "Unit P-31 Jalan Ujian", "Recipient postal address"),
    ("Shipping mailing address:", "Unit H-7 Persiaran Reka", "Shipping mailing address"),
    ("Alamat penghantaran penerima:", "Unit K-11 Jalan Contoh", "Alamat penghantaran penerima"),
    ("Nombor telefon pengirim:", "+60 12 694 0842", "Nombor telefon pengirim"),
    ("Notify by mobile:", "017-694 0842", "Notify by mobile"),
])
def test_anchored_field_synonyms_keep_exact_value_in_its_own_column(prefix, value, label):
    from backend.app.ai.spatial import group_tokens

    tokens = [OCRToken("label", prefix, .99, LABEL, FRAME, "rapidocr"),
              OCRToken("value", value, .97, VALUE, FRAME, "rapidocr"),
              OCRToken("next", "Tracking: 017-694 1624", .99, BoundingBox(612,45,320,26),
                       FRAME, "rapidocr")]
    detection, = [c for c in group_tokens(tokens) if c.field_label == label]
    assert detection.candidate_text == value and detection.box == VALUE
