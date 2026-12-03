from __future__ import annotations

from pathlib import Path
from typing import Protocol
import hashlib
import json
import numpy as np

from ..types import BoundingBox, FrameMeta, OCRToken, new_id
from ..preprocess import CoordinateTransform, validate_frame


class OCRModelError(RuntimeError):
    pass


class OCREngine(Protocol):
    engine_id: str
    model_version: str

    def read(self, frame_bgr: np.ndarray, meta: FrameMeta, roi: BoundingBox | None = None) -> list[OCRToken]: ...


def verify_manifest(model_dir: Path, engine: str) -> dict:
    path = model_dir / "manifest.json"
    if not path.is_file():
        raise OCRModelError("MODEL_MANIFEST_MISSING")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        record = manifest[engine]
        for name, expected in record["files"].items():
            if Path(name).name != name:
                raise ValueError("unsafe filename")
            model = model_dir / name
            if not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest() != expected:
                raise OCRModelError("MODEL_CHECKSUM_MISMATCH")
        return record
    except OCRModelError:
        raise
    except (ValueError, KeyError, OSError) as exc:
        raise OCRModelError("MODEL_MANIFEST_INVALID") from exc


def decode_results(raw: list, meta: FrameMeta, engine_id: str,
                   transform: CoordinateTransform) -> list[OCRToken]:
    tokens = []
    for quad, text, score in raw:
        if not isinstance(text, str) or not text.strip():
            continue
        xs, ys = [float(p[0]) for p in quad], [float(p[1]) for p in quad]
        box = BoundingBox(max(0, int(min(xs))), max(0, int(min(ys))),
                          max(1, int(max(xs) - min(xs) + 1)), max(1, int(max(ys) - min(ys) + 1)))
        box = transform.to_source(box, meta.width, meta.height)
        tokens.append(OCRToken(new_id(), text, max(0., min(1., float(score))), box, meta, engine_id))
    return tokens
