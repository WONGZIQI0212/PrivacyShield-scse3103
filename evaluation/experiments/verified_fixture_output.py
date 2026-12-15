"""Offline solid-mask verification for reviewed synthetic footage only; does not render."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from fractions import Fraction
from itertools import zip_longest
from pathlib import Path

import av
import cv2
import numpy as np

from backend.app.video.ingest import MAX_BYTES, MAX_FRAMES, open_video

KIND = "reviewed_synthetic_fixture_v1"
# For black H.264 4:2:0 output, minor ringing/conversion is allowed, but every
# reviewed coverage pixel must remain nearly black in every RGB channel.
BLACK_TOLERANCE = 12
PTS_TOLERANCE = Fraction(1, 1000)
LIMITATIONS = [
    "Synthetic-only offline fixture verification, not production export or recorded/held-out accuracy.",
    "Only independently reviewed regions are checked; this is not an OCR or unknown-PII detector.",
    "Decoded video predicates only; no audio, metadata, live latency, or provenance authentication claim.",
]


def _sha(path):
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for piece in iter(lambda: handle.read(1024 * 1024), b""):
            sha.update(piece)
    return sha.hexdigest()


def _shape(row, width, height):
    if set(row) != {"frame", "state", "regions"} or not isinstance(row["regions"], list):
        raise ValueError("INVALID_FRAME_REVIEW")
    if row["state"] not in {"clear", "sensitive"}:
        raise ValueError("UNKNOWN_OR_REJECTED_COVERAGE")
    if (row["state"] == "sensitive") != bool(row["regions"]):
        raise ValueError("INCONSISTENT_FRAME_REVIEW")

    mask = np.zeros((height, width), dtype=np.uint8)
    for region in row["regions"]:
        if not isinstance(region, dict) or set(region) - {"box_xyxy", "polygon_xy"} or len(region) != 1:
            raise ValueError("INVALID_REVIEW_REGION")
        if "box_xyxy" in region:
            box = region["box_xyxy"]
            if not isinstance(box, list) or len(box) != 4 or any(type(x) is not int for x in box):
                raise ValueError("INVALID_REVIEW_BOX")
            x0, y0, x1, y1 = box
            if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
                raise ValueError("REVIEW_BOX_OUTSIDE_FRAME")
            mask[y0:y1, x0:x1] = 1
        else:
            points = region["polygon_xy"]
            if not isinstance(points, list) or not 3 <= len(points) <= 64:
                raise ValueError("INVALID_REVIEW_POLYGON")
            if any(not isinstance(point, list) or len(point) != 2 or
                   any(type(coord) is not int for coord in point) or
                   not (0 <= point[0] < width and 0 <= point[1] < height) for point in points):
                raise ValueError("REVIEW_POLYGON_OUTSIDE_FRAME")
            polygon = np.array(points, dtype=np.int32)
            # The review schema accepts simple convex contours only; split
            # non-convex regions into a union of explicitly reviewed pieces.
            if len(set(map(tuple, points))) != len(points) or not cv2.isContourConvex(polygon):
                raise ValueError("INVALID_REVIEW_POLYGON")
            cv2.fillConvexPoly(mask, polygon, 1, lineType=cv2.LINE_8)
    return mask != 0


def _time(frame):
    return frame.pts * Fraction(frame.time_base) if frame.pts is not None and frame.time_base else None


def verify_fixture_output(source: Path, redacted: Path, truth: dict) -> dict:
    """Check each expected pixel. A manual record must cover every source frame."""
    if not isinstance(truth, dict) or set(truth) != {"kind", "source_sha256", "frames"}:
        raise ValueError("INVALID_REVIEW_DOCUMENT")
    if truth["kind"] != KIND:
        raise ValueError("SYNTHETIC_REVIEW_REQUIRED")
    if source.samefile(redacted):
        raise ValueError("DISTINCT_OUTPUT_REQUIRED")
    if any(not 12 <= path.stat().st_size <= MAX_BYTES for path in (source, redacted)):
        raise ValueError("FIXTURE_SIZE_NOT_SUPPORTED")
    expected_hash, review = truth["source_sha256"], truth["frames"]
    if not isinstance(expected_hash, str) or re.fullmatch(r"[0-9a-f]{64}", expected_hash) is None:
        raise ValueError("INVALID_SOURCE_SHA256")
    if _sha(source) != expected_hash:
        raise ValueError("SOURCE_HASH_MISMATCH")
    if not isinstance(review, list) or not 1 <= len(review) <= MAX_FRAMES:
        raise ValueError("COMPLETE_FRAME_REVIEW_REQUIRED")
    for i, row in enumerate(review):
        if not isinstance(row, dict) or type(row.get("frame")) is not int or row["frame"] != i:
            raise ValueError("FRAME_REVIEW_ORDER_REQUIRED")

    problems = []
    failure_count = source_frames = output_frames = checked_frames = checked_pixels = 0
    worst_rgb = None
    max_pts_difference = Fraction()

    def fail(index, code):
        nonlocal failure_count
        failure_count += 1
        if len(problems) < 20:
            problems.append({"frame": index, "code": code})

    with open_video(source) as original, open_video(redacted) as output:
        if any(len(container.streams) != 1 or len(container.streams.video) != 1
               for container in (original, output)):
            raise ValueError("ONE_SILENT_VIDEO_STREAM_REQUIRED")

        if output.streams.video[0].codec_context.name != "h264":
            raise ValueError("H264_OUTPUT_REQUIRED")
        last_a = last_b = None
        for i, (a, b, row) in enumerate(zip_longest(original.decode(video=0), output.decode(video=0), review)):
            if i >= MAX_FRAMES:
                raise ValueError("FIXTURE_FRAME_LIMIT_EXCEEDED")
            source_frames += a is not None
            output_frames += b is not None
            if a is None:
                if b is not None:
                    fail(i, "UNEXPECTED_OUTPUT_FRAME")
                if row is not None:
                    fail(i, "UNEXPECTED_REVIEW_FRAME")
                continue
            if row is None:
                fail(i, "MISSING_FRAME_REVIEW")
                if b is None:
                    fail(i, "MISSING_OUTPUT_FRAME")
                continue
            if a.rotation % 360 or (b is not None and b.rotation % 360):
                fail(i, "NONUPRIGHT_DISPLAY_GEOMETRY")
                continue
            if not (0 < min(a.width, a.height) <= 1080 and max(a.width, a.height) <= 1920):
                fail(i, "FIXTURE_DIMENSIONS_NOT_SUPPORTED")
                continue
            area = _shape(row, a.width, a.height)
            if b is None:
                fail(i, "MISSING_OUTPUT_FRAME")
                continue
            at, bt = _time(a), _time(b)
            if at is not None and bt is not None:
                max_pts_difference = max(max_pts_difference, abs(at-bt))
            if at is None or bt is None:
                fail(i, "MISSING_DISPLAY_PTS")
            elif (last_a is not None and at <= last_a) or (last_b is not None and bt <= last_b):
                fail(i, "NONINCREASING_DISPLAY_PTS")
            elif abs(at - bt) > PTS_TOLERANCE:
                fail(i, "DISPLAY_PTS_MISMATCH")
            last_a, last_b = at, bt
            if (a.width, a.height) != (b.width, b.height):
                fail(i, "DIMENSION_MISMATCH")
                continue
            if b.format.name != "yuv420p":
                fail(i, "UNSUPPORTED_OUTPUT_PIXEL_FORMAT")
                continue
            if not area.any():
                continue
            decoded = b.to_ndarray(format="rgb24")[area]
            high = int(decoded.max())
            worst_rgb = high if worst_rgb is None else max(worst_rgb, high)
            checked_frames += 1
            checked_pixels += len(decoded)
            if high > BLACK_TOLERANCE:
                fail(i, "REVIEWED_REGION_NOT_SOLID_BLACK")

    if not checked_frames:
        fail(None, "NO_REVIEWED_SENSITIVE_PIXELS_CHECKED")
    return {
        "kind": "synthetic_fixture_output_verification", "source_sha256": expected_hash,
        "passed": failure_count == 0, "source_frames": source_frames, "output_frames": output_frames,
        "reviewed_frames": len(review), "checked_sensitive_frames": checked_frames,
        "checked_sensitive_pixels": checked_pixels, "max_reviewed_rgb_channel": worst_rgb,
        "rgb_black_tolerance": BLACK_TOLERANCE,
        "max_pts_difference_ms": float(max_pts_difference * 1000),
        "pts_tolerance_ms": float(PTS_TOLERANCE * 1000), "output_sha256": _sha(redacted),
        "failure_count": failure_count, "failures_first_20": problems, "limitations": LIMITATIONS,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--redacted", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if not 1 <= args.review.stat().st_size <= 8 * 1024 * 1024:
            raise ValueError("REVIEW_DOCUMENT_SIZE_NOT_SUPPORTED")
        truth = json.loads(args.review.read_text(encoding="utf-8-sig"))
        report = verify_fixture_output(args.source, args.redacted, truth)
    except (OSError, ValueError, TypeError, av.FFmpegError):
        # A decoder or file error may embed a confidential path; report no traceback.
        print(json.dumps({"kind": "synthetic_fixture_output_verification", "passed": False,
                          "error": "INVALID_INPUT_OR_UNVERIFIABLE", "limitations": LIMITATIONS}))
        return 1
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
