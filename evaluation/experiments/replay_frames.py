"""Replay all P1 methods against the same per-frame OCR readings.

Inputs are consented staged frames from a frozen split, not video training.
Only sanitized geometry, categories, aggregate hashes and timings are written.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from backend.app.ai import ai_versions, scan_frame
from backend.app.ai.ocr import load_ocr_engine
from backend.app.ai.types import BoundingBox, FrameMeta
from evaluation.experiments.recorded_frames import evaluate_recorded_frames
from evaluation.labels.recorded import freeze_recordings, validate_labels

METHODS = ("format_only", "rules", "ml_only", "hybrid")
PARTITIONS = ("recorded_validation", "recorded_final_test")


def _json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(value):
    return sha256(_json_bytes(value)).hexdigest()


class _ReplayOCR:
    def __init__(self, engine, digest):
        self.engine = engine
        self.engine_id = engine.engine_id
        self.model_version = engine.model_version
        self.digest = digest
        self.cache = {}

    def read(self, frame, meta):
        key = (frame.shape, frame.dtype.str, sha256(frame.tobytes()).hexdigest())
        self.called.append(key)
        if key not in self.cache:
            try:
                tokens = tuple(self.engine.read(frame, meta))
            except Exception as exc:
                self.cache[key] = None
                self.digest.update(_json_bytes([key, "failed"]))
                raise RuntimeError("REPLAY_OCR_FAILED") from exc
            self.cache[key] = tokens
            self.digest.update(_json_bytes([key, [
                [token.text, token.confidence, asdict(token.box)] for token in tokens
            ]]))
        tokens = self.cache[key]
        if tokens is None:
            raise RuntimeError("REPLAY_OCR_FAILED")
        return list(tokens)

    def begin(self):
        self.called = []


def replay(manifest, labels, partition, engine, frame_loader, configuration, *, confirmed_hash=None,
           model_dir=None, ablations=None, calibration_scores=None):
    if calibration_scores is not None and partition != "recorded_validation":
        raise ValueError("RECORDED_VALIDATION_ONLY")
    if partition not in PARTITIONS:
        raise ValueError("INVALID_REPLAY_PARTITION")
    if freeze_recordings(manifest["recordings"], manifest["seed"]) != manifest:
        raise ValueError("RECORDED_MANIFEST_NOT_FROZEN")
    validate_labels(labels, manifest)
    selected = sorted((row for row in labels if row["split"] == partition),
                      key=lambda row: (row["clip_id"], row["time_ms"]))
    if not selected:
        raise ValueError("NO_REPLAY_LABELS_FOR_PARTITION")
    config_hash = _digest(configuration)
    if partition == "recorded_final_test" and confirmed_hash != config_hash:
        raise ValueError("FROZEN_FINAL_TEST_CONFIGURATION_REQUIRED")
    recordings = {row["clip_id"]: row for row in manifest["recordings"]}
    scans = {method: [] for method in METHODS}
    checks = {name: [] for name in ("original_spatial", "original_token")} if ablations is not None else {}
    if checks and partition != "recorded_validation":
        raise ValueError("ABLATION_REQUIRES_VALIDATION_PARTITION")
    digest = sha256()
    for frame_index, row in enumerate(selected):
        clip_id, time_ms = row["clip_id"], row["time_ms"]
        digest.update(_json_bytes([clip_id, time_ms]))
        frame = frame_loader(clip_id, time_ms)
        if frame is None:  # No fabricated negative scan for unsupplied frames.
            digest.update(b"missing")
            continue
        clip = recordings[clip_id]
        w, h = clip["width"], clip["height"]
        if frame.dtype != np.uint8 or frame.shape != (h, w, 3):
            raise ValueError("REPLAY_FRAME_DIMENSIONS_MISMATCH")
        meta = FrameMeta(time_ms, w, h, frame_index, True, time_ms)
        cache = _ReplayOCR(engine, digest)
        reference = None
        for method in METHODS:
            cache.begin()
            kwargs = {"model_dir": model_dir}
            frame_scores = []
            if method == "hybrid" and calibration_scores is not None:
                kwargs["score_observer"] = lambda box, scores: frame_scores.append((box, scores))
            result = scan_frame(frame, meta, cache, method, **kwargs)
            if frame_scores and result.metadata.status in {"completed", "low_quality"}:
                calibration_scores.extend(_score_rows(row, frame_scores))
            if result.metadata.fallback_used:
                raise ValueError("REPLAY_CLASSIFIER_UNAVAILABLE")
            if reference is None:
                reference = list(cache.called)
            elif cache.called != reference:
                raise ValueError("PAIRED_METHOD_OCR_INPUT_MISMATCH")
            scans[method].append(_scan_row(clip_id, time_ms, result))
        original_calls = None
        for name, output in checks.items():
            cache.begin()
            result = scan_frame(frame, meta, cache, "hybrid", preprocess=False,
                                spatial=name == "original_spatial", model_dir=model_dir)
            if result.metadata.fallback_used:
                raise ValueError("REPLAY_CLASSIFIER_UNAVAILABLE")
            if original_calls is None:
                original_calls = list(cache.called)
            elif cache.called != original_calls:
                raise ValueError("SPATIAL_ABLATION_OCR_INPUT_MISMATCH")
            output.append(_scan_row(clip_id, time_ms, result))
    if not any(scans.values()):
        raise ValueError("NO_REPLAY_FRAMES_AVAILABLE")
    if checks:
        scores = {
            name: evaluate_recorded_frames(selected, rows, manifest)
            for name, rows in {"adaptive_spatial": scans["hybrid"], **checks}.items()
        }
        ablations.update({"partition": partition, "scans": scores,
                          "comparisons": {"preprocess": ["original_spatial", "adaptive_spatial"],
                                          "spatial": ["original_token", "original_spatial"]},
                          "configuration_hash": config_hash, "split_manifest_hash": manifest["sha256"],
                          "limitations": ["No latency comparison on replayed OCR cache.",
                                          "Evaluation uses frame boxes, not tracks or video exports."]})
    return {method: {"method": method, "partition": partition,
                     "ocr_cache_sha256": digest.hexdigest(),
                     "frozen_configuration_hash": config_hash, "scans": rows}
            for method, rows in scans.items()}


def _score_rows(frame_label, candidate_scores):
    """Keep clear validation matches; non-overlapping candidates are negatives."""
    ground_truth = [(BoundingBox(**row["box"]), row["category"])
                    for row in frame_label["instances"]]
    for index, (box, scores) in enumerate(candidate_scores):
        overlaps = [(box.iou(truth), category) for truth, category in ground_truth]
        matches = [category for iou, category in overlaps if iou >= .5]
        if len(matches) > 1 or (not matches and any(iou > 0 for iou, _ in overlaps)):
            continue
        yield {"sample_id": f"{frame_label['time_ms']}:{index}",
               "clip_id": frame_label["clip_id"], "split": frame_label["split"],
               "label": matches[0] if matches else "NON_SENSITIVE", "scores": scores}


def _scan_row(clip_id, time_ms, result):
    return {"clip_id": clip_id, "time_ms": time_ms, "status": result.metadata.status,
            "detections": [{"category": item.category, "box": asdict(item.box)}
                           for item in result.detections]}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _image_loader(index_path, labels):
    import cv2
    root = index_path.resolve().parent
    allowed = {(row["clip_id"], row["time_ms"]) for row in labels}
    images = {}
    for row in _read(index_path):
        key = row["clip_id"], row["time_ms"]
        relative = Path(row["path"])
        path = (root / relative).resolve()
        if (key not in allowed or key in images or relative.is_absolute()
                or not path.is_relative_to(root) or path.suffix.lower() not in {".png", ".jpg", ".jpeg"}):
            raise ValueError("INVALID_REPLAY_IMAGE_INDEX")
        images[key] = path

    def load(clip, time):
        path = images.get((clip, time))
        if path is None:
            return None
        if not path.is_file():
            raise ValueError("REPLAY_INDEXED_IMAGE_MISSING")
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("REPLAY_IMAGE_TOO_LARGE")
        frame = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if frame is None:
            raise ValueError("REPLAY_IMAGE_DECODING_FAILED")
        return frame

    return load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--models", type=Path, default=Path("models"))
    parser.add_argument("--engine", choices=("easyocr", "rapidocr"), required=True)
    parser.add_argument("--partition", choices=PARTITIONS, default=PARTITIONS[0])
    parser.add_argument("--confirm-final-configuration")
    parser.add_argument("--ablations", action="store_true", help="Compare variants on validation only")
    parser.add_argument("--calibration-scores", action="store_true", help="Export validation-only candidate scores")
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="New directory, preferably under ignored evaluation/private/")
    args = parser.parse_args()
    manifest, labels = _read(args.manifest), _read(args.labels)
    load_frame = _image_loader(args.images, labels)
    engine = load_ocr_engine(args.engine, args.models)
    root = Path(__file__).resolve().parents[2]
    source_root = root / "backend/app/ai"
    sources = [Path(__file__), *sorted(source_root.rglob("*.py")),
               *sorted((source_root / "rules").glob("my_v*.json"))]
    implementation = _digest({
        path.relative_to(root).as_posix():
            sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for path in sources
    })
    conf = {"implementation_sha256": implementation, "protocol": "paired_frame_replay_v1", "ai": ai_versions(),
            "engine": engine.engine_id, "engine_version": engine.model_version,
            "ocr_manifest": _read(args.models / "manifest.json")[args.engine],
            "classifier_manifest_sha256": sha256((args.models / "ml" / "manifest.json").read_bytes()).hexdigest()}
    ablations = {} if args.ablations else None
    scores = [] if args.calibration_scores else None
    bundles = replay(manifest, labels, args.partition, engine, load_frame, conf,
                     confirmed_hash=args.confirm_final_configuration,
                     model_dir=args.models / "ml", ablations=ablations, calibration_scores=scores)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    for method, bundle in bundles.items():
        (args.output_dir / f"{method}.json").write_text(
            json.dumps(bundle, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if ablations is not None:
        (args.output_dir / "ablations.json").write_text(
            json.dumps(ablations, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if scores is not None:
        (args.output_dir / "calibration_scores.json").write_text(
            json.dumps(scores, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"methods": list(bundles), "partition": args.partition,
                      "frozen_configuration_hash": _digest(conf)}))


if __name__ == "__main__":
    main()
