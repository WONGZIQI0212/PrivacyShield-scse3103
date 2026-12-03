"""Raw per-frame CPU OCR measurements for the same recorded-validation frames."""
from __future__ import annotations

from pathlib import Path
from statistics import median
from time import perf_counter
import json
import math

from backend.app.ai.ocr import load_ocr_engine


def quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] * (hi - pos) + ordered[hi] * (pos - lo) if lo != hi else ordered[lo]


def benchmark(frames: list[dict], model_dir: Path, output: Path, repetitions: int = 3) -> dict:
    """Frame entries hold frame_bgr, FrameMeta and a sanitized frame_id.

    Recognition/box accuracy is joined later against adjudicated labels; no
    measured accuracy is fabricated from inference timing alone.
    """
    if repetitions < 3 or not frames:
        raise ValueError("BENCHMARK_NEEDS_FRAMES_AND_THREE_REPETITIONS")
    engines = {}
    startup = {}
    for name in ("easyocr", "rapidocr"):
        start = perf_counter()
        engines[name] = load_ocr_engine(name, model_dir)
        startup[name] = (perf_counter() - start) * 1000
    measurements = []
    for frame in frames:
        for repeat in range(repetitions):
            order = ("easyocr", "rapidocr") if repeat % 2 == 0 else ("rapidocr", "easyocr")
            for name in order:
                start = perf_counter()
                tokens = engines[name].read(frame["frame_bgr"], frame["meta"])
                measurements.append({"frame_id": frame["frame_id"], "repeat": repeat, "engine": name,
                                     "latency_ms": (perf_counter() - start) * 1000, "token_count": len(tokens)})
    summary = {name: {"startup_ms": startup[name],
                      "latency_p50_ms": quantile([m["latency_ms"] for m in measurements if m["engine"] == name], .5),
                      "latency_p95_ms": quantile([m["latency_ms"] for m in measurements if m["engine"] == name], .95)}
               for name in engines}
    result = {"partition": "recorded_validation", "summary": summary, "raw": measurements,
              "limitations": ["Accuracy, box recall and peak RSS require labelled frames and process-memory sampling."]}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
