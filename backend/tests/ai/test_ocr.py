import pytest

from backend.app.ai.ocr.base import OCRModelError, decode_results, verify_manifest
from backend.app.ai.preprocess import CoordinateTransform
from backend.app.ai.types import BoundingBox, FrameMeta


def test_quadrilateral_maps_to_oriented_source_pixels():
    meta = FrameMeta(5, 200, 100, 1, True, 5)
    raw = [([[0, 0], [20, 0], [20, 10], [0, 10]], "012-345 6789", .9)]
    tokens = decode_results(raw, meta, "rapidocr", CoordinateTransform(2, 2, 30, 20))
    assert tokens[0].box == BoundingBox(30, 20, 11, 6)
    assert tokens[0].frame == meta


def test_no_text_and_missing_cache(tmp_path):
    meta = FrameMeta(0, 100, 100, 0, True, 0)
    assert decode_results([], meta, "easyocr", CoordinateTransform(1, 1)) == []
    with pytest.raises(OCRModelError, match="MODEL_MANIFEST_MISSING"):
        verify_manifest(tmp_path, "easyocr")
