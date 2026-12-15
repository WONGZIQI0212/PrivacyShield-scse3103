"""Compare both CPU OCR backends on the same labelled frames; never export text."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter
import unicodedata

from backend.app.ai import classify
from backend.app.ai.ocr import load_ocr_engine
from backend.app.ai.types import BoundingBox, FrameMeta
from evaluation.labels.recorded import freeze_recordings
from .metrics import aggregate, match_frame

ENGINES = ("easyocr", "rapidocr")
PARTITIONS = {"recorded_validation", "synthetic_smoke"}


def quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] * (hi - pos) + ordered[hi] * (pos - lo) if lo != hi else ordered[lo]


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _edit_distance(left: str, right: str) -> int:
    row = list(range(len(right) + 1))
    for i, char in enumerate(left, 1):
        new = [i]
        for j, other in enumerate(right, 1):
            new.append(min(new[-1] + 1, row[j] + 1, row[j - 1] + (char != other)))
        row = new
    return row[-1]


def _ocr_metrics(expected: list[dict], tokens: list) -> dict:
    pairs = sorted(
        (-box.iou(token.box), i, j)
        for i, item in enumerate(expected)
        for box in [BoundingBox(**item["box"])]
        for j, token in enumerate(tokens)
        if box.iou(token.box) >= .5
    )
    matched = {}
    used = set()
    for neg_iou, i, j in pairs:
        if i not in matched and j not in used:
            matched[i] = (j, -neg_iou)
            used.add(j)
    edit = 0
    exact = 0
    for i, item in enumerate(expected):
        reference = _normalize(item["text"])
        recognized = _normalize(tokens[matched[i][0]].text) if i in matched else ""
        edit += _edit_distance(reference, recognized)
        exact += i in matched and reference == recognized
    return {"reference_boxes": len(expected), "matched_boxes": len(matched),
            "iou_sum": sum(iou for _, iou in matched.values()),
            "exact_segments": exact, "character_edits": edit,
            "reference_characters": sum(len(_normalize(item["text"])) for item in expected)}


def _select(summary: dict, partition: str, target: float) -> dict:
    eligible = [name for name in ENGINES if summary[name]["rules_detection"]["recall"] is not None]
    if partition != "recorded_validation" or not eligible:
        return {"engine": None, "fallback": None, "target_met": None,
                "reason": "Selection requires sensitive labels on recorded validation."}

    def rank(name):
        result = summary[name]
        recall = result["rules_detection"]["recall"]
        return (recall < target, max(target - recall, 0), result["latency_p95_ms"],
                result["model_bytes"] if result["model_bytes"] is not None else math.inf, name)

    selected = min(eligible, key=rank)
    return {"engine": selected, "fallback": next(name for name in ENGINES if name != selected),
            "target_met": summary[selected]["rules_detection"]["recall"] >= target,
            "reason": "Meet or approach rules recall target, then minimize warm p95 and model bytes."}


def _model_sizes(model_dir: Path) -> dict:
    manifest = model_dir / "manifest.json"
    if not manifest.is_file():
        return {}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    result = {}
    for engine in ENGINES:
        names = data.get(engine, {}).get("files", {})
        if names and all(Path(name).name == name and (model_dir / name).is_file() for name in names):
            result[engine] = sum((model_dir / name).stat().st_size for name in names)
    return result


def _process_peak_rss_bytes() -> int | None:
    try:
        if platform.system() != "Windows":
            import resource
            value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return int(value) * (1 if platform.system() == "Darwin" else 1024)
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage"
                )
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_handle = ctypes.windll.kernel32.GetCurrentProcess
        get_handle.restype = wintypes.HANDLE
        if get_memory(get_handle(), ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize)
    except (ImportError, AttributeError, OSError):
        pass
    return None


def _recorded_clips(partition: str, manifest: dict | None) -> dict:
    if partition != "recorded_validation":
        if manifest is not None:
            raise ValueError("RECORDED_MANIFEST_ONLY_FOR_RECORDED_VALIDATION")
        return {}
    if manifest is None:
        raise ValueError("RECORDED_VALIDATION_REQUIRES_FROZEN_MANIFEST")
    canonical = freeze_recordings(manifest["recordings"], manifest["seed"])
    if manifest != canonical:
        raise ValueError("INVALID_FROZEN_RECORDING_MANIFEST")
    return {entry["clip_id"]: entry for entry in canonical["recordings"]
            if entry["split"] == "recorded_validation"}


def _validate_recorded_frame(clip_id, meta: FrameMeta, clips: dict, seen: set) -> None:
    if clip_id not in clips:
        raise ValueError("FRAME_NOT_IN_RECORDED_VALIDATION")
    clip = clips[clip_id]
    if type(meta.time_ms) is not int or not (0 <= meta.time_ms < clip["duration_ms"]):
        raise ValueError("FRAME_TIME_OUTSIDE_FROZEN_CLIP")
    if (meta.width, meta.height) != (clip["width"], clip["height"]):
        raise ValueError("FRAME_DIMENSIONS_DIFFER_FROM_FROZEN_CLIP")
    identity = (clip_id, meta.time_ms)
    if identity in seen:
        raise ValueError("DUPLICATE_RECORDED_FRAME")
    seen.add(identity)


def _configuration_hash(model_dir: Path, repetitions: int, recall_target: float, version: dict) -> str:
    model_manifest = model_dir / "manifest.json"
    assets = json.loads(model_manifest.read_text(encoding="utf-8")) if model_manifest.is_file() else {}
    payload = {"benchmark_protocol": "paired_cpu_ocr_v1", "repetitions": repetitions,
               "recall_target": recall_target, "ocr_box_iou": .5, "ocr_methods": ENGINES,
               "cpu_only": True, "classification_method": "rules",
               "ocr_versions": version, "model_manifest": assets}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def benchmark(frames: list[dict], model_dir: Path, output: Path | None = None,
              repetitions: int = 3, partition: str = "recorded_validation",
              recall_target: float = .85, recorded_manifest: dict | None = None) -> dict:
    """Frame entries contain BGR array, FrameMeta, id, OCR references and sensitive boxes."""
    if repetitions < 3 or not frames:
        raise ValueError("BENCHMARK_NEEDS_FRAMES_AND_THREE_REPETITIONS")
    if partition not in PARTITIONS or not 0 <= recall_target <= 1:
        raise ValueError("INVALID_BENCHMARK_PARTITION_OR_TARGET")
    if any("ocr_labels" not in frame or "instances" not in frame for frame in frames):
        raise ValueError("BENCHMARK_NEEDS_EXPLICIT_LABELS")
    if len({frame["frame_id"] for frame in frames}) != len(frames):
        raise ValueError("DUPLICATE_FRAME_ID")
    clips = _recorded_clips(partition, recorded_manifest)
    if partition == "recorded_validation":
        seen = set()
        for frame in frames:
            _validate_recorded_frame(frame.get("clip_id"), frame["meta"], clips, seen)
            if frame["frame_bgr"].shape[:2] != (frame["meta"].height, frame["meta"].width):
                raise ValueError("FRAME_PIXELS_DIFFER_FROM_FRAME_METADATA")
    engines = {}
    startup = {}
    raw = []
    outcomes = {name: [] for name in ENGINES}
    # Rerunning in a long-lived worker must not count a factory cache hit as startup.
    cache_clear = getattr(load_ocr_engine, "cache_clear", None)
    if cache_clear:
        cache_clear()
    for name in ENGINES:
        start = perf_counter()
        engines[name] = load_ocr_engine(name, model_dir)
        startup[name] = (perf_counter() - start) * 1000
        engines[name].read(frames[0]["frame_bgr"], frames[0]["meta"])
    for i, frame in enumerate(frames):
        for repeat in range(repetitions):
            order = ENGINES if (repeat + i) % 2 == 0 else ENGINES[::-1]
            for name in order:
                start = perf_counter()
                tokens = engines[name].read(frame["frame_bgr"], frame["meta"])
                elapsed = (perf_counter() - start) * 1000
                row = {"frame_id": frame["frame_id"], "repeat": repeat, "engine": name,
                       "latency_ms": elapsed, "token_count": len(tokens)}
                # Compute accuracy only on the first measured read, not repeated pseudo-samples.
                if repeat == 0:
                    row["ocr_metrics"] = _ocr_metrics(frame["ocr_labels"], tokens)
                    detections = classify(tokens, frame["meta"], "rules")
                    row["rules_detection"] = match_frame(
                        frame["instances"], [{"category": d.category, "box": asdict(d.box)} for d in detections]
                    )
                    outcomes[name].append(row)
                raw.append(row)

    sizes = _model_sizes(model_dir)
    summary = {}
    for name in ENGINES:
        times = [row["latency_ms"] for row in raw if row["engine"] == name]
        keys = ("reference_boxes", "matched_boxes", "iou_sum", "exact_segments",
                "character_edits", "reference_characters")
        a = {key: sum(row["ocr_metrics"][key] for row in outcomes[name]) for key in keys}
        summary[name] = {
            "startup_ms": startup[name], "latency_p50_ms": quantile(times, .50),
            "latency_p95_ms": quantile(times, .95), "model_bytes": sizes.get(name),
            "model_version": getattr(engines[name], "model_version", None),
            "peak_memory_mb": None,
            "ocr_metrics": {**a,
                            "box_recall": a["matched_boxes"] / a["reference_boxes"] if a["reference_boxes"] else None,
                            "mean_matched_iou": a["iou_sum"] / a["matched_boxes"] if a["matched_boxes"] else None,
                            "normalized_edit_distance": a["character_edits"] / a["reference_characters"] if a["reference_characters"] else None,
                            "exact_segment_accuracy": a["exact_segments"] / a["reference_boxes"] if a["reference_boxes"] else None},
            "rules_detection": aggregate([row["rules_detection"] for row in outcomes[name]]),
        }
    config_hash = _configuration_hash(model_dir, repetitions, recall_target,
                                      {name: summary[name]["model_version"] for name in ENGINES})
    result = {"partition": partition, "scope": partition, "frames": len(frames), "repetitions": repetitions,
              "split_manifest_hash": recorded_manifest["sha256"] if recorded_manifest is not None else None,
              "frozen_configuration_hash": config_hash,
              "recall_target": recall_target, "summary": summary, "raw": raw,
              "selection": _select(summary, partition, recall_target),
              "process_peak_rss_bytes": _process_peak_rss_bytes(),
              "platform": platform.platform(),
              "limitations": ["Peak RSS is the shared process high-water mark, not per-engine memory.",
                              "Segment matching uses source-box IoU >= .5; split/merged tokens may not match.",
                              "Startup measures factory loading, not standalone process launch."]}
    if output is not None:
        _write_report(result, output)
    return result


def _write_report(result: dict, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)


def _isolated_memory(manifest: Path, model_dir: Path, repetitions: int,
                      recorded_manifest: Path | None) -> dict:
    measurements = {}
    for engine in ENGINES:
        argv = [sys.executable, "-B", "-m", "evaluation.experiments.ocr_benchmark",
                "--manifest", str(manifest.resolve()), "--models", str(model_dir.resolve()),
                "--repetitions", str(repetitions), "--memory-worker", engine]
        if recorded_manifest is not None:
            argv.extend(["--recorded-manifest", str(recorded_manifest.resolve())])
        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=1800, check=True)
            message = json.loads(result.stdout.strip().splitlines()[-1])
            size = message["peak_memory_bytes"]
            if message["engine"] != engine or (size is not None and (type(size) is not int or size <= 0)):
                raise ValueError("INVALID_WORKER_REPORT")
        except (subprocess.SubprocessError, OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"ISOLATED_MEMORY_WORKER_FAILED_{engine}") from exc
        measurements[engine] = size / (1024 ** 2) if size is not None else None
    return measurements


def _run_memory_worker(engine_id: str, frames: list[dict], models: Path, repetitions: int) -> None:
    if repetitions < 3 or not frames:
        raise ValueError("BENCHMARK_NEEDS_FRAMES_AND_THREE_REPETITIONS")
    engine = load_ocr_engine(engine_id, models)
    engine.read(frames[0]["frame_bgr"], frames[0]["meta"])
    for frame in frames:
        for _ in range(repetitions):
            engine.read(frame["frame_bgr"], frame["meta"])
    print(json.dumps({"engine": engine_id, "peak_memory_bytes": _process_peak_rss_bytes()}))


def _read_input(path: Path, recorded_manifest: dict | None = None) -> tuple[str, list[dict]]:
    import cv2

    data = json.loads(path.read_text(encoding="utf-8"))
    partition = data["partition"]
    if partition not in PARTITIONS:
        raise ValueError("BENCHMARK_REFUSES_FINAL_TEST_OR_UNKNOWN_PARTITION")
    clips = _recorded_clips(partition, recorded_manifest)
    seen = set()
    root = path.parent.resolve()
    frames = []
    for i, frame in enumerate(data["frames"]):
        image_path = (root / frame["image"]).resolve()
        if not image_path.is_relative_to(root):
            raise ValueError("IMAGE_MUST_BE_WITHIN_MANIFEST_DIRECTORY")
        image = cv2.imread(str(image_path), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if image is None:
            raise ValueError(f"UNREADABLE_BENCHMARK_IMAGE_{i}")
        height, width = image.shape[:2]
        time_ms = frame["time_ms"]
        if type(time_ms) is not int or time_ms < 0:
            raise ValueError("INVALID_FRAME_TIME")
        meta = FrameMeta(time_ms, width, height, i, True, time_ms)
        if partition == "recorded_validation":
            _validate_recorded_frame(frame.get("clip_id"), meta, clips, seen)
        for item in frame["ocr_labels"] + frame["instances"]:
            BoundingBox(**item["box"]).validate(width, height)
        if any(not _normalize(item["text"]) for item in frame["ocr_labels"]):
            raise ValueError("EMPTY_EXPECTED_OCR_TEXT")
        if any(item["category"] not in {"PHONE", "ADDRESS"} for item in frame["instances"]):
            raise ValueError("INVALID_SENSITIVE_CATEGORY")
        frames.append({"frame_id": f"frame-{i + 1:05}", "frame_bgr": image, "meta": meta,
                       "ocr_labels": frame["ocr_labels"], "instances": frame["instances"],
                       "clip_id": frame.get("clip_id")})
    return partition, frames


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--recorded-manifest", type=Path)
    parser.add_argument("--models", type=Path, default=Path("models"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--isolated-memory", action="store_true",
                        help="Measure each engine in a fresh process; repeats OCR independently.")
    parser.add_argument("--memory-worker", choices=ENGINES, help=argparse.SUPPRESS)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--recall-target", type=float, default=.85)
    args = parser.parse_args()
    if args.memory_worker and (args.output or args.isolated_memory):
        parser.error("Internal memory worker cannot request another worker or an output file.")
    if not args.memory_worker and args.output is None:
        parser.error("--output is required.")
    try:
        frozen = json.loads(args.recorded_manifest.read_text(encoding="utf-8")) if args.recorded_manifest else None
        partition, frames = _read_input(args.manifest, frozen)
        if args.memory_worker:
            _run_memory_worker(args.memory_worker, frames, args.models, args.repetitions)
            return 0
        if args.output.exists():
            raise FileExistsError("BENCHMARK_OUTPUT_ALREADY_EXISTS")
        result = benchmark(frames, args.models, None, args.repetitions, partition, args.recall_target, frozen)
        if args.isolated_memory:
            memory = _isolated_memory(args.manifest, args.models, args.repetitions, args.recorded_manifest)
            for engine, peak_mb in memory.items():
                result["summary"][engine]["peak_memory_mb"] = peak_mb
            result["limitations"].append("Isolated per-engine peak RSS is measured in MiB and includes the interpreter and decoded frames; it is not model-only memory.")
        _write_report(result, args.output)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"OCR benchmark failed: {exc}\n")
    print(json.dumps({"partition": result["partition"], "frames": result["frames"],
                      "selection": result["selection"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
