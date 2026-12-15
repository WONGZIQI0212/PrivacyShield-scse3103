import pytest

from evaluation.data.generate import generate
from evaluation.data.split import recorded_split
from evaluation.experiments.calibration import calibration_report
from evaluation.experiments.synthetic_report import report
from evaluation.labels.recorded import freeze_recordings


def _manifest():
    recordings = []
    for partition in ("recorded_validation", "recorded_final_test"):
        session = next(str(i) for i in range(100) if recorded_split(str(i)) == partition)
        recordings.append(dict(session_id=session, clip_id=partition, language="en", conditions=[],
                               source_permission="consented_staged_fictitious", duration_ms=1000,
                               width=240, height=120))
    return freeze_recordings(recordings)


def test_calibration_metrics_and_empty_bins():
    row = dict(clip_id="recorded_validation", sample_id="one", split="recorded_validation",
               label="PHONE", scores=dict(PHONE=.8, ADDRESS=.1, NON_SENSITIVE=.1))
    result = calibration_report([row], _manifest(), 5)
    assert result["multiclass_brier"] == pytest.approx(.06)
    assert result["log_loss"] == pytest.approx(.22314355)
    assert result["bins"][-1]["accuracy"] == 1
    assert result["bins"][0]["accuracy"] is None


def test_calibration_rejects_final_clip_even_if_claimed_validation():
    row = dict(clip_id="recorded_final_test", sample_id="one", split="recorded_validation",
               label="PHONE", scores=dict(PHONE=.8, ADDRESS=.1, NON_SENSITIVE=.1))
    with pytest.raises(ValueError, match="RECORDED_VALIDATION_ONLY"):
        calibration_report([row], _manifest())


def test_synthetic_report_scores_only_test_rows_and_counts_errors():
    rows = generate(1)
    calls = []

    def predict(observation):
        calls.append(observation)
        return dict(PHONE=1., ADDRESS=0., NON_SENSITIVE=0.), "frozen"

    result = report(rows, predict)
    n_test = sum(r["split"] == "synthetic_test" for r in rows)
    assert result["partition"] == "synthetic_test"
    assert len(calls) == n_test
    assert sum(row["PHONE"] for row in result["confusion_matrix_actual_by_predicted"].values()) == n_test
    assert result["by_category"]["ADDRESS"]["fn"] > 0
    assert result["by_category"]["PHONE"]["precision"] < 1


def test_synthetic_report_rejects_family_leakage_before_predicting():
    rows = generate(1)
    first = rows[0]
    changed = "synthetic_validation" if first["split"] != "synthetic_validation" else "synthetic_train"
    rows.append({**first, "sample_id": "duplicate-family", "split": changed})
    with pytest.raises(ValueError, match="SPLIT_LEAKAGE"):
        report(rows, lambda _: pytest.fail("model should not run"))
