import numpy as np
import pytest

from backend.app.ai.spatial import group_tokens
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken
from backend.app.ai.value_localize import has_inline_label, localize_value


META = FrameMeta(0, 420, 120, 0, True, 0)
FRAME = np.full((120, 420, 3), 255, np.uint8)


def _candidate(label, value, other=None):
    text = label + ": " + value
    tokens = [OCRToken("line", text, .97, BoundingBox(20, 40, 244, 20), META, "rapidocr")]
    if other:
        tokens.append(OCRToken("known", other, .97, BoundingBox(266, 40, 60, 20), META, "rapidocr"))
    candidate, = group_tokens(tokens)
    return candidate


@pytest.mark.parametrize("label,value", [
    ("Address", "No. 14 Jalan Ujian"), ("Tel", "012-345 6789"),
    ("No. Telefon", "012-345 6789"), ("Nombor Telefon", "012-345 6789"),
])
def test_independent_full_value_bounds_not_estimated(monkeypatch, label, value):
    from backend.app.ai import value_localize as module

    candidate = _candidate(label, value)
    assert has_inline_label(candidate)
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            # Source ROI starts at (91, 34), and is upscaled 2x.
            return [OCRToken("value", value, .96, BoundingBox(18, 12, 310, 36), meta, "rapidocr")]

    result = localize_value(FRAME, META, Engine(), candidate)
    assert result == BoundingBox(100, 40, 155, 18)


@pytest.mark.parametrize("response,score,keep_known", [
    ("Address: No. 14 Jalan Ujian", .96, False),
    ("No. 14 Jalan", .96, False),
    ("No. 14 Jalan Ujian", .60, False),
    ("No. 14 Jalan Ujian Johor", .96, True),
])
def test_incomplete_labelled_or_unverified_read_does_not_shrink(monkeypatch, response, score, keep_known):
    from backend.app.ai import value_localize as module

    candidate = _candidate("Address", "No. 14 Jalan Ujian", "Johor" if keep_known else None)
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("output", response, score, BoundingBox(18, 12, 310, 36), meta, "rapidocr")]

    assert localize_value(FRAME, META, Engine(), candidate) is None


def test_a_value_already_separate_from_label_does_not_need_rereading():
    label = OCRToken("label", "Address:", .97, BoundingBox(20, 40, 65, 20), META, "rapidocr")
    value = OCRToken("value", "No. 14 Jalan Ujian", .97, BoundingBox(96, 40, 180, 20), META, "rapidocr")
    candidate, = group_tokens([label, value])
    assert not has_inline_label(candidate)
    assert localize_value(FRAME, META, None, candidate) is None


def test_merged_address_token_can_be_split_by_a_complete_source_reread(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Alamat", "No.18JalanContoh")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [
                OCRToken("no", "No.", .96, BoundingBox(18, 12, 45, 36), meta, "rapidocr"),
                OCRToken("number", "18", .96, BoundingBox(70, 12, 30, 36), meta, "rapidocr"),
                OCRToken("road", "Jalan", .96, BoundingBox(112, 12, 70, 36), meta, "rapidocr"),
                OCRToken("name", "Contoh", .96, BoundingBox(188, 12, 80, 36), meta, "rapidocr"),
            ]

    result = localize_value(FRAME, META, Engine(), candidate)
    assert result is not None
    assert result.x > candidate.tokens[0].box.x
    assert result.width < candidate.box.width


def test_multiline_address_localization_allows_punctuation_only_crop_variance(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Alamat penghantaran", "No. 14 Jalan Ujian")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("value", "No 14, Jalan Ujian", .97,
                             BoundingBox(10, 12, 155, 18), meta, "rapidocr")]

    result = localize_value(FRAME, META, Engine(), candidate)
    assert result is not None
    assert result.x > candidate.tokens[0].box.x
    assert result.width < candidate.box.width


def test_address_with_ambiguous_letter_keeps_verified_geometry_without_rewriting_text(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("AlamatPenghantaran", "No.31JalanIlustrasi,Selangor40150")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("value", "No. 31 Jalan llustrasi, Selangor 40150", .98,
                             BoundingBox(18, 12, 310, 36), meta, "rapidocr")]

    result = localize_value(FRAME, META, Engine(), candidate)
    assert result is not None
    assert result.x > candidate.tokens[0].box.x
    assert result.width < candidate.box.width


