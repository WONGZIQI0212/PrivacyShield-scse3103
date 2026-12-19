"""Generalized address geometry regressions, not coordinates from source fixtures."""
import pytest

from backend.app.ai import classify
from backend.app.ai.spatial import (group_tokens, has_explicit_address_label,
                                    has_explicit_phone_label)
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken
from backend.app.ai.value_localize import has_inline_label


def _sheet(*rows):
    frame = FrameMeta(0, 1024, 320, 0, True, 0)
    tokens = [OCRToken(str(i), value, .95, BoundingBox(x, y, width, 16), frame, "rapidocr")
              for i, (value, x, y, width) in enumerate(rows)]
    return frame, tokens


@pytest.mark.parametrize("label", ["Delivery Address:", "Billing address:", "Alamat Penghantaran:"])
def test_wrapped_value_stays_in_own_label_column(label):
    frame, tokens = _sheet(
        (label, 20, 40, 140),
        ("Recipient Name:", 240, 40, 125),
        ("Unit B-17", 22, 62, 65),
        ("Jalan Simulasi", 96, 62, 100),
        ("Jalan Luar", 242, 62, 74),
        ("81300 Johor", 23, 84, 105),
    )
    anchored, = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert anchored.label_relation and anchored.multiline
    assert anchored.candidate_text == "Unit B-17 Jalan Simulasi 81300 Johor"
    assert anchored.box == BoundingBox(22, 62, 174, 38)
    assert [d.box for d in classify(tokens, frame, "rules") if d.category == "ADDRESS"] == [anchored.box]


def test_empty_address_label_does_not_own_neighbouring_person_or_address():
    _, tokens = _sheet(
        ("Delivery Address:", 20, 40, 132),
        ("Recipient Name:", 245, 40, 122),
        ("No. 34 Jalan Simulasi", 245, 63, 162),
        ("Thank you", 20, 63, 80),
    )
    assert not any(has_explicit_address_label(c.context_text) for c in group_tokens(tokens))


@pytest.mark.parametrize("label", ["Ship to:", "AlamatSurat-Menyurat:"])
def test_multiline_collapsed_address_includes_aligned_postcode_row(label):
    _, tokens = _sheet((label, 20, 40, 170), ("UnitB-12PersiaranMotif", 22, 62, 190),
                       ("Johor81300", 22, 84, 120))
    candidate, = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert candidate.label_relation and candidate.multiline
    assert len(candidate.tokens) == 2
    assert candidate.box == BoundingBox(22, 62, 190, 38)


@pytest.mark.parametrize("label", ["RecipientTel.", "PhoneNo.", "No.Telefon"])
def test_common_collapsed_phone_labels_are_explicit(label):
    assert has_explicit_phone_label(label)


def test_unlabelled_house_street_remains_reviewable_not_confirmed():
    frame, tokens = _sheet(("No. 67", 28, 61, 48), ("Jalan Simulasi", 83, 61, 102))
    detection, = classify(tokens, frame, "rules")
    assert detection.category == "UNCERTAIN"
    assert detection.box == BoundingBox(28, 61, 157, 16)


def test_isolated_unit_is_not_spatially_claimed_by_other_column():
    frame, tokens = _sheet(("Address:", 27, 32, 75), ("Unit", 250, 54, 45),
                           ("Packaging", 307, 54, 82))
    assert not classify(tokens, frame, "rules")




def test_chinese_address_label_continues_into_its_own_column():
    _, tokens = _sheet(
        ("\u6536\u8d27\u5730\u5740\uff1a", 20, 40, 140),
        ("Recipient Name:", 240, 40, 125),
        ("B-7 Jalan Ujian", 22, 62, 120),
        ("Jalan Luar", 242, 62, 74),
        ("81300 Johor", 23, 84, 105),
    )
    anchored, = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert anchored.label_relation and anchored.multiline
    assert anchored.candidate_text == "B-7 Jalan Ujian 81300 Johor"
    assert anchored.box == BoundingBox(22, 62, 120, 38)


