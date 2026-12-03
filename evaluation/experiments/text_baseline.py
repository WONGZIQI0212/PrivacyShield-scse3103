"""Format-only, contextual rules, ML and hybrid on identical frozen OCR text."""
from __future__ import annotations

import json
from pathlib import Path

from backend.app.ai.rules import rule_decision
from backend.app.ai.ml.features import make_observation
from backend.app.ai.ml.infer import predict
from .metrics import metric


def evaluate_cases(cases: list[dict], methods: tuple[str, ...] = ("format_only", "rules"), model_dir: Path | None = None) -> dict:
    results = {}
    for method in methods:
        predictions = []
        for case in cases:
            candidate, context = case["candidate_text"], case["context_text"]
            if method == "format_only":
                guess = rule_decision(candidate, context, True)[0]
            elif method == "rules":
                guess = rule_decision(candidate, context)[0]
            elif method == "ml_only" and model_dir is not None:
                scores, _ = predict(make_observation(candidate, context), model_dir)
                guess = max(scores, key=scores.get)
            else:
                raise ValueError("UNKNOWN_OR_UNAVAILABLE_METHOD")
            predictions.append(guess)
        by_class = {}
        for category in ("PHONE", "ADDRESS"):
            tp = sum(case["label"] == category and guess == category for case, guess in zip(cases, predictions))
            fp = sum(case["label"] != category and guess == category for case, guess in zip(cases, predictions))
            fn = sum(case["label"] == category and guess != category for case, guess in zip(cases, predictions))
            by_class[category] = metric(tp, fp, fn)
        results[method] = {"by_class": by_class, "count": len(cases),
                           "uncertain_review_candidates": sum(p == "UNCERTAIN" for p in predictions)}
    return results


def evaluate_jsonl(path: Path, partition: str, methods: tuple[str, ...] = ("format_only", "rules")) -> dict:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    filtered = [case for case in cases if case["split"] == partition]
    if not filtered:
        raise ValueError("EMPTY_EVALUATION_PARTITION")
    return evaluate_cases(filtered, methods)
