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


def test_address_starts_inside_label_box_and_continues_on_same_line():
    from backend.app.ai import classify

    frame = FrameMeta(0, 600, 200, 0, True, 0)
    tokens = [
        OCRToken("a", "Alamat: No.", .98, BoundingBox(10, 40, 130, 24), frame, "rapidocr"),
        OCRToken("b", "18 Jalan", .96, BoundingBox(136, 40, 100, 24), frame, "rapidocr"),
        OCRToken("c", "Contoh", .97, BoundingBox(240, 40, 90, 24), frame, "rapidocr"),
    ]
    candidate, = group_tokens(tokens)
    assert candidate.candidate_text == "No. 18 Jalan Contoh"
    assert candidate.confidence == .96
    detection, = classify(tokens, frame, "rules")
    assert detection.category == "ADDRESS"
    assert detection.box == BoundingBox(10, 40, 320, 24)


def test_inline_value_stops_before_another_field_or_distant_column():
    frame = FrameMeta(0, 800, 200, 0, True, 0)
    tokens = [
        OCRToken("a", "Tel: 012-345 6789", .95, BoundingBox(10, 40, 200, 20), frame, "rapidocr"),
        OCRToken("b", "Ref: 42", .95, BoundingBox(220, 40, 80, 20), frame, "rapidocr"),
        OCRToken("c", "unrelated", .95, BoundingBox(600, 40, 100, 20), frame, "rapidocr"),
    ]
    assert [c.box for c in group_tokens(tokens)] == [t.box for t in tokens[:2]]


def test_colonless_and_no_tel_labels_are_preserved():
    frame = FrameMeta(0, 600, 200, 0, True, 0)
    for text in ("Tel 012-345 6789", "Tel. 012-345 6789", "No. Tel: 012-345 6789"):
        token = OCRToken("a", text, .9, BoundingBox(20, 40, 180, 18), frame, "rapidocr")
        candidates = group_tokens([token])
        assert len(candidates) == 1
        assert candidates[0].candidate_text == "012-345 6789"
        assert candidates[0].label_relation


def test_multiline_address_without_dot_merges():
    frame = FrameMeta(0, 600, 200, 0, True, 0)
    tokens = [
        OCRToken("a", "No 18", .9, BoundingBox(20, 40, 70, 20), frame, "rapidocr"),
        OCRToken("b", "Jalan Contoh 80000", .9, BoundingBox(20, 66, 190, 20), frame, "rapidocr"),
    ]
    candidates = group_tokens(tokens)
    assert len(candidates) == 1
    assert candidates[0].candidate_text == "No 18 Jalan Contoh 80000"
    assert candidates[0].multiline