@pytest.mark.parametrize("split", [False, True])
def test_chinese_phone_geometry_preserves_number_value_and_neighbor(split):
    label = "\u6536\u4ef6\u4eba\u7535\u8bdd\uff1a"
    number = "+60 12-345 6789"
    phone = [(label, 20, 40, 120), (number, 148, 40, 112)] if split else [(label + number, 20, 40, 240)]
    _, tokens = _sheet(*phone, ("Reference:", 290, 40, 96), ("DEMO-42", 393, 40, 85))
    phone_candidate, = [c for c in group_tokens(tokens) if number == c.candidate_text]
    assert phone_candidate.label_relation
    assert phone_candidate.context_text.startswith(label[:-1])
    assert phone_candidate.box == BoundingBox(148 if split else 20, 40, 112 if split else 240, 16)


def test_bare_chinese_address_label_does_not_claim_other_column():
    _, tokens = _sheet(
        ("\u5730\u5740\uff1a", 20, 40, 60),
        ("Recipient Name:", 240, 40, 125),
        ("No. 71 Jalan Ujian", 242, 62, 158),
    )
    assert not any(has_explicit_address_label(c.context_text) for c in group_tokens(tokens))




def test_distant_public_address_in_same_column_is_not_borrowed_as_context():
    frame, tokens = _sheet(
        ("Delivery Address: No. 41 Jalan Ujian", 20, 40, 183),
        ("81300 Johor", 23, 62, 105),
        ("Public campus 81200 Johor", 20, 142, 155),
    )
    anchor, = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert "Public campus" not in anchor.context_text
    assert [d.box for d in classify(tokens, frame, "rules") if d.category == "ADDRESS"] == [anchor.box]


def test_public_location_inside_explicit_value_is_not_discarded():
    frame, tokens = _sheet(("Address: Public campus No. 41 Jalan Ujian", 20, 40, 250))
    anchor, = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert "Public campus" in anchor.candidate_text
    assert all(d.category != "ADDRESS" for d in classify(tokens, frame, "rules"))


