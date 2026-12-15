"""Exercise the P1 runtime policy with controlled OCR and real geometry/fusion."""
import numpy as np

from backend.app.ai import fusion, scan_frame
from backend.app.ai.ocr.base import OCRModelError
from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken


META = FrameMeta(0, 320, 176, 0, True, 0)
FRAME = np.zeros((176, 320, 3), dtype=np.uint8)
FIRST = BoundingBox(24, 25, 135, 18)
SECOND = BoundingBox(25, 46, 116, 19)


class FakeEngine:
    engine_id = "rapidocr"


def token(key, text, box, score=.92):
    return OCRToken(key, text, score, box, META, "rapidocr")


def install(monkeypatch, initial, crop, *, raises=False):
    calls = []
    monkeypatch.setattr(fusion, "choose_variants", lambda _: ["original"])

    def read(tokens, frame, meta, engine, mode, roi):
        calls.append((mode, roi))
        if roi and raises:
            raise OCRModelError("RAPIDOCR_INFERENCE_FAILED")
        tokens.extend(crop if roi else initial)

    monkeypatch.setattr(fusion, "_read_variant", read)
    return calls


def test_partial_address_reread_extends_existing_box_without_shipping_noise(monkeypatch):
    calls = install(monkeypatch, [token("seed", "Alamat: No. 21 Jalan Contoh", FIRST)], [
        token("postcode", "43000Kajang, Selangor", SECOND),
        token("unrelated", "Invoice 43999", BoundingBox(158, 46, 75, 19)),
        token("price", "RM 42000", BoundingBox(25, 67, 55, 12)),
    ])
    result = scan_frame(FRAME, META, FakeEngine(), "rules")
    assert len(calls) == 2 and calls[1][0] == "roi_upscale"
    detection, = result.detections
    assert detection.category == "ADDRESS"
    assert detection.box == FIRST.union(SECOND)
    evidence, = result.private_association_hints
    assert evidence.token_boxes == [FIRST, SECOND]
    assert evidence.normalized_text == "no. 21 jalan contoh"  # not the optional crop's recognition


def test_complete_address_and_unlabelled_public_location_do_not_trigger_crop(monkeypatch):
    calls = install(monkeypatch, [
        token("seed", "Address: No. 21 Jalan Contoh", FIRST),
        token("postcode", "43000 Kajang Selangor", SECOND),
        token("public", "Public campus 81000 Johor", BoundingBox(25, 115, 170, 18)),
    ], [])
    result = scan_frame(FRAME, META, FakeEngine(), "rules")
    assert calls == [("original", None)]
    assert [d.box for d in result.detections if d.category == "ADDRESS"] == [FIRST.union(SECOND)]


def test_optional_reread_failure_preserves_completed_full_frame(monkeypatch):
    calls = install(monkeypatch, [token("seed", "Address: Unit 12 Jalan Contoh", FIRST)], [], raises=True)
    result = scan_frame(FRAME, META, FakeEngine(), "rules")
    assert len(calls) == 2
    assert result.metadata.status == "completed"
    assert result.metadata.warnings == ["ADDRESS_ROI_RETRY_FAILED"]
    assert [d.box for d in result.detections] == [FIRST]


def test_tighter_or_unrelated_reread_cannot_shrink_an_existing_box(monkeypatch):
    initial = [token("seed", "Address: Unit 12 Jalan Contoh", FIRST)]
    calls = install(monkeypatch, initial, [
        token("narrow", "Address: Unit 12 Jalan Contoh", BoundingBox(30, 26, 100, 14), .98),
        token("other", "Public campus", BoundingBox(25, 47, 95, 16)),
    ])
    result = scan_frame(FRAME, META, FakeEngine(), "rules")
    assert len(calls) == 2
    assert [d.box for d in result.detections] == [FIRST]
