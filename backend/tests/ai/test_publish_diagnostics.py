from copy import deepcopy
from hashlib import sha256
import json

import pytest

from evaluation.data.split import recorded_split
from evaluation.experiments.metrics import metric
from evaluation.experiments.publish_diagnostics import build_artifact, publish
from evaluation.labels.recorded import freeze_recordings


@pytest.fixture
def measured():
    session = next(str(i) for i in range(100) if recorded_split(str(i)) == "recorded_validation")
    manifest = freeze_recordings([dict(
        clip_id="fixture", session_id=session, language="en", conditions=["low_light"],
        source_permission="consented_staged_fictitious", duration_ms=1000, width=32, height=32,
    )])
    scores = {}
    for name, result in (("original_token", metric(1, 1, 1)), ("original_spatial", metric(1, 0, 1)),
                         ("adaptive_spatial", metric(2, 0, 0))):
        scores[name] = {"labelled_frame_count": 2, "overall": result,
                        "per_language": {"en": result}, "per_condition": {"low_light": result},
                        "per_class": {"PHONE": result}}
    return ({"partition": "recorded_validation", "split_manifest_hash": manifest["sha256"],
             "configuration_hash": "a" * 64, "scans": scores}, manifest,
            dict(synthetic_train=4, synthetic_validation=2, synthetic_test=2),
            dict(cpu="fixture", os="fixture", ram_gb=8, gpu_used=False))


@pytest.mark.parametrize("kind", ["preprocess_ablation", "spatial_ablation", "robustness_slices"])
def test_immutable_v3_diagnostic_receipt(measured, kind, tmp_path):
    artifact = build_artifact(kind, *measured)
    path = publish(artifact, tmp_path)
    assert json.loads(path.read_bytes()) == artifact
    assert path.with_suffix(".sha256").read_text().split()[0] == sha256(path.read_bytes()).hexdigest()
    assert artifact["schema_version"] == 3 and artifact["ocr_benchmarks"] == []
    if kind == "robustness_slices":
        assert artifact["slices"]["per_condition"]["low_light"]["tp"] == 2
    else:
        assert artifact["comparisons"]["variant_minus_baseline_precision"] >= 0
    with pytest.raises(FileExistsError):
        publish(artifact, tmp_path)


def test_rejects_synthetic_and_wrong_manifest(measured):
    report, *rest = measured
    with pytest.raises(ValueError, match="RECORDED_VALIDATION_ONLY"):
        build_artifact("spatial_ablation", {**report, "partition": "synthetic_smoke"}, *rest)
    with pytest.raises(ValueError, match="RECORDED_SPLIT_MISMATCH"):
        build_artifact("spatial_ablation", {**report, "split_manifest_hash": "b" * 64}, *rest)


def test_rejects_fake_denominator(measured):
    report, *rest = deepcopy(measured)
    report["scans"]["adaptive_spatial"]["overall"]["recall_denominator"] = 99
    with pytest.raises(ValueError, match="INCONSISTENT_DIAGNOSTIC_METRIC"):
        build_artifact("preprocess_ablation", report, *rest)


def test_refuses_ocr_shared_process_memory(measured):
    report, *rest = measured
    with pytest.raises(ValueError, match="ISOLATED_PER_ENGINE_PEAK_MEMORY"):
        build_artifact("ocr_easy_rapid", {**report, "frozen_configuration_hash": "a" * 64,
                                         "process_peak_rss_bytes": 1234, "summary": {"easyocr": {}, "rapidocr": {}}}, *rest)


def test_ocr_publishes_numeric_independent_peaks_and_verified_denominators(measured):
    report, *rest = measured
    per_engine = {
        name: {"model_version": "v1", "latency_p50_ms": 10, "latency_p95_ms": 15,
               "peak_memory_mb": peak, "rules_detection": metric(1, 0, 0),
               "ocr_metrics": {"reference_boxes": 2, "matched_boxes": 2, "exact_segments": 1,
                               "exact_segment_accuracy": .5, "box_recall": 1.}}
        for name, peak in (("easyocr", 80.0), ("rapidocr", 40.0))
    }
    ocr = {**report, "frozen_configuration_hash": "a" * 64, "frames": 2, "repetitions": 3,
           "summary": per_engine, "selection": {"engine": "rapidocr"}}
    artifact = build_artifact("ocr_easy_rapid", ocr, *rest)
    assert [entry["peak_memory_mb"] for entry in artifact["ocr_benchmarks"]] == [80., 40.]
    assert artifact["ocr_benchmarks"][0]["accuracy"] == .5
    assert artifact["selection"]["selected_configuration"] == "rapidocr"
    assert artifact["dataset_composition"]["reference_boxes"] == 2
    per_engine["rapidocr"]["ocr_metrics"]["box_recall"] = .8
    with pytest.raises(ValueError, match="INCONSISTENT_OCR_MEASUREMENTS"):
        build_artifact("ocr_easy_rapid", ocr, *rest)
