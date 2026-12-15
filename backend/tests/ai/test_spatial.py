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



def test_dense_shipping_fields_do_not_contaminate_multiline_address():
    frame = FrameMeta(0, 640, 300, 0, True, 0)
    rows = [
        ("Recipient Address: No. 18 Jalan Contoh", 10, 30, 222),
        ("Service Type:", 247, 30, 105),
        ("Express", 356, 30, 75),
        ("Taman", 12, 54, 50),
        ("Contoh", 66, 54, 55),
        ("Routing Code:", 137, 54, 105),
        ("ZZ-DEMO", 246, 54, 65),
        ("81000 Johor", 11, 78, 115),
        ("Payment: Prepaid", 145, 78, 120),
        ("Thank you for shopping", 10, 102, 170),
    ]
    tokens = [OCRToken(str(i), text, .95, BoundingBox(x, y, width, 20), frame, "rapidocr")
              for i, (text, x, y, width) in enumerate(rows)]
    address, = [c for c in group_tokens(tokens) if c.multiline]
    assert address.candidate_text == "No. 18 Jalan Contoh Taman Contoh 81000 Johor"
    assert address.box == BoundingBox(10, 30, 222, 68)
    assert address.context_text.startswith("Recipient Address")
    assert "Routing" not in address.context_text and "Payment" not in address.context_text


def test_same_line_split_phone_excludes_shipping_value():
    frame = FrameMeta(0, 640, 120, 0, True, 0)
    rows = [("Tel:", 10, 40), ("012-345", 54, 78), ("6789", 136, 45),
            ("Hub Code:", 190, 85), ("DEMO", 280, 55)]
    tokens = [OCRToken(str(i), text, .95, BoundingBox(x, 30, width, 20), frame, "rapidocr")
              for i, (text, x, width) in enumerate(rows)]
    candidate, = group_tokens(tokens)
    assert candidate.candidate_text == "012-345 6789"
    assert candidate.box == BoundingBox(54, 30, 127, 20)


def test_one_ocr_box_with_shipping_and_contact_fields_is_not_dropped():
    frame = FrameMeta(0, 640, 120, 0, True, 0)
    token = OCRToken("merged", "Routing Code: TEST | Phone: 012-345 6789",
                     .95, BoundingBox(10, 30, 300, 20), frame, "rapidocr")
    candidate, = group_tokens([token])
    assert [value.box for value in candidate.tokens] == [token.box]
    assert "012-345 6789" in candidate.candidate_text



def test_colonless_address_continues_to_postcode_with_duplicate_ocr():
    from backend.app.ai import classify

    frame = FrameMeta(0, 640, 260, 0, True, 0)
    lines = [
        ("Recipient Address Unit 5", 12, 30, 180, .96),
        ("Jalan Contoh", 14, 54, 105, .95),
        ("Jalan Contoh", 15, 54, 105, .27),
        ("Service Type:", 210, 54, 110, .96),
        ("Taman Simulasi", 15, 78, 120, .95),
        ("81000 Johor", 13, 102, 110, .94),
        ("Thank you", 15, 126, 95, .95),
    ]
    tokens = [OCRToken(str(i), label, score, BoundingBox(x, y, w, 18), frame, "rapidocr")
              for i, (label, x, y, w, score) in enumerate(lines)]
    candidate, = [c for c in group_tokens(tokens) if c.label_relation]
    assert candidate.candidate_text == "Unit 5 Jalan Contoh Taman Simulasi 81000 Johor"
    assert candidate.box == BoundingBox(12, 30, 180, 90)
    assert candidate.confidence == .94
    addresses = [d for d in classify(tokens, frame, "rules") if d.category == "ADDRESS"]
    assert [d.box for d in addresses] == [candidate.box]


def test_unlabelled_public_location_is_not_promoted_to_address():
    from backend.app.ai import classify

    frame = FrameMeta(0, 400, 180, 0, True, 0)
    tokens = [
        OCRToken("a", "Public campus Jalan Contoh", .97, BoundingBox(10, 30, 200, 18), frame, "rapidocr"),
        OCRToken("b", "81000 Johor", .96, BoundingBox(10, 54, 105, 18), frame, "rapidocr"),
    ]
    assert all(d.category != "ADDRESS" for d in classify(tokens, frame, "rules"))



def test_slanted_address_continuation_allows_limited_aabb_overlap():
    from backend.app.ai import classify

    frame = FrameMeta(0, 640, 240, 0, True, 0)
    rows = [
        ("Adress：No. 70 Jalan Contoh", 20, 40, 176, 36),
        ("Taman Simulasi", 22, 67, 90, 28),
        ("81000 Johor", 23, 76, 168, 36),
        ("Taman Luar", 241, 76, 105, 24),
        ("Thank you", 24, 108, 95, 24),
    ]
    tokens = [OCRToken(str(i), text, .95, BoundingBox(x, y, width, height), frame, "rapidocr")
              for i, (text, x, y, width, height) in enumerate(rows)]
    address, = [c for c in group_tokens(tokens) if c.label_relation]
    assert address.multiline
    assert address.candidate_text == "No. 70 Jalan Contoh Taman Simulasi 81000 Johor"
    assert address.box == BoundingBox(20, 40, 176, 72)
    assert [d.box for d in classify(tokens, frame, "rules") if d.category == "ADDRESS"] == [address.box]




def test_ocr_address_typo_needs_a_structured_house_prefix():
    frame = FrameMeta(0, 400, 120, 0, True, 0)
    token = OCRToken("a", "Adress: maintenance status", .9,
                     BoundingBox(12, 30, 180, 18), frame, "rapidocr")
    candidate, = group_tokens([token])
    assert not candidate.label_relation
