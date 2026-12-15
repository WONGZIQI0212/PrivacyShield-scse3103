import cv2
import numpy as np
import pytest

from dataclasses import asdict
from pathlib import Path
import json

from backend.app.ai.types import BoundingBox, FrameMeta, OCRToken
from evaluation.experiments import ocr_benchmark as bench
from evaluation.labels.recorded import freeze_recordings
from evaluation.data.split import recorded_split


def _frozen():
    sessions = [next(f"session-{n}" for n in range(100) if recorded_split(f"session-{n}", 3103) == split)
                for split in ("recorded_validation", "recorded_final_test")]
    return freeze_recordings([
        {"clip_id": clip, "session_id": session, "language": "en", "conditions": [],
         "source_permission": "consented_staged_fictitious", "duration_ms": 10, "width": 60, "height": 24}
        for clip, session in zip(("val", "test"), sessions)
    ])


def test_accuracy_and_selection_are_based_on_unique_frames(monkeypatch, tmp_path):
    box = BoundingBox(2, 2, 30, 12)
    reference = "Tel: 012-345 6789"
    meta = FrameMeta(0, 60, 24, 0, True, 0)
    frame = {"frame_bgr": np.zeros((24, 60, 3), dtype=np.uint8), "meta": meta,
             "frame_id": "example", "clip_id": "val", "ocr_labels": [{"text": reference, "box": asdict(box)}],
             "instances": [{"category": "PHONE", "box": asdict(box)}]}
    calls = []

    class Engine:
        def __init__(self, name):
            self.model_version = "fake"
            self.name = name

        def read(self, _, meta):
            calls.append(self.name)
            if self.name == "easyocr":
                return [OCRToken("token", reference, .95, box, meta, self.name)]
            return []

    monkeypatch.setattr(bench, "load_ocr_engine", lambda name, _: Engine(name))
    path = tmp_path / "report.json"
    frozen = _frozen()
    result = bench.benchmark([frame], Path("no-models"), path, recorded_manifest=frozen)
    assert result["split_manifest_hash"] == frozen["sha256"]
    assert len(result["frozen_configuration_hash"]) == 64
    assert result["scope"] == "recorded_validation"
    easy = result["summary"]["easyocr"]
    rapid = result["summary"]["rapidocr"]
    assert easy["peak_memory_mb"] is None
    assert easy["ocr_metrics"]["exact_segment_accuracy"] == 1
    assert easy["ocr_metrics"]["box_recall"] == 1
    assert easy["ocr_metrics"]["reference_boxes"] == 1
    assert rapid["ocr_metrics"]["normalized_edit_distance"] == 1
    assert rapid["rules_detection"]["recall"] == 0
    assert result["selection"]["engine"] == "easyocr"
    assert len(calls) == 8 and len(result["raw"]) == 6
    assert reference not in path.read_text()
    fixture = bench.benchmark([frame], Path("no-models"), partition="synthetic_smoke")
    assert fixture["selection"]["engine"] is None


def test_manifest_rejects_final_test_and_outside_images(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"partition": "recorded_final_test", "frames": []}))
    with pytest.raises(ValueError, match="REFUSES_FINAL_TEST"):
        bench._read_input(path)
    path.write_text(json.dumps({"partition": "recorded_validation",
                                "frames": [{"image": "../outside.png"}]}))
    with pytest.raises(ValueError, match="WITHIN_MANIFEST_DIRECTORY"):
        bench._read_input(path, _frozen())
    assert cv2.imwrite(str(tmp_path / "frame.png"), np.zeros((24, 60, 3), dtype=np.uint8))
    path.write_text(json.dumps({"partition": "synthetic_smoke",
                                "frames": [{"image": "frame.png", "time_ms": 0,
                                            "ocr_labels": [], "instances": []}]}))
    partition, frames = bench._read_input(path)
    assert partition == "synthetic_smoke"
    assert frames[0]["meta"].width == 60
    assert frames[0]["frame_id"] == "frame-00001"



def test_recorded_frames_require_unchanged_frozen_validation_membership(tmp_path):
    path = tmp_path / "manifest.json"
    image = tmp_path / "frame.png"
    assert cv2.imwrite(str(image), np.zeros((24, 60, 3), dtype=np.uint8))
    frame = {"image": image.name, "clip_id": "val", "time_ms": 0,
             "ocr_labels": [], "instances": []}
    frozen = _frozen()

    def save(frames):
        path.write_text(json.dumps({"partition": "recorded_validation", "frames": frames}))

    save([frame])
    with pytest.raises(ValueError, match="REQUIRES_FROZEN"):
        bench._read_input(path)
    assert bench._read_input(path, frozen)[0] == "recorded_validation"
    with pytest.raises(ValueError, match="INVALID_FROZEN"):
        bench._read_input(path, {**frozen, "sha256": "0" * 64})
    for bad, error in (
        ([{**frame, "clip_id": "test"}], "NOT_IN_RECORDED_VALIDATION"),
        ([{**frame, "time_ms": 10}], "TIME_OUTSIDE"),
        ([frame, frame], "DUPLICATE_RECORDED_FRAME"),
    ):
        save(bad)
        with pytest.raises(ValueError, match=error):
            bench._read_input(path, frozen)
    assert cv2.imwrite(str(image), np.zeros((25, 60, 3), dtype=np.uint8))
    save([frame])
    with pytest.raises(ValueError, match="DIMENSIONS_DIFFER"):
        bench._read_input(path, frozen)



def test_isolated_memory_uses_one_worker_for_each_engine_and_same_inputs(monkeypatch, tmp_path):
    from types import SimpleNamespace

    args = []
    manifest = tmp_path / "frames.json"
    frozen = tmp_path / "frozen.json"

    def run(argv, **options):
        args.append(argv)
        assert options["check"] is True
        name = argv[argv.index("--memory-worker") + 1]
        value = 20 * 1024**2 if name == "easyocr" else None
        return SimpleNamespace(stdout=json.dumps({"engine": name, "peak_memory_bytes": value}))

    monkeypatch.setattr(bench.subprocess, "run", run)
    assert bench._isolated_memory(manifest, tmp_path, 4, frozen) == {"easyocr": 20, "rapidocr": None}
    assert len(args) == 2 and all(str(manifest) in argv and str(frozen) in argv for argv in args)
    assert args[0][-3] == "easyocr" and args[1][-3] == "rapidocr"


def test_isolated_memory_worker_failure_is_not_published(monkeypatch, tmp_path):
    def run(argv, **options):
        raise bench.subprocess.CalledProcessError(2, argv)

    monkeypatch.setattr(bench.subprocess, "run", run)
    with pytest.raises(ValueError, match="ISOLATED_MEMORY_WORKER_FAILED_easyocr"):
        bench._isolated_memory(tmp_path / "missing.json", tmp_path, 3, None)