@pytest.mark.parametrize("reread", [
    "No. 31 Jalan Ilustrasi, Selangor 40180",  # numeric disagreement
    "No. 31 Selangor 40150",  # incomplete street structure
])
def test_address_geometry_fallback_rejects_incomplete_or_changed_digits(monkeypatch, reread):
    from backend.app.ai import value_localize as module
    candidate = _candidate("AlamatPenghantaran", "No.31JalanIlustrasi,Selangor40150")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("value", reread, .98, BoundingBox(18, 12, 310, 36), meta, "rapidocr")]

    assert localize_value(FRAME, META, Engine(), candidate) is None


def test_compact_address_crop_may_split_at_one_punctuation_error(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Alamat", "Lot208JalanGrafik,Melaka75450")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [
                OCRToken("left", "Lot 208Jalan(", .94, BoundingBox(20, 12, 150, 36), meta, "rapidocr"),
                OCRToken("right", "Grafik, Melaka 75450", .99,
                         BoundingBox(160, 12, 130, 36), meta, "rapidocr"),
            ]

    result = localize_value(FRAME, META, Engine(), candidate)
    assert result is not None
    assert result.x > candidate.tokens[0].box.x
    assert result.width < candidate.box.width


@pytest.mark.parametrize("groups,expected", [
    (("012", "345", "6789"), True),
    (("012", "345", "6780"), False),
])
def test_phone_crop_components_require_exact_ordered_digits(monkeypatch, groups, expected):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Mobile", "012-345 6789")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken(str(index), value, .98,
                             BoundingBox(16 + index * 54, 12, 48, 36), meta, "rapidocr")
                    for index, value in enumerate(groups)]

    result = localize_value(FRAME, META, Engine(), candidate)
    assert (result is not None) is expected


def test_spaced_address_does_not_use_merged_text_equivalence(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Alamat", "No. 18 Jalan Contoh")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("value", "No.18JalanContoh", .96,
                             BoundingBox(18, 12, 250, 36), meta, "rapidocr")]

    assert localize_value(FRAME, META, Engine(), candidate) is None


def test_primary_phone_read_uses_a_verified_blank_source_gap_if_crop_reread_fails():
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
    image = Image.new("RGB", (420, 120), "white")
    draw = ImageDraw.Draw(image)
    label, value = "Mobile:", "012-345 6789"
    draw.text((20, 40), label, font=font, fill="black")
    value_x = int(20 + draw.textlength(label + " ", font=font))
    draw.text((value_x, 40), value, font=font, fill="black")
    line = draw.textbbox((20, 40), label + " " + value, font=font)
    meta = FrameMeta(0, 420, 120, 0, True, 0)
    source = OCRToken("whole", "Mobile:012-345 6789", .98,
                      BoundingBox(line[0], line[1], line[2]-line[0], line[3]-line[1]),
                      meta, "rapidocr")
    candidate, = group_tokens([source])

    class FailedCropOCR:
        def read(self, crop, crop_meta):
            return []

    result = localize_value(np.asarray(image)[:, :, ::-1].copy(), meta, FailedCropOCR(), candidate)
    assert result is not None and result.x < value_x < result.x + result.width
    assert result.x > source.box.x
    label_mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(label_mask).text((20, 40), label, font=font, fill=255)
    mask = np.zeros((120, 420), dtype=bool)
    mask[result.y:result.y + result.height, result.x:result.x + result.width] = True
    assert not (mask & (np.asarray(label_mask) > 0)).any()




@pytest.mark.parametrize("newline", [False, True])
def test_only_rereads_mixed_prefix_and_preserves_known_word_boxes(monkeypatch, newline):
    from backend.app.ai import value_localize as module

    first = OCRToken("line", "Address: No. 14 Jalan Ujian", .97,
                     BoundingBox(20, 40, 244, 20), META, "rapidocr")
    known = OCRToken("known", "81300 Johor", .97,
                     BoundingBox(101 if newline else 267, 66 if newline else 40, 78, 20), META, "rapidocr")
    # Model the already-established address association at the localizer boundary.
    from backend.app.ai.spatial import Candidate
    full = first.box.union(known.box)
    candidate = Candidate([first, known], "No. 14 Jalan Ujian 81300 Johor", "Address",
                          full, .97, 0, True, newline)
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            # No portion of a lower continuation row is in this ROI.
            if newline:
                assert image.shape[0] <= 128
            return [OCRToken("value", "No. 14 Jalan Ujian", .96, BoundingBox(18, 12, 310, 36),
                             meta, "rapidocr")]

    assert localize_value(FRAME, META, Engine(), candidate) == BoundingBox(100, 40, 155, 18).union(known.box)


