from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .base import OCRModelError, OCREngine


@lru_cache(maxsize=4)
def load_ocr_engine(engine_id: str, model_dir: Path, cpu_only: bool = True) -> OCREngine:
    if not cpu_only:
        raise ValueError("CPU_ONLY_REQUIRED")
    if engine_id == "easyocr":
        from .easy import EasyOCREngine
        return EasyOCREngine(model_dir)
    if engine_id == "rapidocr":
        from .rapid import RapidOCREngine
        return RapidOCREngine(model_dir)
    raise ValueError("UNKNOWN_OCR_ENGINE")
