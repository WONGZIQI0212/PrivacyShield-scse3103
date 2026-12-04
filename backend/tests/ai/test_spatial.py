from backend.app.ai.spatial import group_tokens
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken


def test_value_box_excludes_label():
    frame = FrameMeta(0, 300, 200, 0, True, 0)
    tokens = [OCRToken("a", "Tel:", .98, BoundingBox(20, 40, 38, 18), frame, "easyocr"),
              OCRToken("b", "012-345 6789", .95, BoundingBox(70, 40, 120, 18), frame, "easyocr")]
    candidates = group_tokens(tokens)
    assert candidates[0].box == BoundingBox(70, 40, 120, 18)
    assert candidates[0].label_relation


def test_line_token_fallback():
    frame = FrameMeta(0, 300, 200, 0, True, 0)
    token = OCRToken("a", "Tel: 012-345 6789", .9, BoundingBox(20, 40, 180, 18), frame, "rapidocr")
    assert group_tokens([token])[0].candidate_text == "012-345 6789"


def test_next_line_label_does_not_duplicate_value():
    frame = FrameMeta(0, 300, 200, 0, True, 0)
    tokens = [OCRToken("a", "Telefon:", .9, BoundingBox(20, 20, 80, 18), frame, "easyocr"),
              OCRToken("b", "012-345 6789", .9, BoundingBox(20, 45, 120, 18), frame, "easyocr")]
    assert len(group_tokens(tokens)) == 1


def test_overlapping_label_and_value_have_nonnegative_distance():
    frame = FrameMeta(0, 300, 200, 0, True, 0)
    tokens = [OCRToken("a", "Tel:", .9, BoundingBox(20, 40, 60, 18), frame, "easyocr"),
              OCRToken("b", "012-345 6789", .9, BoundingBox(75, 40, 120, 18), frame, "easyocr")]
    assert group_tokens(tokens)[0].distance_normalized == 0
