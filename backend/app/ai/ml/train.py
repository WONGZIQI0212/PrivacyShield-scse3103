"""Train a grouped, reproducible text classifier from generated JSONL."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from .features import BOOL_COLUMNS, FEATURE_VERSION, make_observation, ml_row


def build_pipeline(c: float = 1.0, class_weight=None):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline, FeatureUnion
    from sklearn.preprocessing import FunctionTransformer
    features = FeatureUnion([
        ("candidate_chars", Pipeline([("select", FunctionTransformer(select_candidate, validate=False)),
                                      ("tfidf", TfidfVectorizer(analyzer="char", ngram_range=(2, 5), min_df=2))])),
        ("context_words", Pipeline([("select", FunctionTransformer(select_context, validate=False)),
                                     ("tfidf", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2))])),
        ("cues", FunctionTransformer(select_cues, validate=False)),
    ])
    return Pipeline([("features", features), ("classifier", LogisticRegression(C=c, class_weight=class_weight, max_iter=1500, random_state=3103))])


def select_candidate(rows):
    return [row["candidate_text"] for row in rows]


def select_context(rows):
    return [row["context_text"] for row in rows]


def select_cues(rows):
    from scipy.sparse import csr_matrix
    return csr_matrix([[float(row[k]) for k in BOOL_COLUMNS] for row in rows])


def train(data_path: Path, output_dir: Path) -> dict:
    import joblib
    import sklearn
    from sklearn.metrics import f1_score, recall_score
    from sklearn.model_selection import GroupKFold

    rows = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line]
    train_rows = [r for r in rows if r["split"] == "synthetic_train"]
    val_rows = [r for r in rows if r["split"] == "synthetic_validation"]
    if not train_rows or not val_rows:
        raise ValueError("MISSING_TRAIN_OR_VALIDATION")
    if {r["template_family_id"] for r in train_rows} & {r["template_family_id"] for r in val_rows}:
        raise ValueError("FAMILY_LEAKAGE")
    x = [ml_row(make_observation(r["candidate_text"], r["context_text"])) for r in train_rows]
    y = [r["label"] for r in train_rows]
    groups = [r["template_family_id"] for r in train_rows]
    folds = GroupKFold(n_splits=min(5, len(set(groups))))
    results = []
    for c in (.1, 1, 10):
        for weight in (None, "balanced"):
            scores = []
            for tr, va in folds.split(x, y, groups):
                model = build_pipeline(c, weight)
                model.fit([x[i] for i in tr], [y[i] for i in tr])
                scores.append(f1_score([y[i] for i in va], model.predict([x[i] for i in va]), average="macro", zero_division=0))
            model = build_pipeline(c, weight)
            model.fit(x, y)
            vx = [ml_row(make_observation(r["candidate_text"], r["context_text"])) for r in val_rows]
            vy = [r["label"] for r in val_rows]
            pred = model.predict(vx)
            results.append({"c": c, "class_weight": weight, "cv_macro_f1": sum(scores) / len(scores),
                            "validation_macro_f1": f1_score(vy, pred, average="macro", zero_division=0),
                            "validation_sensitive_recall": recall_score(vy, pred, labels=["PHONE", "ADDRESS"], average="macro", zero_division=0)})
    best = max(results, key=lambda r: (r["validation_macro_f1"], r["validation_sensitive_recall"], r["cv_macro_f1"]))
    model = build_pipeline(best["c"], best["class_weight"])
    model.fit(x, y)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "classifier.joblib"
    joblib.dump(model, path)
    manifest = {"version": "lr_my_v1", "feature_version": FEATURE_VERSION,
                "python_version": ".".join(map(str, sys.version_info[:3])),
                "sklearn_version": sklearn.__version__, "trusted_team_artifact": True,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "selected": best, "candidate_results": results}
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(train(args.data, args.output)["selected"], indent=2))
