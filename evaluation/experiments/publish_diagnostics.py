"""Publish measured recorded-validation diagnostics, never synthetic smoke results."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from backend.app.ai import ai_versions
from evaluation.experiments.metrics import metric
from evaluation.labels.recorded import freeze_recordings

PARTITION = "recorded_validation"
PAIRS = {
    "preprocess_ablation": ("original_spatial", "adaptive_spatial"),
    "spatial_ablation": ("original_token", "original_spatial"),
    "robustness_slices": ("adaptive_spatial",),
}
SYNTHETIC_SPLITS = ("synthetic_train", "synthetic_validation", "synthetic_test")
LANGUAGES = {"en", "ms", "both", "none"}
CONDITION_TAGS = {
    "small_text", "large_text", "low_light", "normal_light", "glare", "motion",
    "moving_text", "static", "brief", "brief_text", "occlusion", "occluded",
    "rotation", "rotated", "ocr_noise", "blur", "low_contrast", "high_contrast",
}


def _hash(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("INVALID_DIAGNOSTIC_HASH")
    return value


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("INVALID_DIAGNOSTIC_COUNT")
    return value


def _metric(row):
    counts = [_count(row[k]) for k in ("tp", "fp", "fn")]
    checked = metric(*counts)
    if any(row[k] != value for k, value in checked.items()):
        raise ValueError("INCONSISTENT_DIAGNOSTIC_METRIC")
    return checked


def _machine(machine):
    if (set(machine) != {"cpu", "ram_gb", "os", "gpu_used"}
            or machine["gpu_used"] is not False
            or any(not isinstance(machine[k], str) or not machine[k].strip()
                   for k in ("cpu", "os"))
            or type(machine["ram_gb"]) not in (float, int)
            or not math.isfinite(machine["ram_gb"]) or machine["ram_gb"] <= 0):
        raise ValueError("MEASUREMENT_MACHINE_METADATA_REQUIRED")
    return machine


def _finite(value, maximum=None):
    if (type(value) not in (int, float) or not math.isfinite(value) or value < 0
            or (maximum is not None and value > maximum)):
        raise ValueError("INVALID_OCR_MEASUREMENT")
    return value


def _ocr_stats(report, manifest):
    config = _hash(report["frozen_configuration_hash"])
    engines = ("easyocr", "rapidocr")
    summary = report["summary"]
    if set(summary) != set(engines):
        raise ValueError("OCR_COMPLETION_REQUIRES_BOTH_ENGINES")
    if any(summary[name].get("peak_memory_mb") is None for name in engines):
        raise ValueError("OCR_COMPLETION_REQUIRES_ISOLATED_PER_ENGINE_PEAK_MEMORY")
    frames, repeats = _count(report["frames"]), _count(report["repetitions"])
    if not frames or repeats < 3:
        raise ValueError("OCR_COMPLETION_REQUIRES_MEASURED_FRAMES_AND_REPETITIONS")
    rows, metrics, composition, versions, latencies, memory = [], {}, {}, {}, {}, {}
    shared_reference_count = None
    for name in engines:
        run = summary[name]
        ocr = run["ocr_metrics"]
        reference = _count(ocr["reference_boxes"])
        matched = _count(ocr["matched_boxes"])
        exact = _count(ocr["exact_segments"])
        if (not reference or not 0 <= exact <= matched <= reference
                or (shared_reference_count is not None and reference != shared_reference_count)):
            raise ValueError("INVALID_OCR_REFERENCE_COUNTS")
        shared_reference_count = reference
        accuracy = _finite(ocr["exact_segment_accuracy"], 1)
        recall = _finite(ocr["box_recall"], 1)
        if not (math.isclose(accuracy, exact / reference) and math.isclose(recall, matched / reference)):
            raise ValueError("INCONSISTENT_OCR_MEASUREMENTS")
        p50 = _finite(run["latency_p50_ms"])
        p95 = _finite(run["latency_p95_ms"])
        peak = _finite(run["peak_memory_mb"])
        if p95 < p50 or peak == 0:
            raise ValueError("INVALID_OCR_LATENCY_OR_PEAK")
        version = run["model_version"]
        if not isinstance(version, str) or not version.strip():
            raise ValueError("OCR_MODEL_VERSION_REQUIRED")
        versions[f"ocr_{name}"] = version
        rows.append(dict(engine=name, accuracy=accuracy, box_recall=recall,
                         latency_p50_ms=p50, latency_p95_ms=p95, peak_memory_mb=peak))
        metrics[f"{name}_rules_detection"] = _metric(run["rules_detection"])
        latencies.update({f"{name}_p50": p50, f"{name}_p95": p95})
        if run.get("startup_ms") is not None:
            latencies[f"{name}_startup"] = _finite(run["startup_ms"])
        memory[f"{name}_peak"] = peak
        composition[f"{name}_exact_segments"] = exact
        composition[f"{name}_matched_boxes"] = matched
        if run.get("model_bytes") is not None:
            composition[f"{name}_model_bytes"] = _count(run["model_bytes"])
    composition.update(labelled_frames=frames, reference_boxes=shared_reference_count)
    chosen = report.get("selection", {}).get("engine")
    selection = None
    if chosen is not None:
        if chosen not in engines or metrics[f"{chosen}_rules_detection"]["recall"] is None:
            raise ValueError("INVALID_OCR_SELECTION")
        selection = {"validation_dataset_version": manifest["dataset_version"],
                     "selected_configuration": chosen,
                     "candidate_results": {
                         f"{name}_rules_recall": metrics[f"{name}_rules_detection"]["recall"] for name in engines
                     }}
    return config, {
        "ocr_benchmarks": rows, "metrics": metrics, "dataset_composition": composition,
        "configuration": {"engines": ",".join(engines), "warm_repetitions": repeats,
                          "frame_iou": .5, "accuracy": "exact_segment_accuracy"},
        "method_versions": {**ai_versions(), **versions}, "latency_ms": latencies,
        "memory_mb": memory, "selection": selection,
        "limitations": ["Recorded validation only, not a held-out video or export result.",
                        "Accuracy is exact OCR segment accuracy; boxes match at source IoU >= .5.",
                        "Peak RSS is measured separately by engine; it includes interpreter and dependencies.",
                        "Startup is engine factory loading, not standalone process launch."],
    }


def _header(kind, config, manifest, synthetic_counts, machine):
    if set(synthetic_counts) != set(SYNTHETIC_SPLITS):
        raise ValueError("SYNTHETIC_PARTITION_COUNTS_REQUIRED")
    return {
        "schema_version": 3, "artifact_id": f"{kind}_{PARTITION}_{config[:12]}",
        "experiment_id": kind, "status": "complete",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": manifest["dataset_version"], "split_manifest_hash": manifest["sha256"],
        "frozen_configuration_hash": config, "method_versions": ai_versions(),
        "evaluation_partition": PARTITION,
        "partition_counts": {**{k: _count(v) for k, v in synthetic_counts.items()}, **manifest["counts"]},
        "machine": _machine(machine), "selection": None, "calibration": None,
        "ocr_benchmarks": [], "tracking_results": {}, "sampling_results": {},
        "verification_results": {}, "cross_validation": [],
        "protocol": {"unit": "frame_instance", "iou_threshold": .5, "seed": manifest["seed"],
                     "uncertainty_policy": "UNCERTAIN is not an automatic detection."},
        "comparisons": {}, "latency_ms": {}, "memory_mb": {}, "slices": {}, "sanitized_failures": [],
    }


def build_artifact(kind, report, manifest, synthetic_counts, machine):
    if freeze_recordings(manifest["recordings"], manifest["seed"]) != manifest:
        raise ValueError("INVALID_CANONICAL_RECORDINGS_MANIFEST")
    split_hash = _hash(manifest["sha256"])
    if report["partition"] != PARTITION or report.get("scope", PARTITION) != PARTITION:
        raise ValueError("RECORDED_VALIDATION_ONLY")
    if _hash(report["split_manifest_hash"]) != split_hash or manifest["counts"][PARTITION] <= 0:
        raise ValueError("RECORDED_SPLIT_MISMATCH")
    if kind == "ocr_easy_rapid":
        config, diagnostics = _ocr_stats(report, manifest)
        return {**_header(kind, config, manifest, synthetic_counts, machine), **diagnostics}
    if kind not in PAIRS:
        raise ValueError("UNKNOWN_DIAGNOSTIC_EXPERIMENT")
    conf_hash = _hash(report["configuration_hash"])
    variants = PAIRS[kind]
    metrics, slices, comparisons = {}, {}, {}
    common_frame_count = common_denominator = None
    for name in variants:
        measured = report["scans"][name]
        frame_count = _count(measured["labelled_frame_count"])
        overall = _metric(measured["overall"])
        if not frame_count or (common_frame_count is not None and frame_count != common_frame_count):
            raise ValueError("VARIANTS_REQUIRE_SAME_NONEMPTY_FRAME_LABELS")
        if common_denominator is not None and overall["recall_denominator"] != common_denominator:
            raise ValueError("VARIANTS_REQUIRE_SAME_RECALL_DENOMINATOR")
        common_frame_count = frame_count
        common_denominator = overall["recall_denominator"]
        metrics[name] = overall
        for cat, value in measured["per_class"].items():
            if cat not in {"PHONE", "ADDRESS"}:
                raise ValueError("INVALID_DIAGNOSTIC_CLASS")
            metrics[f"{name}_{cat.lower()}"] = _metric(value)
        if kind == "robustness_slices":
            for key, allowed in (("per_language", LANGUAGES), ("per_condition", CONDITION_TAGS)):
                slices[key] = {
                    tag: _metric(value) for tag, value in measured[key].items()
                    if tag in allowed
                }
            if not any(slices.values()):
                raise ValueError("NO_RECOGNIZED_ROBUSTNESS_SLICES")
    if len(variants) == 2:
        before, after = map(metrics.__getitem__, variants)
        for key in ("precision", "recall", "f1"):
            comparisons[f"variant_minus_baseline_{key}"] = (
                after[key] - before[key] if None not in (before[key], after[key]) else None
            )

    return {
        **_header(kind, conf_hash, manifest, synthetic_counts, machine),
        "dataset_composition": {"labelled_frames": common_frame_count, "sensitive_instances": common_denominator},
        "configuration": {"variants": ",".join(variants), "frame_iou": .5},
        "metrics": metrics, "comparisons": comparisons, "slices": slices,
        "limitations": ["Paired recorded validation, not held-out video or export verification.",
                        "Replay does not measure comparative latency or memory.",
                        "Only predefined non-identifying robustness tags are published."],
    }


def publish(artifact, output_dir: Path):
    payload = (json.dumps(artifact, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{artifact['artifact_id']}.json"
    receipt = output_dir / f"{artifact['artifact_id']}.sha256"
    with path.open("xb") as handle:
        handle.write(payload)
    with receipt.open("x", encoding="ascii", newline="\n") as handle:
        handle.write(f"{sha256(payload).hexdigest()}  {path.name}\n")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", choices=[*PAIRS, "ocr_easy_rapid"], required=True)
    for name in ("report", "recorded-manifest", "synthetic-manifest", "measurement-machine", "output-dir"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()

    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))

    artifact = build_artifact(args.experiment, read(args.report), read(args.recorded_manifest),
                              read(args.synthetic_manifest)["counts"], read(args.measurement_machine))
    print(publish(artifact, args.output_dir))


if __name__ == "__main__":
    main()
