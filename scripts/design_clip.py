"""Run a controlled video comparison with the project's CPU OCR and classifier.

Only the generated constant-rate MP4 is accepted. This is a design experiment,
not an upload handler, tracking pipeline or recorded-test metric producer.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.ai import ai_versions, classify
from backend.app.ai.ocr import load_ocr_engine
from backend.app.ai.types import FrameMeta


FPS = 10
SIZE = (960, 240)
# Each fictitious card occupies one second. Expected classes only check results.
CARDS = (
    ("phone", "Tel: 012-345 6789", ["PHONE"]),
    ("address", "Alamat: No. 18 Jalan Contoh", ["ADDRESS"]),
    ("reference", "Ref: 012-345 6789", []),
    ("price", "RM 12.00", []),
)


def generate(path: Path) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, SIZE)
    try:
        if not writer.isOpened():
            raise RuntimeError("MP4 encoder unavailable")
        for _, text, _ in CARDS:
            frame = np.full((SIZE[1], SIZE[0], 3), 255, np.uint8)
            cv2.putText(frame, text, (35, 145), cv2.FONT_HERSHEY_SIMPLEX,
                        1.65, (0, 0, 0), 3, cv2.LINE_AA)
            for _ in range(FPS):
                writer.write(frame)
    finally:
        writer.release()


def compare(path: Path, engine) -> dict:
    video = cv2.VideoCapture(str(path))
    samples = []
    count = 0
    try:
        if not video.isOpened() or abs(video.get(cv2.CAP_PROP_FPS) - FPS) > 0.01:
            raise RuntimeError("Unexpected MP4 frame rate or decoder unavailable")
        while True:
            ok, frame = video.read()
            if not ok:
                break
            index = count
            count += 1
            if count > FPS * len(CARDS) or frame.shape[:2] != SIZE[::-1]:
                raise RuntimeError("Unexpected frame count or dimensions")
            if index % FPS:
                continue
            label, _, expected = CARDS[index // FPS]
            ms = index * 1000 // FPS
            meta = FrameMeta(ms, *SIZE, index, True, ms)
            start = perf_counter()
            tokens = engine.read(frame, meta)
            sample = {"scene": label, "time_ms": ms, "token_count": len(tokens),
                      "ocr_ms": round((perf_counter() - start) * 1000, 1)}
            for token in tokens:
                token.box.validate(*SIZE)
            # Share exactly one token list, including boxes, across both methods.
            for method in ("format_only", "rules"):
                detections = classify(tokens, meta, method)
                for detection in detections:
                    detection.box.validate(*SIZE)
                sample[method] = [d.category for d in detections]
            sample["expected_rules"] = expected
            sample["matches"] = bool(tokens) and sample["rules"] == expected
            samples.append(sample)
    finally:
        video.release()
    if count != FPS * len(CARDS):
        raise RuntimeError("Incomplete MP4 decode")
    return {"scope": "synthetic design demo only", "engine": engine.engine_id,
            "engine_version": engine.model_version, "rules_version": ai_versions()["rules"],
            "frames_decoded": count, "fps": FPS, "size": SIZE, "samples": samples}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=ROOT / "models")
    parser.add_argument("--engine", choices=("rapidocr", "easyocr"), default="rapidocr")
    args = parser.parse_args()
    engine = load_ocr_engine(args.engine, args.models)
    with TemporaryDirectory() as folder:
        clip = Path(folder) / "cards.mp4"
        generate(clip)
        report = compare(clip, engine)
    print(json.dumps(report, indent=2))
    return 0 if all(s["matches"] for s in report["samples"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
