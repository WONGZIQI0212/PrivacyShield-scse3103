"""Report frozen-model classification on the synthetic text test partition only."""
import argparse
import hashlib
import json
from pathlib import Path

from backend.app.ai.ml.features import make_observation
from backend.app.ai.ml.infer import predict
from evaluation.data.split import assert_disjoint, synthetic_split
from .calibration import CLASSES

TEST = "synthetic_test"
SPLITS = ("synthetic_train", "synthetic_validation", TEST)


def report(rows, predict_scores):
    assert_disjoint(rows, "template_family_id")
    seen = set()
    counts = dict.fromkeys(SPLITS, 0)
    for row in rows:
        if row["sample_id"] in seen:
            raise ValueError("DUPLICATE_SYNTHETIC_SAMPLE")
        seen.add(row["sample_id"])
        split = row["split"]
        if split not in counts or split != synthetic_split(row["template_family_id"], row["seed"]):
            raise ValueError("SYNTHETIC_SPLIT_ASSIGNMENT_MISMATCH")
        counts[split] += 1
        if row["label"] not in CLASSES:
            raise ValueError("UNKNOWN_SYNTHETIC_LABEL")
    if not all(counts.values()):
        raise ValueError("ALL_SYNTHETIC_SPLITS_REQUIRED")
    matrix = {label: dict.fromkeys(CLASSES, 0) for label in CLASSES}
    versions = set()
    for row in rows:
        if row["split"] != TEST:
            continue
        scores, version = predict_scores(make_observation(row["candidate_text"], row["context_text"]))
        if set(scores) != set(CLASSES):
            raise ValueError("UNKNOWN_MODEL_CLASS")
        matrix[row["label"]][max(CLASSES, key=scores.__getitem__)] += 1
        versions.add(version)
    if len(versions) != 1:
        raise ValueError("MODEL_VERSION_CHANGED")
    metrics = {}
    for category in CLASSES:
        tp = matrix[category][category]
        fp = sum(matrix[c][category] for c in CLASSES if c != category)
        fn = sum(matrix[category][c] for c in CLASSES if c != category)
        metrics[category] = {
            "tp": tp, "fp": fp, "fn": fn, "support": tp + fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        }
    f1 = [m["f1"] for m in metrics.values() if m["f1"] is not None]
    return {
        "partition": TEST, "split_counts": counts, "model_version": versions.pop(),
        "confusion_matrix_actual_by_predicted": matrix, "by_category": metrics,
        "macro_f1_defined_classes": sum(f1) / len(f1) if f1 else None,
        "limitations": ["Synthetic text classification only. Not OCR or recorded video performance.",
                        "The model is loaded without training or threshold selection."],
    }


def from_files(dataset: Path, model_dir: Path):
    # The generator hashes LF UTF-8; normalize Windows text newlines before checking.
    text = dataset.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    manifest = json.loads(dataset.with_name("manifest.json").read_text(encoding="utf-8"))
    if digest != manifest["sha256"]:
        raise ValueError("DATASET_HASH_MISMATCH")
    rows = [json.loads(line) for line in text.splitlines() if line]
    if any(row["seed"] != manifest["seed"] or row["dataset_version"] != manifest["version"] for row in rows):
        raise ValueError("DATASET_VERSION_OR_SEED_MISMATCH")
    result = report(rows, lambda observation: predict(observation, model_dir))
    if result["split_counts"] != manifest["counts"]:
        raise ValueError("DATASET_COUNTS_MISMATCH")
    result["dataset_sha256"] = digest
    result["model_sha256"] = hashlib.sha256((model_dir / "classifier.joblib").read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(from_files(args.dataset, args.model_dir), indent=2))
