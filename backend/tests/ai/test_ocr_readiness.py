import hashlib
import json

import pytest

from backend.app.ai.ocr import base
from backend.app.ai.preprocess import CoordinateTransform
from backend.app.ai.types import FrameMeta


def test_cache_rejects_unverified_rapidocr_component(tmp_path):
    model = tmp_path / "sample.onnx"
    model.write_bytes(b"test bytes, not a model")
    record = {"version": "pinned", "det": model.name, "cls": "missing.onnx", "rec": "other.onnx",
              "files": {model.name: hashlib.sha256(model.read_bytes()).hexdigest()}}
    (tmp_path / "manifest.json").write_text(json.dumps({"rapidocr": record}), encoding="utf-8")
    with pytest.raises(base.OCRModelError, match="MODEL_MANIFEST_INVALID"):
        base.verify_manifest(tmp_path, "rapidocr")


def test_cache_verifies_checksum_of_each_file(tmp_path):
    model = tmp_path / "sample.pth"
    model.write_bytes(b"test bytes, not a model")
    record = {"version": "pinned", "files": {model.name: "0" * 64}}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"easyocr": record}), encoding="utf-8")
    with pytest.raises(base.OCRModelError, match="MODEL_CHECKSUM_MISMATCH"):
        base.verify_manifest(tmp_path, "easyocr")
    record["files"][model.name] = hashlib.sha256(model.read_bytes()).hexdigest()
    path.write_text(json.dumps({"easyocr": record}), encoding="utf-8")
    assert base.verify_manifest(tmp_path, "easyocr") == record


def test_package_version_must_match_cache(monkeypatch):
    monkeypatch.setattr(base.importlib.metadata, "version", lambda _: "1.2.3")
    base.require_package_version("test", "1.2.3")
    with pytest.raises(base.OCRModelError, match="OCR_PACKAGE_VERSION_MISMATCH"):
        base.require_package_version("test", "0.1.0")


def test_nonfinite_ocr_output_is_not_accepted_as_a_valid_read():
    meta = FrameMeta(0, 80, 80, 0, True, 0)
    quad = [[0, 0], [20, 0], [20, 10], [0, 10]]
    with pytest.raises(base.OCRModelError, match="INVALID_OCR_RESULT"):
        base.decode_results([(quad, "text", float("nan"))], meta, "rapidocr", CoordinateTransform(1, 1))
