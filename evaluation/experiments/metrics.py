"""One-to-one category/box matching. Unscanned and uncertain are misses."""
from __future__ import annotations

from backend.app.ai.types import BoundingBox


def metric(tp: int, fp: int, fn: int) -> dict:
    pd, rd = tp + fp, tp + fn
    precision = tp / pd if pd else None
    recall = tp / rd if rd else None
    fd = 2 * tp + fp + fn
    f1 = 2 * tp / fd if fd else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision_denominator": pd,
            "recall_denominator": rd, "precision": precision, "recall": recall, "f1": f1}


def match_frame(ground_truth: list[dict], predictions: list[dict], threshold: float = .5) -> dict:
    """Each input item contains category and a source-pixel box mapping."""
    gt = [r for r in ground_truth if r["category"] in {"PHONE", "ADDRESS"}]
    pred = [r for r in predictions if r["category"] in {"PHONE", "ADDRESS"}]
    truth_boxes = [BoundingBox(**r["box"]) for r in gt]
    output_boxes = [BoundingBox(**r["box"]) for r in pred]
    edges = []
    for i, truth in enumerate(gt):
        compatible = [(truth_boxes[i].iou(output_boxes[j]), j)
                      for j, output in enumerate(pred) if truth["category"] == output["category"]]
        edges.append([j for iou, j in sorted(compatible, key=lambda pair: (-pair[0], pair[1]))
                      if iou >= threshold])

    # Maximum cardinality one-to-one match. Greedily taking the highest-IoU
    # pair can strand another truth instance that has only one possible box.
    matched = {}

    def assign(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in matched or assign(matched[j], seen):
                matched[j] = i
                return True
        return False

    for i in range(len(gt)):
        assign(i, set())
    tp = len(matched)
    return metric(tp, len(pred) - tp, len(gt) - tp)


def aggregate(rows: list[dict]) -> dict:
    return metric(sum(r["tp"] for r in rows), sum(r["fp"] for r in rows), sum(r["fn"] for r in rows))
