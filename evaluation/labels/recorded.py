"""Freeze session partitions and validate private frame annotations."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from backend.app.ai.types import BoundingBox
from evaluation.data.split import assert_disjoint, recorded_split


def freeze_recordings(recordings: list[dict], seed: int = 3103) -> dict:
    if not recordings:
        raise ValueError("NO_RECORDED_CLIPS")
    clip_ids = set()
    frozen = []
    for item in recordings:
        required = {"clip_id", "session_id", "language", "conditions", "source_permission",
                    "duration_ms", "width", "height"}
        if not required <= item.keys():
            raise ValueError("MISSING_RECORDING_FIELD")
        if item["clip_id"] in clip_ids or not item["clip_id"] or not item["session_id"]:
            raise ValueError("DUPLICATE_OR_EMPTY_CLIP_ID")
        clip_ids.add(item["clip_id"])
        if item["language"] not in {"en", "ms", "both", "none"} or not isinstance(item["conditions"], list):
            raise ValueError("INVALID_RECORDING_METADATA")
        if item["source_permission"] != "consented_staged_fictitious":
            raise ValueError("SOURCE_PERMISSION_REQUIRED")
        if not 0 < item["duration_ms"] <= 60000 or not 0 < item["width"] <= 1920 or not 0 < item["height"] <= 1080:
            raise ValueError("INVALID_RECORDING_DIMENSIONS")
        frozen.append({**item, "split": recorded_split(item["session_id"], seed)})
    assert_disjoint(frozen, "session_id")
    frozen.sort(key=lambda row: row["clip_id"])
    payload = json.dumps(frozen, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {"dataset_version": "recorded_v1", "seed": seed, "recordings": frozen,
            "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "counts": {split: sum(row["split"] == split for row in frozen) for split in
                       ("recorded_validation", "recorded_final_test")}}


def write_frozen_manifest(source: Path, destination: Path) -> dict:
    manifest = freeze_recordings(json.loads(source.read_text(encoding="utf-8")))
    if destination.exists():
        existing = json.loads(destination.read_text(encoding="utf-8"))
        if existing != manifest:
            raise ValueError("FROZEN_SPLIT_CHANGE_REJECTED")
        return existing
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def validate_labels(labels: list[dict], manifest: dict) -> None:
    clips = {row["clip_id"]: row for row in manifest["recordings"]}
    seen = set()
    for row in labels:
        clip_id, time_ms = row["clip_id"], row["time_ms"]
        if clip_id not in clips or (clip_id, time_ms) in seen:
            raise ValueError("UNKNOWN_OR_DUPLICATE_LABEL_FRAME")
        seen.add((clip_id, time_ms))
        clip = clips[clip_id]
        if not isinstance(time_ms, int) or not 0 <= time_ms < clip["duration_ms"]:
            raise ValueError("INVALID_LABEL_TIME")
        if row.get("annotation_version") is None or row.get("split") != clip["split"]:
            raise ValueError("LABEL_SPLIT_OR_VERSION_MISMATCH")
        for instance in row["instances"]:
            if instance["category"] not in {"PHONE", "ADDRESS"} or not instance.get("track_id"):
                raise ValueError("INVALID_LABEL_CATEGORY_OR_TRACK")
            BoundingBox(**instance["box"]).validate(clip["width"], clip["height"])
