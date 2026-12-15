"""Reproducible local entrypoint; never creates invented evaluation metrics."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.data.generate import write_dataset
from backend.app.ai.ml.train import train

EXPERIMENTS = ("baseline_format_rules", "ml_hybrid", "ocr_easy_rapid", "preprocess_ablation",
               "spatial_ablation", "tracking_ablation", "sampling_ablation", "verification_cases", "robustness_slices")


def run(root: Path, train_model: bool = True) -> dict:
    data = root / "evaluation" / "private" / "synthetic_my_v1.jsonl"
    dataset = write_dataset(data)
    model = train(data, root / "models" / "ml") if train_model else None
    manifest = {"schema_version": 3, "dataset_version": dataset["version"],
                "split_manifest_hash": dataset["sha256"],
                "experiments": [{"experiment_id": name, "status": "pending", "artifact_id": None,
                                 "created_at": None, "dataset_version": dataset["version"]} for name in EXPERIMENTS],
                "limitations": ["Recorded validation and final-test sessions are not supplied.",
                                "OCR model cache and P3 tracking/render counters are required for full evaluation."]}
    path = root / "evaluation" / "artifacts" / "manifest.json"
    # Regenerating the synthetic dataset/model is not a recorded evaluation.
    # Do not wipe a reviewed publish registry or replace measured entries.
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2)
    return {"dataset": dataset, "model": model["selected"] if model else None,
            "recorded_evaluation": "not_run"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--skip-training", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.root, not args.skip_training), indent=2))
