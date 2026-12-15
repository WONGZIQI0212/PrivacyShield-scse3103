import json

from evaluation.experiments.metrics import match_frame, metric
from evaluation.run_all import run


def box(x, width):
    return {"category": "PHONE", "box": {"x": x, "y": 0, "width": width, "height": 10}}


def test_matching_can_reassign_the_highest_overlap_to_score_both_instances():
    # Truth A overlaps both candidates; truth B overlaps only candidate X.
    # A greedy match would take A-X and leave truth B unmatched.
    truth = [box(0, 10), box(4, 10)]
    predicted = [box(1, 10), box(0, 6)]
    result = match_frame(truth, predicted)
    assert (result["tp"], result["fp"], result["fn"]) == (2, 0, 0)


def test_zero_hits_are_zero_f1_when_an_instance_is_present():
    assert metric(0, 2, 1)["f1"] == 0
    assert metric(0, 0, 1)["f1"] == 0
    assert metric(0, 0, 0)["f1"] is None


def test_synthetic_run_preserves_existing_evaluation_manifest(tmp_path):
    registry = tmp_path / "evaluation" / "artifacts" / "manifest.json"
    registry.parent.mkdir(parents=True)
    content = json.dumps({"experiments": [{"experiment_id": "ml_hybrid", "status": "complete"}]})
    registry.write_text(content, encoding="utf-8")
    result = run(tmp_path, train_model=False)
    assert registry.read_text(encoding="utf-8") == content
    assert result["dataset"]["counts"]["synthetic_train"] == 2400
    assert result["recorded_evaluation"] == "not_run"