def test_split_crop_tokens_preserve_no_abbreviation_boundary_with_known_next_row(monkeypatch):
    from backend.app.ai import value_localize as module
    from backend.app.ai.spatial import Candidate

    frame = FrameMeta(1400, 1280, 400, 14, True, 1400)
    first = OCRToken("line", "Alamat Surat-Menyurat:No. 31 Jalan Indah", .96,
                     BoundingBox(55, 171, 475, 25), frame, "rapidocr")
    known = OCRToken("known", "Pahang26000", .987,
                     BoundingBox(318, 204, 163, 29), frame, "rapidocr")
    candidate = Candidate([first, known], "No. 31 Jalan Indah Pahang26000",
                          "Alamat Surat-Menyurat", first.box.union(known.box),
                          .96, 0, True, True, "Alamat Surat-Menyurat")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 310)

    class Engine:
        def read(self, image, meta):
            return [
                OCRToken("no", "No.", .96, BoundingBox(6, 12, 24, 36), meta, "rapidocr"),
                OCRToken("number", "31", .96, BoundingBox(35, 12, 26, 36), meta, "rapidocr"),
                OCRToken("road", "Jalan", .96, BoundingBox(66, 12, 45, 36), meta, "rapidocr"),
                OCRToken("name", "Indah", .96, BoundingBox(116, 12, 50, 36), meta, "rapidocr"),
            ]

    result = localize_value(np.full((400, 1280, 3), 255, np.uint8), frame, Engine(), candidate)
    assert result == BoundingBox(311, 170, 170, 63)


@pytest.mark.parametrize("label", ["Tel", "\u7535\u8bdd", "No. Telefon", "Nombor Telefon"])
def test_phone_segmentation_spaces_do_not_change_value_identity(monkeypatch, label):
    from backend.app.ai import value_localize as module
    candidate = _candidate(label, "012-345 6789")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("head", "012- 345", .96, BoundingBox(18, 12, 170, 36), meta, "rapidocr"),
                    OCRToken("tail", "6789", .96, BoundingBox(197, 12, 130, 36), meta, "rapidocr")]

    assert localize_value(FRAME, META, Engine(), candidate) == BoundingBox(100, 40, 155, 18)




def test_narrower_but_taller_noisy_read_cannot_increase_box_area(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Tel", "012-345 6789")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 55)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("value", "012-345 6789", .96, BoundingBox(4, 2, 405, 55),
                             meta, "rapidocr")]

    assert localize_value(FRAME, META, Engine(), candidate) is None




def test_address_canonicalization_preserves_content_and_word_boundaries():
    from backend.app.ai.value_localize import _canonical

    reference = "\u96ea\u5170\u83aa B-12, Jalan Ujian"
    assert _canonical(reference, False) == _canonical("\u96ea \u5170 \u83aa B-12, Jalan Ujian", False)
    assert _canonical("No.27 Lorong Rekaan,Johor 81300", False) == _canonical(
        "No. 27 Lorong Rekaan, Johor 81300", False)
    assert _canonical(reference, False) != _canonical("\u96ea\u5170\u83aaB-12, Jalan Ujian", False)
    assert _canonical(reference, False) != _canonical("\u96ea\u5170\u83aa B12, Jalan Ujian", False)
    assert _canonical(reference, False) != _canonical("\u96ea\u5170\u83aa B-12 Jalan Ujian", False)
    assert _canonical("No. 18 Jalan Contoh", False) != _canonical("No.18JalanContoh", False)
    assert _canonical("012-345 6789", True) != _canonical("012345 6789", True)