def test_exact_phone_field_can_associate_across_a_wide_grid_gap():
    frame, tokens = _sheet(("Mobile:", 20, 40, 55), ("012-345 6789", 150, 40, 112),
                           ("Tracking ID:", 300, 40, 96), ("987654321012", 403, 40, 112))
    candidates = [c for c in group_tokens(tokens) if has_explicit_phone_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.label_relation and candidate.candidate_text == "012-345 6789"
    assert candidate.box == BoundingBox(150, 40, 112, 16)
    assert candidate.distance_normalized > 4


def test_explicit_phone_can_cross_a_wide_gutter_but_stops_before_tracking_field():
    frame, tokens = _sheet(("Recipient Mobile:", 20, 40, 130),
                           ("014-782 4900", 300, 40, 112),
                           ("Tracking ID:", 440, 40, 90),
                           ("987654321012", 550, 40, 112))
    candidates = [c for c in group_tokens(tokens)
                  if has_explicit_phone_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.candidate_text == "014-782 4900"
    assert candidate.box == BoundingBox(300, 40, 112, 16)
    assert "Tracking" not in candidate.context_text


def test_collapsed_recipient_phone_label_associates_only_the_complete_shape():
    frame, tokens = _sheet(("RecipientMobile:", 20, 40, 130),
                           ("014-782 4900", 300, 40, 112),
                           ("Tracking ID:", 440, 40, 90),
                           ("987654321012", 550, 40, 112))
    candidates = [c for c in group_tokens(tokens)
                  if has_explicit_phone_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.candidate_text == "014-782 4900"
    assert candidate.label_relation


def test_mobile_number_can_cross_a_very_wide_gutter_and_trackingid_stays_separate():
    frame, tokens = _sheet(("Mobile Number:", 20, 40, 92),
                           ("014-782 4900", 310, 40, 112),
                           ("TrackingID:", 455, 40, 84),
                           ("987654321012", 560, 40, 112))
    candidates = [c for c in group_tokens(tokens)
                  if has_explicit_phone_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.candidate_text == "014-782 4900"
    assert candidate.box == BoundingBox(310, 40, 112, 16)
    assert "Tracking" not in candidate.context_text


def test_single_box_inline_phone_label_and_value_remain_separately_reviewable():
    from backend.app.ai.value_localize import has_inline_label
    token = OCRToken("line", "Recipient Phone: 014-782 4900", .97,
                     BoundingBox(20, 40, 330, 18),
                     FrameMeta(0, 1024, 320, 0, True, 0), "rapidocr")
    candidate, = [c for c in group_tokens([token]) if c.label_relation]
    assert candidate.candidate_text == "014-782 4900"
    assert candidate.field_label == "Recipient Phone"
    assert has_inline_label(candidate)


def test_single_box_inline_address_label_splits_only_a_credible_value():
    from backend.app.ai.value_localize import has_inline_label
    token = OCRToken("line", "Delivery Address: No. 18 Jalan Contoh", .97,
                     BoundingBox(20, 40, 330, 18),
                     FrameMeta(0, 1024, 320, 0, True, 0), "rapidocr")
    candidate, = [c for c in group_tokens([token]) if c.label_relation]
    assert candidate.candidate_text == "No. 18 Jalan Contoh"
    assert candidate.field_label == "Delivery Address"
    assert has_inline_label(candidate)


def test_explicit_address_can_cross_a_wide_gutter_without_borrowing_tracking():
    frame, tokens = _sheet(("AlamatPenghantaran:", 20, 40, 155),
                           ("No. 27 Lorong Rekaan", 330, 40, 180),
                           ("Tracking ID:", 540, 40, 90),
                           ("987654321012", 650, 40, 112))
    candidates = [c for c in group_tokens(tokens)
                  if has_explicit_address_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.candidate_text == "No. 27 Lorong Rekaan"
    assert candidate.box == BoundingBox(330, 40, 180, 16)
    assert "Tracking" not in candidate.context_text


def test_address_field_can_associate_multi_token_value_across_grid_gap():
    frame, tokens = _sheet(("Delivery Address:", 20, 40, 100), ("No. 18", 195, 40, 52),
                           ("Jalan Simulasi", 252, 40, 104), ("Tracking ID:", 380, 40, 96),
                           ("987654321012", 483, 40, 112))
    candidates = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.label_relation and candidate.candidate_text == "No. 18 Jalan Simulasi"
    assert candidate.box == BoundingBox(195, 40, 161, 16)
    assert "Tracking" not in candidate.context_text


def test_hyphenated_ship_to_field_associates_complete_wide_grid_address():
    frame, tokens = _sheet(("Ship-to Address:", 20, 40, 150),
                           ("Unit C-18", 330, 40, 88),
                           ("Jalan Reka", 424, 40, 86),
                           ("Tracking ID:", 540, 40, 90),
                           ("987654321012", 650, 40, 112))
    candidates = [c for c in group_tokens(tokens)
                  if has_explicit_address_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.candidate_text == "Unit C-18 Jalan Reka"


@pytest.mark.parametrize(("label", "value"), [
    ("Delivery Address:", "Block B-4 Taman Test"),
    ("Alamat Rumah:", "Apartment C-10 Jalan Warna"),
])
def test_stacked_explicit_address_uses_credible_value_structure(label, value):
    frame, tokens = _sheet((label, 20, 40, 142), (value, 28, 72, 260))
    candidates = [c for c in group_tokens(tokens)
                  if has_explicit_address_label(c.context_text)]
    assert len(candidates) == 1
    candidate, = candidates
    assert candidate.label_relation and candidate.candidate_text == value


def test_single_ocr_character_omission_in_address_label_keeps_value_reviewable():
    frame, tokens = _sheet(("Delivery Addres:No.18JalanSimulasi", 20, 40, 302))
    candidate, = [c for c in group_tokens(tokens) if has_explicit_address_label(c.context_text)]
    assert candidate.label_relation and candidate.field_label == "Address"
    assert candidate.candidate_text == "No.18JalanSimulasi"
    assert has_inline_label(candidate)


def test_collapsed_malay_label_and_value_remain_associated():
    token = OCRToken("line", "AlamatPenghantaran:No.27LorongRekaan", .98,
                     BoundingBox(20, 40, 300, 16),
                     FrameMeta(0, 1024, 320, 0, True, 0), "rapidocr")
    candidate, = [c for c in group_tokens([token])
                  if has_explicit_address_label(c.context_text)]
    assert candidate.label_relation and candidate.candidate_text == "No.27LorongRekaan"
    assert has_inline_label(candidate)
