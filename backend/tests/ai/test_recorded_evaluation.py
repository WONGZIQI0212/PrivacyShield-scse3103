import json
from pathlib import Path

import pytest

from evaluation.labels.recorded import freeze_recordings, write_frozen_manifest, validate_labels
from evaluation.experiments.recorded_frames import evaluate_recorded_frames
from evaluation.experiments.publish_frame_artifact import build_artifact


def recording(clip_id="clip_a", session_id="session_a"):
    return {"clip_id": clip_id, "session_id": session_id, "language": "ms",
            "conditions": ["moving"], "source_permission": "consented_staged_fictitious",
            "duration_ms": 10000, "width": 300, "height": 200}


def test_session_partition_freeze_rejects_changes(tmp_path):
    source, target = tmp_path / "recordings.json", tmp_path / "split.json"
    source.write_text(json.dumps([recording()]), encoding="utf-8")
    first = write_frozen_manifest(source, target)
    assert first == write_frozen_manifest(source, target)
    source.write_text(json.dumps([recording(), recording("clip_b", "session_b")]), encoding="utf-8")
    with pytest.raises(ValueError, match="FROZEN_SPLIT_CHANGE_REJECTED"):
        write_frozen_manifest(source, target)


def test_unscanned_and_uncertain_count_as_automatic_misses():
    manifest = freeze_recordings([recording()])
    box = {"x": 10, "y": 20, "width": 50, "height": 20}
    labels = [{"clip_id": "clip_a", "time_ms": 1000, "split": manifest["recordings"][0]["split"],
               "annotation_version": "v1", "instances": [{"category": "PHONE", "track_id": "track_a", "box": box}]},
              {"clip_id": "clip_a", "time_ms": 2000, "split": manifest["recordings"][0]["split"],
               "annotation_version": "v1", "instances": [{"category": "PHONE", "track_id": "track_a", "box": box}]}]
    scans = [{"clip_id": "clip_a", "time_ms": 2000, "status": "completed",
              "detections": [{"category": "UNCERTAIN", "box": box}]}]
    result = evaluate_recorded_frames(labels, scans, manifest)
    assert result["overall"]["fn"] == 2
    assert result["overall"]["recall_denominator"] == 2
    assert result["scan_status_counts"]["unscanned"] == 1
    assert result["uncertain_review_covered_sensitive_frames"] == 1


def test_session_leakage_rejected():
    with pytest.raises(ValueError, match="DUPLICATE_OR_EMPTY_CLIP_ID"):
        freeze_recordings([recording(), recording()])


def test_documented_templates_are_consistent():
    root = Path("evaluation/labels")
    recordings = json.loads((root / "recordings.template.json").read_text(encoding="utf-8"))
    frames = json.loads((root / "frames.template.json").read_text(encoding="utf-8"))
    validate_labels(frames, freeze_recordings(recordings))


def test_low_quality_candidate_covers_review_but_not_automatic_recall():
    manifest = freeze_recordings([recording()])
    box = {"x": 10, "y": 20, "width": 50, "height": 20}
    labels = [{"clip_id": "clip_a", "time_ms": 1000, "split": manifest["recordings"][0]["split"],
               "annotation_version": "v1", "instances": [{"category": "PHONE", "track_id": "track_a", "box": box}]}]
    scans = [{"clip_id": "clip_a", "time_ms": 1000, "status": "low_quality",
              "detections": [{"category": "UNCERTAIN", "box": box}]}]
    result = evaluate_recorded_frames(labels, scans, manifest)
    assert result["overall"]["fn"] == 1
    assert result["uncertain_review_covered_sensitive_frames"] == 1


def test_recorded_artifact_uses_real_denominators_and_matching_cache():
    manifest = freeze_recordings([recording()])
    box = {"x": 10, "y": 20, "width": 50, "height": 20}
    labels = [{"clip_id": "clip_a", "time_ms": 1000, "split": manifest["recordings"][0]["split"],
               "annotation_version": "v1", "instances": [{"category": "PHONE", "track_id": "track_a", "box": box}]}]
    common = {"partition": manifest["recordings"][0]["split"],
              "ocr_cache_sha256": "a" * 64, "frozen_configuration_hash": "b" * 64}
    bundles = [{**common, "method": "format_only", "scans": []},
               {**common, "method": "rules", "scans": [{"clip_id": "clip_a", "time_ms": 1000,
                   "status": "completed", "processing_ms": 12.5,
                   "detections": [{"category": "PHONE", "box": box}]}]}]
    artifact = build_artifact(manifest, labels, bundles,
                              {"synthetic_train": 2400, "synthetic_validation": 800, "synthetic_test": 800})
    assert artifact["experiment_id"] == "baseline_format_rules"
    assert artifact["metrics"]["format_only_phone"]["recall_denominator"] == 1
    assert artifact["metrics"]["rules_phone"]["tp"] == 1
    assert artifact["latency_ms"]["rules_p50"] == 12.5
    assert artifact["latency_ms"].get("format_only_p50") is None
    bundles[1]["ocr_cache_sha256"] = "c" * 64
    with pytest.raises(ValueError, match="OCR_CACHE_OR_METHOD_MISMATCH"):
        build_artifact(manifest, labels, bundles, {"synthetic_train": 1})