def test_colon_gap_cut_is_stable_when_ocr_box_loses_one_pixel():
    from PIL import Image, ImageDraw, ImageFont
    from backend.app.ai.value_localize import _prefix, _ink_column_cut, _quiet_cut

    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 30)
    image = Image.new("RGB", (640, 110), "white")
    draw = ImageDraw.Draw(image)
    label, value = "TelefonPenerima:", "011-24681357"
    draw.text((20, 35), label + " " + value, font=font, fill="black")
    line = draw.textbbox((20, 35), label + " " + value, font=font)
    meta = FrameMeta(0, 640, 110, 0, True, 0)
    token = OCRToken("inline", label + value, .99,
                     BoundingBox(line[0], line[1], line[2]-line[0], line[3]-line[1]), meta, "rapidocr")
    candidate, = group_tokens([token])
    prefix, piece = _prefix(token, candidate)
    frame = np.asarray(image)[:, :, ::-1].copy()
    full_height = line[3] - line[1]
    full_cut = _ink_column_cut(frame, token.box, prefix, piece)
    short_cut = _ink_column_cut(frame, BoundingBox(token.box.x, token.box.y,
                                                    token.box.width, full_height - 1), prefix, piece)
    value_x = round(20 + draw.textlength(label + " ", font=font))
    assert abs(full_cut - short_cut) <= 1
    assert line[0] < full_cut < value_x
    assert _quiet_cut(frame, token.box, full_cut)




def test_only_one_earlier_quiet_reread_recovers_clipped_prefix(monkeypatch):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Address", "No. 14 Jalan Ujian")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)
    monkeypatch.setattr(module, "_earlier_quiet_cut", lambda *_: 90)

    class Engine:
        calls = 0

        def read(self, image, meta):
            self.calls += 1
            if self.calls == 1:
                return [OCRToken("partial", "14 Jalan Ujian", .97, BoundingBox(8, 12, 300, 36),
                                 meta, "rapidocr")]
            return [OCRToken("value", "No. 14 Jalan Ujian", .97, BoundingBox(26, 12, 310, 36),
                             meta, "rapidocr")]

    engine = Engine()
    assert localize_value(FRAME, META, engine, candidate) == BoundingBox(103, 40, 155, 18)
    assert engine.calls == 2


def test_retry_expands_to_a_verified_gap_before_visible_ink_mark():
    from backend.app.ai.value_localize import _earlier_quiet_cut, _quiet_cut

    frame = FRAME.copy()
    frame[40:60, 60:66] = 30
    frame[40:60, 81:91] = 30
    line = BoundingBox(20, 40, 244, 20)
    cut = _earlier_quiet_cut(frame, line, 91)
    assert cut is not None and cut < 81
    assert _quiet_cut(frame, line, cut)




@pytest.mark.parametrize("left,right,rx,accept", [
    ("012-", "-345 6789", 85, True),
    ("012-", "-345 6789", 114, False),
    ("012-3", "345 6789", 85, False),
])
def test_only_overlapping_literal_hyphen_can_be_reconciled(monkeypatch, left, right, rx, accept):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Tel", "012-345 6789")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)

    class Engine:
        def read(self, image, meta):
            return [OCRToken("a", left, .96, BoundingBox(22, 12, 88, 36), meta, "rapidocr"),
                    OCRToken("b", right, .96, BoundingBox(rx, 12, 170, 36), meta, "rapidocr")]

    assert (localize_value(FRAME, META, Engine(), candidate) is not None) is accept


@pytest.mark.parametrize("only_merged", [False, True])
def test_full_original_line_requires_an_independent_value_box(monkeypatch, only_merged):
    from backend.app.ai import value_localize as module
    candidate = _candidate("Address", "No. 14 Jalan Ujian")
    monkeypatch.setattr(module, "_ink_column_cut", lambda *_: 93)
    monkeypatch.setattr(module, "_earlier_quiet_cut", lambda *_: None)

    class Engine:
        calls = 0
        def read(self, image, meta):
            self.calls += 1
            if self.calls == 1:
                return []
            if only_merged:
                return [OCRToken("line", "Address: No. 14 Jalan Ujian", .97,
                                 BoundingBox(11, 12, 488, 36), meta, "rapidocr")]
            return [OCRToken("label", "Address:", .97, BoundingBox(11, 12, 150, 36), meta, "rapidocr"),
                    OCRToken("value", "No. 14 Jalan Ujian", .97,
                             BoundingBox(172, 12, 310, 36), meta, "rapidocr")]

    engine = Engine()
    result = localize_value(FRAME, META, engine, candidate)
    assert engine.calls == 2
    assert result == (None if only_merged else BoundingBox(100, 40, 155, 18))
