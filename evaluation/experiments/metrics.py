"""One-to-one category/box matching. Unscanned and uncertain are misses."""
from __future__ import annotations

from backend.app.ai.types import BoundingBox


def metric(tp: int, fp: int, fn: int) -> dict:
    pd, rd = tp + fp, tp + fn
    precision = tp / pd if pd else None
    recall = tp / rd if rd else None
    f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision_denominator": pd,
            "recall_denominator": rd, "precision": precision, "recall": recall, "f1": f1}


def match_frame(ground_truth: list[dict], predictions: list[dict], threshold: float = .5) -> dict:
    """Each input item contains category and a source-pixel box mapping."""
    gt = [r for r in ground_truth if r["category"] in {"PHONE", "ADDRESS"}]
    pred = [r for r in predictions if r["category"] in {"PHONE", "ADDRESS"}]
    possible = []
    for i, truth in enumerate(gt):
        for j, output in enumerate(pred):
            if truth["category"] == output["category"]:
                overlap = BoundingBox(**truth["box"]).iou(BoundingBox(**output["box"]))
                if overlap >= threshold:
                    possible.append((-overlap, i, j))
    matched_gt, matched_pred = set(), set()
    for _, i, j in sorted(possible):
        if i not in matched_gt and j not in matched_pred:
            matched_gt.add(i)
            matched_pred.add(j)
    return metric(len(matched_gt), len(pred) - len(matched_pred), len(gt) - len(matched_gt))


def aggregate(rows: list[dict]) -> dict:
    return metric(sum(r["tp"] for r in rows), sum(r["fp"] for r in rows), sum(r["fn"] for r in rows))
