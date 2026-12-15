"""Score diagnostics on frozen recorded validation; never fit a calibrator."""
import argparse
import json
import math
from pathlib import Path

from evaluation.labels.recorded import freeze_recordings

CLASSES = ("PHONE", "ADDRESS", "NON_SENSITIVE")
VALIDATION = "recorded_validation"


def calibration_report(rows, manifest, n_bins=10):
    if not 1 <= n_bins <= 100 or not rows:
        raise ValueError("NEED_VALIDATION_SCORES_AND_VALID_BIN_COUNT")
    if freeze_recordings(manifest["recordings"], manifest["seed"]) != manifest:
        raise ValueError("INVALID_FROZEN_RECORDING_MANIFEST")
    clips = {c["clip_id"]: c for c in manifest["recordings"]}
    counts = [0] * n_bins
    correct = [0] * n_bins
    confidence_sums = [0.] * n_bins
    brier = log_loss = 0.
    seen = set()
    for row in rows:
        if set(row) != {"sample_id", "clip_id", "split", "label", "scores"}:
            raise ValueError("INVALID_SANITIZED_SCORE_ROW")
        clip = clips.get(row["clip_id"])
        if row["split"] != VALIDATION or clip is None or clip["split"] != VALIDATION:
            raise ValueError("RECORDED_VALIDATION_ONLY")
        key = (row["clip_id"], row["sample_id"])
        if not isinstance(row["sample_id"], str) or not row["sample_id"] or key in seen:
            raise ValueError("DUPLICATE_OR_INVALID_SCORE_SAMPLE")
        seen.add(key)
        scores, label = row["scores"], row["label"]
        if label not in CLASSES or set(scores) != set(CLASSES) or any(
            type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1
            for v in scores.values()
        ) or not math.isclose(sum(scores.values()), 1., abs_tol=1e-6):
            raise ValueError("INVALID_CLASS_SCORES")
        top = max(CLASSES, key=scores.__getitem__)
        conf = scores[top]
        bucket = min(int(conf * n_bins), n_bins - 1)
        counts[bucket] += 1
        correct[bucket] += top == label
        confidence_sums[bucket] += conf
        brier += sum((scores[c] - (c == label)) ** 2 for c in CLASSES)
        log_loss -= math.log(max(1e-15, scores[label]))
    n = len(rows)
    return {
        "partition": VALIDATION, "split_sha256": manifest["sha256"],
        "score_label": "uncalibrated decision scores",
        "samples": n, "multiclass_brier": brier / n, "log_loss": log_loss / n,
        "bins": [
            {"lower": i / n_bins, "upper": (i + 1) / n_bins, "count": count,
             "accuracy": correct[i] / count if count else None,
             "mean_confidence": confidence_sums[i] / count if count else None}
            for i, count in enumerate(counts)
        ],
        "limitations": ["Candidate-level diagnostics supplied by the caller; not detection recall.",
                        "No temperatures, thresholds, or calibrator fitted."],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, required=True, help="Sanitized validation score rows, JSON array")
    parser.add_argument("--recorded-manifest", type=Path, required=True)
    parser.add_argument("--bins", type=int, default=10)
    args = parser.parse_args()
    print(json.dumps(calibration_report(
        json.loads(args.scores.read_text(encoding="utf-8")),
        json.loads(args.recorded_manifest.read_text(encoding="utf-8")), args.bins
    ), indent=2))
