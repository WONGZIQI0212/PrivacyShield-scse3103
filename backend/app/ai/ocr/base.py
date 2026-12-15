from __future__ import annotations

from pathlib import Path
from typing import Protocol
import hashlib
import importlib.metadata
import json
import math
import numpy as np

from ..types import BoundingBox, FrameMeta, OCRToken, new_id
from ..preprocess import CoordinateTransform


class OCRModelError(RuntimeError):
    pass


class OCREngine(Protocol):
    engine_id: str
    model_version: str

    def read(self, frame_bgr: np.ndarray, meta: FrameMeta, roi: BoundingBox | None = None) -> list[OCRToken]: ...


def require_package_version(package: str, expected: str) -> None:
    try:
        current = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError as exc:
        raise OCRModelError("OCR_PACKAGE_MISSING") from exc
    if current != expected:
        raise OCRModelError("OCR_PACKAGE_VERSION_MISMATCH")


def verify_manifest(model_dir: Path, engine: str) -> dict:
    path = model_dir / "manifest.json"
    if not path.is_file():
        raise OCRModelError("MODEL_MANIFEST_MISSING")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        record = manifest[engine]
        files = record["files"]
        if not isinstance(record["version"], str) or not record["version"].strip():
            raise ValueError("missing version")
        if not isinstance(files, dict) or not files:
            raise ValueError("missing model checksums")
        if engine == "rapidocr":
            names = [record[key] for key in ("det", "cls", "rec")]
            if any(not isinstance(name, str) or name not in files for name in names) or len(set(names)) != 3:
                raise ValueError("unchecked or duplicate component")
        for name, expected in files.items():
            if (Path(name).name != name or name in {".", ".."} or
                    any(c in name for c in ("/", "\\", ":"))):
                raise ValueError("invalid model filename")
            if (not isinstance(expected, str) or len(expected) != 64 or
                    any(ch not in "0123456789abcdef" for ch in expected)):
                raise ValueError("invalid checksum")
            model = model_dir / name
            if not model.resolve().is_relative_to(model_dir.resolve()) or not model.is_file():
                raise OCRModelError("MODEL_CHECKSUM_MISMATCH")
            with model.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise OCRModelError("MODEL_CHECKSUM_MISMATCH")
        return record
    except OCRModelError:
        raise
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise OCRModelError("MODEL_MANIFEST_INVALID") from exc


def decode_results(raw: list, meta: FrameMeta, engine_id: str,
                   transform: CoordinateTransform) -> list[OCRToken]:
    tokens = []
    for quad, text, score in raw:
        if not isinstance(text, str) or not text.strip():
            continue
        if len(quad) != 4 or any(len(point) != 2 for point in quad):
            raise OCRModelError("INVALID_OCR_RESULT")
        xs, ys = [float(p[0]) for p in quad], [float(p[1]) for p in quad]
        score = float(score)
        if not all(math.isfinite(value) for value in [*xs, *ys, score]):
            raise OCRModelError("INVALID_OCR_RESULT")
        x, y = math.floor(min(xs)), math.floor(min(ys))
        right, bottom = math.ceil(max(xs) + 1), math.ceil(max(ys) + 1)
        box = BoundingBox(x, y, right - x, bottom - y)
        box = transform.to_source(box, meta.width, meta.height)
        tokens.append(OCRToken(new_id(), text, max(0., min(1., score)), box, meta, engine_id))
    return tokens
