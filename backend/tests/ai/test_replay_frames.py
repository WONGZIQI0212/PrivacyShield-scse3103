import json

import numpy as np
import pytest

from backend.app.ai import fusion
from backend.app.ai.types import BoundingBox, OCRToken
from evaluation.experiments.recorded_frames import evaluate_recorded_frames
from evaluation.experiments.replay_frames import METHODS, replay
from evaluation.labels.recorded import freeze_recordings


def make_data(partition):
    for number in range(30):
        manifest = freeze_recordings([{
            "clip_id": "clip", "session_id": f"session-{number}", "language": "en",
            "conditions": [], "source_permission": "consented_staged_fictitious",
            "duration_ms": 1000, "width": 240, "height": 120,
        }])
        if manifest["recordings"][0]["split"] == partition:
            break
    else:
        raise AssertionError("No fixture fit")
    labels = [{"clip_id": "clip", "time_ms": time, "split": partition,
               "annotation_version": "fixture", "instances": [
                   {"category": "PHONE", "track_id": "demo",
                    "box": {"x": 70, "y": 10, "width": 100, "height": 20}}
               ]} for time in (0, 500)]
    return manifest, labels


class FakeOCR:
    engine_id = "rapidocr"
    model_version = "fixture"

    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail

    def read(self, frame, meta):
        self.calls += 1
        if self.fail:
            raise RuntimeError("FICTITIOUS-REFERENCE")
        return [
            OCRToken("label", "Ref:", .95, BoundingBox(10, 10, 45, 20), meta, self.engine_id),
            OCRToken("value", "012-345 6789", .96, BoundingBox(70, 10, 100, 20), meta, self.engine_id),
        ]


@pytest.fixture
def classifier(monkeypatch):
    monkeypatch.setattr(fusion, "choose_variants", lambda _: ["original"])
    monkeypatch.setattr(fusion, "load_model", lambda _: (None, "fixture"))
    monkeypatch.setattr(fusion, "predict",
                        lambda *_: ({"PHONE": .92, "ADDRESS": .04, "NON_SENSITIVE": .04}, "fixture"))


def test_paired_ocr_is_read_once_and_missing_frame_remains_a_miss(classifier):
    partition = "recorded_validation"
    manifest, labels = make_data(partition)
    engine = FakeOCR()
    first = np.zeros((120, 240, 3), dtype=np.uint8)
    options = {}
    bundles = replay(manifest, labels, partition, engine, lambda _, t: first if not t else None,
                     {"engine": "fixture"}, ablations=options)
    assert tuple(bundles) == METHODS
    assert engine.calls == 1
    assert len({row["ocr_cache_sha256"] for row in bundles.values()}) == 1
    assert "012-345 6789" not in json.dumps(bundles)
    assert len(bundles["format_only"]["scans"]) == 1
    assert not bundles["hybrid"]["scans"][0]["detections"]
    measured = evaluate_recorded_frames(labels, bundles["format_only"]["scans"], manifest)
    assert measured["overall"]["tp"] == 1
    assert measured["overall"]["fn"] == 1
    assert set(options["scans"]) == {"adaptive_spatial", "original_spatial", "original_token"}


def test_replay_reports_ocr_failure_without_private_error_text(classifier):
    partition = "recorded_validation"
    manifest, labels = make_data(partition)
    engine = FakeOCR(fail=True)
    frame = np.zeros((120, 240, 3), dtype=np.uint8)
    bundles = replay(manifest, labels, partition, engine, lambda *_: frame, {})
    assert engine.calls == len(labels)
    assert "FICTITIOUS-REFERENCE" not in json.dumps(bundles)
    assert all(row["status"] == "failed" and not row["detections"]
               for bundle in bundles.values() for row in bundle["scans"])


def test_final_replay_requires_confirmed_configuration_before_loading_frames(classifier):
    partition = "recorded_final_test"
    manifest, labels = make_data(partition)

    def not_called(*args):
        pytest.fail("Frame opened before validating frozen hash")

    with pytest.raises(ValueError, match="FROZEN_FINAL_TEST_CONFIGURATION_REQUIRED"):
        replay(manifest, labels, partition, FakeOCR(), not_called, {"engine": "fixture"})

def test_validation_score_export_is_sanitized_and_skips_unread_frames(classifier):
    from evaluation.experiments.calibration import calibration_report

    manifest, labels = make_data("recorded_validation")
    frame = np.zeros((120, 240, 3), dtype=np.uint8)
    scores = []
    replay(manifest, labels, "recorded_validation", FakeOCR(),
           lambda _, t: frame if t == 0 else None, {}, calibration_scores=scores)
    score, = scores
    assert set(score) == {"sample_id", "clip_id", "split", "label", "scores"}
    assert score["label"] == "PHONE"
    assert calibration_report(scores, manifest)["samples"] == 1


def test_calibration_excludes_ambiguous_overlap_and_nonvalidation_samples(classifier):
    from evaluation.experiments.replay_frames import _score_rows

    manifest, labels = make_data("recorded_final_test")
    with pytest.raises(ValueError, match="RECORDED_VALIDATION_ONLY"):
        replay(manifest, labels, "recorded_final_test", FakeOCR(), lambda *_: None, {},
               calibration_scores=[])

    _, validation = make_data("recorded_validation")
    validation[0]["instances"].append({
        "box": {"x": 80, "y": 10, "width": 100, "height": 20},
        "category": "ADDRESS",
        "track_id": "other",
    })
    candidate_scores = [(BoundingBox(70, 10, 100, 20), {}),
                        (BoundingBox(30, 10, 85, 20), {}),
                        (BoundingBox(1, 1, 10, 10), {})]
    retained, = list(_score_rows(validation[0], candidate_scores))
    assert retained["sample_id"] == "0:2"
    assert retained["label"] == "NON_SENSITIVE"
