import csv
import hashlib
import json

import pytest

from evaluation.data.synthetic_video import LABELS, MANIFEST, PHONE, load_batch


@pytest.fixture
def fixture(tmp_path):
    payload = b"\x00\x00\x00\x0cftypmp42" + b"fixture"
    path = tmp_path / "sample.mp4"
    path.write_bytes(payload)
    labels = {"16": {"id": 16, "synthetic_only": True, "phone_is_literal_placeholder": True,
                     "recipient_phone": "+60 11 XXXX XXXX", "sender_contact": "+60 11 XXXX XXXX"}}
    (tmp_path / LABELS).write_text(json.dumps(labels), encoding="utf-8")
    row = dict(clip_id="16", filename=path.name, case="unboxing", label_variant="16",
               phone_field=PHONE, frame_duration_s=1, width=1080, height=1920, fps=30,
               decoded_frames=30, audio="none", file_size_bytes=len(payload),
               mp4_sha256=hashlib.sha256(payload).hexdigest(), source_sha256="c" * 64,
               source_is_ai_generated="yes")

    def write(*rows):
        with (tmp_path / MANIFEST).open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            writer.writeheader()
            writer.writerows(rows or [row])

    write()
    return tmp_path, path, row, labels, write


def test_valid_bom_batch_and_tamper(fixture):
    root, path, row, _, _ = fixture
    clip, = load_batch(root)
    assert (clip.clip_id, clip.path, clip.sha256, clip.label_variant) == ("16", path, row["mp4_sha256"], "16")
    path.write_bytes(path.read_bytes()[:-1] + b"X")
    with pytest.raises(ValueError, match="SHA_MISMATCH"):
        load_batch(root)


@pytest.mark.parametrize("change,expected", [
    ({"source_is_ai_generated": "no"}, "INVALID_ROW"),
    ({"phone_field": "valid telephone"}, "INVALID_ROW"),
    ({"filename": "../sample.mp4"}, "UNSAFE_NAME"),
    ({"filename": "https://example.test/sample.mp4"}, "UNSAFE_NAME"),
    ({"label_variant": "17"}, "MISSING_LABEL_VARIANT"),
    ({"width": 32768}, "METADATA_BOUNDS"),
])
def test_refuses_unapproved_or_unbounded_rows(fixture, change, expected):
    root, _, row, _, write = fixture
    write({**row, **change})
    with pytest.raises(ValueError, match=expected):
        load_batch(root)


def test_refuses_duplicate_source_and_numeric_label(fixture):
    root, _, row, labels, write = fixture
    write(row, {**row, "clip_id": "17", "filename": "other.mp4", "mp4_sha256": "d" * 64})
    with pytest.raises(ValueError, match="DUPLICATE_ID_NAME_OR_HASH"):
        load_batch(root)
    write()
    labels["16"]["recipient_phone"] = "+60 1123456789"
    (root / LABELS).write_text(json.dumps(labels), encoding="utf-8")
    with pytest.raises(ValueError, match="LABEL_NOT_PLACEHOLDER"):
        load_batch(root)
