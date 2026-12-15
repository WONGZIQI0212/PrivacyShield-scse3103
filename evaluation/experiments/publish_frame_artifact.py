"""Build a contract-v3 artifact only from frozen recorded labels and measured scans."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform

from backend.app.ai import ai_versions
from evaluation.experiments.ocr_benchmark import quantile
from evaluation.experiments.recorded_frames import evaluate_recorded_frames
from evaluation.labels.recorded import freeze_recordings, validate_labels


def _machine() -> dict:
    if os.name == "nt":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                        ("total", ctypes.c_ulonglong), ("available", ctypes.c_ulonglong),
                        ("total_page", ctypes.c_ulonglong), ("available_page", ctypes.c_ulonglong),
                        ("total_virtual", ctypes.c_ulonglong), ("available_virtual", ctypes.c_ulonglong),
                        ("available_extended", ctypes.c_ulonglong)]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("MEMORY_QUERY_FAILED")
        ram_gb = status.total / 1024**3
    else:
        ram_gb = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024**3
    return {"cpu": platform.processor() or platform.machine(), "ram_gb": round(ram_gb, 2),
            "os": platform.platform(), "gpu_used": False}


def build_artifact(manifest: dict, labels: list[dict], bundles: list[dict], synthetic_counts: dict) -> dict:
    if freeze_recordings(manifest["recordings"], manifest["seed"]) != manifest:
        raise ValueError("RECORDED_MANIFEST_NOT_FROZEN")
    validate_labels(labels, manifest)
    if not bundles:
        raise ValueError("NO_MEASURED_BUNDLES")
    partitions = {row["split"] for row in labels}
    if len(partitions) != 1:
        raise ValueError("MIXED_EVALUATION_PARTITIONS")
    partition = partitions.pop()
    if partition not in {"recorded_validation", "recorded_final_test"}:
        raise ValueError("INVALID_RECORDED_PARTITION")
    cache_hashes = {bundle["ocr_cache_sha256"] for bundle in bundles}
    configuration_hashes = {bundle["frozen_configuration_hash"] for bundle in bundles}
    methods = [bundle["method"] for bundle in bundles]
    method_set = set(methods)
    if method_set == {"format_only", "rules"}:
        experiment_id = "baseline_format_rules"
    elif method_set == {"ml_only", "hybrid"}:
        experiment_id = "ml_hybrid"
    else:
        raise ValueError("UNSUPPORTED_EXPERIMENT_METHOD_SET")
    if (len(cache_hashes) != 1 or len(configuration_hashes) != 1 or
            len(set(methods)) != len(methods) or
            any(len(h) != 64 or any(ch not in "0123456789abcdef" for ch in h.lower())
                for h in cache_hashes | configuration_hashes)):
        raise ValueError("OCR_CACHE_OR_METHOD_MISMATCH")
    if any(bundle["partition"] != partition for bundle in bundles):
        raise ValueError("BUNDLE_PARTITION_MISMATCH")
    synthetic_partitions = {"synthetic_train", "synthetic_validation", "synthetic_test"}
    if set(synthetic_counts) != synthetic_partitions or any(
            type(count) is not int or count < 0 for count in synthetic_counts.values()):
        raise ValueError("INVALID_SYNTHETIC_PARTITION_COUNTS")
    results = {bundle["method"]: evaluate_recorded_frames(labels, bundle["scans"], manifest)
               for bundle in bundles}
    configuration = {"ocr_cache_sha256": next(iter(cache_hashes)), "methods": ",".join(sorted(methods)),
                     "iou_threshold": .5, "seed": manifest["seed"],
                     "full_configuration_sha256": next(iter(configuration_hashes))}
    config_hash = next(iter(configuration_hashes))
    frame_input = sorted(labels, key=lambda row: (row["clip_id"], row["time_ms"]))
    label_hash = sha256(json.dumps(frame_input, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    configuration["label_sha256"] = label_hash
    artifact_id = f"{experiment_id}_{partition}_{config_hash[:12]}_{label_hash[:12]}"
    metrics = {}
    slices = {}
    latency = {}
    memory = {}
    limitations = []
    failures = []
    for bundle in bundles:
        method = bundle["method"]
        result = results[method]
        metrics[f"{method}_overall"] = result["overall"]
        for failure in result["sanitized_failures"]:
            failures.append({**failure, "case_id": f'{method}_{failure["case_id"]}'})
        configuration[f"{method}_review_covered_sensitive_frames"] = result["uncertain_review_covered_sensitive_frames"]
        configuration[f"{method}_labelled_sensitive_frames"] = result["sensitive_frame_count"]
        for category, score in result["per_class"].items():
            metrics[f"{method}_{category.lower()}"] = score
        for kind in ("per_language", "per_condition"):
            for name, score in result[kind].items():
                slices.setdefault(kind, {})[f"{method}_{name}"] = score
        times = [scan.get("processing_ms") for scan in bundle["scans"]]
        if times and all(isinstance(value, (int, float)) and math.isfinite(value) and value >= 0 for value in times):
            latency[f"{method}_p50"] = quantile(times, .5)
            latency[f"{method}_p95"] = quantile(times, .95)
        else:
            limitations.append(f"{method}: per-scan processing time unavailable")
        peak = bundle.get("peak_memory_mb")
        if isinstance(peak, (int, float)) and math.isfinite(peak) and peak >= 0:
            memory[f"{method}_peak"] = peak
        else:
            limitations.append(f"{method}: peak memory measurement unavailable")
    composition = {category.lower(): sum(item["category"] == category for row in labels for item in row["instances"])
                   for category in ("PHONE", "ADDRESS")}
    comparisons = {}
    if {"format_only", "rules"} <= set(methods):
        p0 = results["format_only"]["overall"]["precision"]
        p1 = results["rules"]["overall"]["precision"]
        comparisons["rules_minus_format_precision"] = p1 - p0 if p0 is not None and p1 is not None else None
    return {"schema_version": 3, "artifact_id": artifact_id, "experiment_id": experiment_id,
            "created_at": datetime.now(timezone.utc).isoformat(), "status": "complete",
            "dataset_version": manifest["dataset_version"], "split_manifest_hash": manifest["sha256"],
            "method_versions": ai_versions(), "evaluation_partition": partition,
            "partition_counts": {**synthetic_counts, **manifest["counts"]},
            "frozen_configuration_hash": config_hash, "machine": _machine(),
            "dataset_composition": composition, "configuration": configuration,
            "selection": None, "calibration": None, "ocr_benchmarks": [], "tracking_results": {},
            "sampling_results": {}, "verification_results": {}, "cross_validation": [],
            "protocol": {"unit": "frame_instance", "iou_threshold": .5,
                         "uncertainty_policy": "UNCERTAIN is FN for automatic recall; separately count review overlap", "seed": manifest["seed"]},
            "metrics": metrics, "comparisons": comparisons, "latency_ms": latency,
            "memory_mb": memory, "slices": slices, "sanitized_failures": failures,
            "limitations": limitations + ["Track and rendered-leak evaluation require P3 output and human inspection."]}


def publish(manifest_path: Path, labels_path: Path, bundle_paths: list[Path],
            synthetic_manifest_path: Path, output_dir: Path) -> Path:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    bundles = [json.loads(path.read_text(encoding="utf-8")) for path in bundle_paths]
    synthetic = json.loads(synthetic_manifest_path.read_text(encoding="utf-8"))
    artifact = build_artifact(manifest, labels, bundles, synthetic["counts"])
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{artifact['artifact_id']}.json"
    payload = (json.dumps(artifact, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    receipt = path.with_suffix(".sha256")
    if path.exists() or receipt.exists():
        raise FileExistsError("IMMUTABLE_ARTIFACT_EXISTS")
    with path.open("xb") as stream:
        stream.write(payload)
    with receipt.open("x", encoding="utf-8") as stream:
        stream.write(f"{sha256(payload).hexdigest()}  {path.name}\n")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--recorded-manifest", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--synthetic-manifest", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, action="append", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(publish(args.recorded_manifest, args.labels, args.bundle,
                  args.synthetic_manifest, args.output_dir))
