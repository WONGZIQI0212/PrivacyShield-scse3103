"""Read-only integrity checks for the approved synthetic-only MP4 fixture format."""
from __future__ import annotations

import csv
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re


MANIFEST = "Verified_Clips_Actual_Cases.csv"
LABELS = "Fictional_Label_Ground_Truth.json"
PHONE = "literal fictional XXX placeholder, not a numeric phone positive"
CASES = frozenset({
    "full_edge_exit_return", "full_table_occlusion_return", "label_rotate_away_return",
    "partial_edge_no_return", "partial_edge_return", "partial_hand_occlusion",
    "single_full_edge_exit", "turn_in_frame", "unboxing",
})
SHA = re.compile(r"[a-f0-9]{64}")
BASENAME = re.compile(r"[A-Za-z0-9_-]+\.mp4", re.I)
REQUIRED = {
    "clip_id", "filename", "case", "label_variant", "phone_field", "frame_duration_s",
    "width", "height", "fps", "decoded_frames", "audio", "file_size_bytes", "mp4_sha256",
    "source_sha256", "source_is_ai_generated",
}
MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_VIDEO_BYTES = 200 * 1024 * 1024


@dataclass(frozen=True)
class SyntheticClip:
    clip_id: str
    path: Path
    case: str
    sha256: str
    label_variant: str
    width: int
    height: int
    fps: float
    decoded_frames: int
    duration_s: float


def _inside(root: Path, filename: str) -> Path:
    path = root / filename
    if path.is_symlink() or path.resolve().parent != root or not path.is_file():
        raise ValueError("SYNTHETIC_BATCH_FILE_NOT_LOCAL")
    return path


def _metadata(root: Path, filename: str) -> Path:
    path = _inside(root, filename)
    if not 0 < path.stat().st_size <= MAX_METADATA_BYTES:
        raise ValueError("SYNTHETIC_BATCH_METADATA_SIZE")
    return path


def _unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("SYNTHETIC_BATCH_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _placeholder(value: object) -> bool:
    return isinstance(value, str) and "XXX" in value.upper() and len(re.findall(r"\d", value)) < 7


def _verify_variant(labels: dict, variant: str, clip_id: str) -> None:
    data = labels.get(variant)
    if not isinstance(data, dict):
        raise ValueError("SYNTHETIC_BATCH_MISSING_LABEL_VARIANT")
    if variant == "V8":
        phones = data.get("fields", {})
        if (data.get("synthetic") is not True or not isinstance(phones, dict)
                or any(not isinstance(phones.get(key), dict) or not _placeholder(phones[key].get("literal"))
                       for key in ("Sender Contact", "Recipient Phone"))):
            raise ValueError("SYNTHETIC_BATCH_LABEL_NOT_PLACEHOLDER")
    elif (variant != clip_id or type(data.get("id")) is not int or data["id"] != int(clip_id)
          or data.get("synthetic_only") is not True or data.get("phone_is_literal_placeholder") is not True
          or not all(_placeholder(data.get(key)) for key in ("recipient_phone", "sender_contact"))):
        raise ValueError("SYNTHETIC_BATCH_LABEL_NOT_PLACEHOLDER")


def _hash_video(path: Path, expected_size: int) -> str:
    if path.stat().st_size != expected_size:
        raise ValueError("SYNTHETIC_BATCH_SIZE_MISMATCH")
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        header = handle.read(12)
        if header[4:8] != b"ftyp":
            raise ValueError("SYNTHETIC_BATCH_NOT_MP4")
        digest.update(header)
        size += len(header)
        while block := handle.read(1024 * 1024):
            size += len(block)
            if size > expected_size:
                raise ValueError("SYNTHETIC_BATCH_SIZE_MISMATCH")
            digest.update(block)
    if size != expected_size:
        raise ValueError("SYNTHETIC_BATCH_SIZE_MISMATCH")
    return digest.hexdigest()


def load_batch(root: Path) -> tuple[SyntheticClip, ...]:
    """Verify declared synthetic provenance and MP4 integrity; never read as recorded labels.

    Source hashes are declarations (the original media are not part of the batch).
    Label variants describe the fictional label template, not per-frame ground truth.
    """
    root = root.resolve(strict=True)
    with _metadata(root, LABELS).open(encoding="utf-8-sig") as handle:
        labels = json.load(handle, object_pairs_hook=_unique_json)
    if not isinstance(labels, dict):
        raise ValueError("SYNTHETIC_BATCH_INVALID_LABELS")
    clips: list[SyntheticClip] = []
    seen = {key: set() for key in ("clip_id", "filename", "mp4_sha256", "source_sha256")}
    with _metadata(root, MANIFEST).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        fields = reader.fieldnames or []
        if not REQUIRED <= set(fields) or len(set(fields)) != len(fields):
            raise ValueError("SYNTHETIC_BATCH_INVALID_CSV_COLUMNS")
        for row in reader:
            if (len(clips) >= 40 or None in row or any(not row.get(key) for key in REQUIRED)
                    or row["source_is_ai_generated"] != "yes" or row["phone_field"] != PHONE
                    or row["audio"] != "none" or row["case"] not in CASES):
                raise ValueError("SYNTHETIC_BATCH_INVALID_ROW")
            clip_id, filename, variant = row["clip_id"], row["filename"], row["label_variant"]
            if not re.fullmatch(r"[0-9]{2}", clip_id) or not BASENAME.fullmatch(filename):
                raise ValueError("SYNTHETIC_BATCH_UNSAFE_NAME_OR_ID")
            if any(not SHA.fullmatch(row[key]) for key in ("mp4_sha256", "source_sha256")):
                raise ValueError("SYNTHETIC_BATCH_INVALID_HASH")
            for key, values in seen.items():
                value = row[key].casefold()
                if value in values:
                    raise ValueError("SYNTHETIC_BATCH_DUPLICATE_ID_NAME_OR_HASH")
                values.add(value)
            _verify_variant(labels, variant, clip_id)
            width, height, count, size = (int(row[key]) for key in
                                            ("width", "height", "decoded_frames", "file_size_bytes"))
            fps, duration = float(row["fps"]), float(row["frame_duration_s"])
            if not (0 < min(width, height) <= 1080 and max(width, height) <= 1920
                    and 0 < count <= 3600 and 12 <= size <= MAX_VIDEO_BYTES
                    and math.isfinite(fps) and 0 < fps <= 60
                    and math.isfinite(duration) and 0 < duration <= 60
                    and abs(count / fps - duration) <= 1 / fps + .001):
                raise ValueError("SYNTHETIC_BATCH_METADATA_BOUNDS")
            path = _inside(root, filename)
            if _hash_video(path, size) != row["mp4_sha256"]:
                raise ValueError("SYNTHETIC_BATCH_SHA_MISMATCH")
            clips.append(SyntheticClip(clip_id, path, row["case"], row["mp4_sha256"], variant,
                                       width, height, fps, count, duration))
    if not clips or {clip.label_variant for clip in clips} != set(labels):
        raise ValueError("SYNTHETIC_BATCH_LABEL_VARIANTS_MISMATCH")
    if seen["source_sha256"] & seen["mp4_sha256"]:
        raise ValueError("SYNTHETIC_BATCH_SOURCE_OUTPUT_HASH_COLLISION")
    return tuple(sorted(clips, key=lambda clip: clip.clip_id))
