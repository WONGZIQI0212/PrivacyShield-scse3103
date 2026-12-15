from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.ai.types import BoundingBox
from evaluation.data.synthetic_video import SyntheticClip
from evaluation.experiments.synthetic_visibility import (
    Target, fixed_grid_indices, read_targets, snapshot,
)


CLIP = SyntheticClip("29", Path("fixture.mp4"), "full_edge_exit_return", "a" * 64,
                     "29", 1080, 1920, 30., 302, 10.067)


def target_file(tmp_path, **record_overrides):
    record = {"clip_id": "29", "sha256": CLIP.sha256, "frame_index": 65,
              "time_ms": 2167, "kind": "recipient_address", "box_xywh": [229, 1253, 220, 61]}
    record.update(record_overrides)
    path = tmp_path / "points.json"
    path.write_text(json.dumps({"schema_version": 1, "partition": "synthetic_smoke_only",
                                "points": [record]}), encoding="utf-8")
    return path


def test_targets_tied_to_exact_clip_hash_and_frame(tmp_path):
    target, = read_targets(target_file(tmp_path), (CLIP,))
    assert (target.clip, target.frame_index, target.box) == (CLIP, 65, BoundingBox(229, 1253, 220, 61))
    with pytest.raises(ValueError, match="SYNTHETIC_LABEL_MEDIA_MISMATCH"):
        read_targets(target_file(tmp_path), (replace(CLIP, sha256="b"*64),))


def test_targets_reject_negative_geometry_and_non_fixture_partitions(tmp_path):
    path = target_file(tmp_path, kind="parcel_out")
    with pytest.raises(ValueError, match="INVALID_SYNTHETIC_NEGATIVE_BOX"):
        read_targets(path, (CLIP,))
    payload = json.loads(path.read_text())
    payload["partition"] = "final_recorded_test"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="INVALID_SYNTHETIC_LABEL_SCOPE"):
        read_targets(path, (CLIP,))


def test_fixed_grid_does_not_include_brief_off_grid_exposures():
    grid = fixed_grid_indices([round(i / 30 * 1000) for i in range(302)], 10067)
    assert grid == set(range(0, 301, 30))
    assert 65 not in grid and 69 not in grid


def result(categories=(), *, status="completed", fallback=False):
    return SimpleNamespace(
        metadata=SimpleNamespace(status=status, coverage="full_frame",
                                 actual_method="rules" if fallback else "hybrid",
                                 fallback_used=fallback, ocr_engine="rapidocr", processing_ms=42.),
        detections=[SimpleNamespace(category=category, proposed_category="ADDRESS",
                                    box=BoundingBox(1, 2, 8, 10),
                                    text_preview="never output") for category in categories],
        private_association_hints=["never output"],
    )


def test_addresses_and_review_candidates_are_not_interchangeable():
    point = Target(CLIP, 65, 2167, "recipient_address", BoundingBox(1, 2, 8, 10))
    assert snapshot(point, result(["ADDRESS"]), False)["auto_address_hit"]
    assert not snapshot(point, result(["ADDRESS"], status="low_quality"), False)["auto_address_hit"]
    assert not snapshot(point, result(["ADDRESS"], fallback=True), False)["auto_address_hit"]
    observed = snapshot(point, result(["UNCERTAIN"]), False)
    assert not observed["auto_address_hit"] and observed["uncertain_coverage"]
    assert "never output" not in json.dumps(observed)


def test_parcel_out_has_no_positive_box_score():
    point = Target(CLIP, 95, 3167, "parcel_out", None)
    observed = snapshot(point, result(["ADDRESS"]), False)
    assert observed["address_candidates"] == 1
    assert observed["auto_address_hit"] is None and observed["best_address_iou"] is None


def test_region_only_is_reported_but_cannot_count_as_full_frame_confirmed():
    point = Target(CLIP, 65, 2167, "recipient_address", BoundingBox(1, 2, 8, 10))
    scan = result(["ADDRESS"])
    scan.metadata.coverage = "region_only"
    observed = snapshot(point, scan, False)
    assert observed["coverage"] == "region_only" and not observed["auto_address_hit"]


def test_overlapping_proposals_are_a_union_not_a_sum():
    from evaluation.experiments.synthetic_visibility import covered_area_fraction

    target = BoundingBox(10, 10, 10, 10)
    left = BoundingBox(9, 10, 7, 10)
    overlaps = BoundingBox(14, 10, 5, 10)
    assert covered_area_fraction(target, [left, overlaps, left]) == .9
    assert covered_area_fraction(target, [left, overlaps, BoundingBox(19, 5, 5, 20)]) == 1.0
    assert covered_area_fraction(target, [BoundingBox(30, 20, 8, 8)]) == 0.0


def test_uncertain_address_review_covers_without_confirming_address():
    point = Target(CLIP, 65, 2167, "recipient_address", BoundingBox(1, 2, 8, 10))
    scan = result(["UNCERTAIN"])
    observation = snapshot(point, scan, False)
    assert observation["review_proposals_cover_target"]
    assert observation["review_proposal_area_fraction"] == 1.0
    assert not observation["auto_address_hit"]
    scan.detections[0].proposed_category = "PHONE"
    assert snapshot(point, scan, False)["review_proposal_area_fraction"] == 0.0


def test_expansion_requires_structured_address_and_keeps_uncertain_status():
    from evaluation.experiments.synthetic_visibility import suggest_review_region

    point = Target(CLIP, 65, 2167, "recipient_address", BoundingBox(0, 0, 11, 13))
    scan = result(["UNCERTAIN"])
    detection = scan.detections[0]
    detection.evidence = [SimpleNamespace(code=code) for code in
                          ("CUE_ALAMAT_MS", "ADDRESS_COMPONENT_MY", "MULTILINE_ADDRESS")]
    assert suggest_review_region(detection, 1080, 1920) == BoundingBox(0, 0, 13, 16)
    shown = snapshot(point, scan, False)
    assert shown["review_suggestions_cover_target"]
    assert shown["review_suggestions"][0]["category"] == "UNCERTAIN"
    assert not shown["auto_address_hit"]
    detection.evidence.append(SimpleNamespace(code="NEGATIVE_REFERENCE"))
    assert suggest_review_region(detection, 1080, 1920) is None
    detection.evidence.pop()
    detection.proposed_category = None
    assert suggest_review_region(detection, 1080, 1920) is None
