"""Small separately scoped generated carrier and cadence regressions; never held-out evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

import av
import cv2
import numpy as np

from backend.app.video.ingest import decoded, inspect_video, oriented
from evaluation.experiments.synthetic_video_smoke import report_path_allowed
from evaluation.experiments.synthetic_visibility import fixed_grid_indices

FPS = 30
FRAME_COUNT = 70  # 0, 1, 2 seconds are scheduled in the normal upload.
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Clip:
    clip_id: str
    case: str
    path: Path
    sha256: str
    label_variant: str = "generated_carrier_v1"


SCENES = ("envelope_flash", "screen_pair_cut", "invoice_shadow_cut")


def _point(canvas, text, origin, scale=.65, ink=(28, 31, 34), thickness=1):
    cv2.putText(canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX, scale, ink,
                thickness, cv2.LINE_AA)


def _card(canvas, x, y, carrier, alt=False, shadow=False):
    body = np.zeros((144, 370, 3), dtype=np.uint8)
    body[:] = (199, 177, 148) if shadow else (246, 241, 236)
    cv2.rectangle(body, (0, 0), (369, 143), (104, 106, 108), 2)
    for yy in (36, 117):
        cv2.line(body, (13, yy), (355, yy), (125, 126, 132), 1)
    _point(body, carrier, (14, 26), .58)
    _point(body, "PENERIMA" if alt else "RECIPIENT ADDRESS", (14, 60), .54, thickness=1)
    value = "No. 34, Lorong Simulasi 6" if alt else "No. 84, Jalan Ujian 2"
    _point(body, value, (14, 89), .75, thickness=2)
    width, height = cv2.getTextSize(value, cv2.FONT_HERSHEY_SIMPLEX, .75, 2)[0]
    _point(body, "SAMPLE / TEST ONLY", (15, 134), .44)
    canvas[y:y+144, x:x+370] = body
    return [x+12, y+87-height, width+4, height+9]


def _scene(name, frame):
    img = np.full((520, 920, 3), (68, 73, 80), dtype=np.uint8)
    cv2.line(img, (0, 448), (919, 448), (76, 82, 92), 2)
    boxes = []
    if name == "envelope_flash":
        if 12 <= frame < 21:
            x = 136 + (frame-12) * 18
            y = 220 - (frame-12) * 3
            cv2.rectangle(img, (x-24, y-23), (x+391, y+173), (168, 179, 204), -1)
            cv2.line(img, (x+382, y+151), (x+390, y+36), (133, 137, 167), 2)
            boxes.append(_card(img, x, y, "DEMO POSTAL ENVELOPE"))
    elif name == "screen_pair_cut":
        if 25 <= frame < 49:
            # Two independently rendered carrier surfaces in the same frame.
            cv2.rectangle(img, (42, 120), (470, 391), (123, 140, 149), -1)
            cv2.rectangle(img, (489, 72), (887, 454), (138, 151, 163), -1)
            boxes.extend([_card(img, 65, 175, "DESKTOP DEMO"),
                          _card(img, 505, 197, "MOBILE DEMO", alt=True)])
        elif frame >= 49:
            img[:] = (91, 78, 66)  # hard scene cut to a separate blank slate
    elif name == "invoice_shadow_cut":
        if frame < 36:
            y = 141 + max(0, frame-26) * 13
            boxes.append(_card(img, 260, y, "DEMO INVOICE", shadow=True))
        if 45 <= frame < 54:
            cv2.rectangle(img, (254, 280), (620, 425), (110, 105, 107), -1)
            _point(img, "ORDER ID: 20260134", (270, 350), .83, ink=(241, 241, 241))
    else:
        raise ValueError("UNKNOWN_GENERATED_SCENE")
    return img, boxes


def generate(name, path):
    truths = []
    with av.open(str(path), "w") as container:
        stream = container.add_stream("libx264", rate=FPS)
        stream.width, stream.height, stream.pix_fmt = 920, 520, "yuv420p"
        stream.options = {"crf": "20", "threads": "1", "preset": "ultrafast"}
        for i in range(FRAME_COUNT):
            img, labels = _scene(name, i)
            truths.append(labels)
            frame = av.VideoFrame.from_ndarray(img, format="bgr24")
            frame.pts, frame.time_base = i, Fraction(1, FPS)
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return truths


def cadence(path, labels):
    probe = inspect_video(path, "mp4")
    if len(probe.times) != FRAME_COUNT or len(labels) != FRAME_COUNT:
        raise ValueError("GENERATED_TIMELINE_CHANGED")
    grid = fixed_grid_indices(probe.times, probe.video.duration_ms)
    positive = {i for i, row in enumerate(labels) if row}
    groups = []
    for i in sorted(positive):
        if not groups or i != groups[-1][-1] + 1:
            groups.append([])
        groups[-1].append(i)
    return {
        "actual_grid_frames": sorted(grid),
        "sampled_positive_frames": sorted(positive & grid),
        "sampled_negative_frames": sorted(grid - positive),
        "uncovered_positive_frame_count": len(positive - grid),
        "positive_windows": [
            {"start_ms": probe.times[chunk[0]], "last_frame_ms": probe.times[chunk[-1]],
             "has_grid_sample": bool(set(chunk) & grid)} for chunk in groups
        ],
    }


def frame_spots(clip, labels, indices, engine):
    from backend.app.ai import scan_frame
    from backend.app.ai.types import BoundingBox, FrameMeta
    from evaluation.experiments.metrics import match_frame

    probe = inspect_video(clip.path, "mp4")
    rows = []
    for i, source in decoded(clip.path, probe, lambda: False):
        if i not in indices:
            continue
        meta = FrameMeta(probe.times[i], probe.video.width, probe.video.height,
                         i, True, round(source.pts * source.time_base * 1000))
        result = scan_frame(oriented(source, probe.angle), meta, engine, "hybrid")
        expected = [{"category": "ADDRESS", "box": dict(zip(("x", "y", "width", "height"), q))}
                    for q in labels[i]]
        confirmed = [{"category": "ADDRESS", "box": {
            k: getattr(d.box, k) for k in ("x", "y", "width", "height")
        }} for d in result.detections if result.metadata.status == "completed" and d.category == "ADDRESS"]
        scores = match_frame(expected, confirmed)
        hints = [d.box for d in result.detections if d.category == "UNCERTAIN"
                 and d.proposed_category in {"ADDRESS", None}]
        rows.append({
            "frame": i, "time_ms": probe.times[i], "address_value_count": len(expected),
            "status": result.metadata.status, "actual_method": result.metadata.actual_method,
            "fallback_used": result.metadata.fallback_used,
            "confirmed_counts": {key: scores[key] for key in ("tp", "fp", "fn")},
            "uncertain_address_candidates": len(hints),
            "target_values_with_uncertain_overlap": sum(
                any(BoundingBox(*q).iou(box) >= .5 for box in hints) for q in labels[i]
            ),
        })
    if len(rows) != len(indices):
        raise ValueError("MISSING_GENERATED_SPOTS")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--models", type=Path, default=ROOT / "models")
    parser.add_argument("--run-ocr", action="store_true",
                        help="Also run genuine local CPU OCR on six annotated spots and the studio API.")
    args = parser.parse_args(argv)
    path = args.output.resolve()
    if path.exists() or not report_path_allowed(path):
        parser.error("report must be new and outside the repo or under evaluation/private")
    report = {"schema_version": 1, "partition": "generated_carrier_cadence_only", "clips": [],
              "actual_cpu_ocr": args.run_ocr, "studio_upload": None,
              "limitations": [
                  "Programmatically generated overhead cards, not real camera recordings.",
                  "This run is separate from the frozen 40 and seven plus three address probes.",
                  "Cadence predicates and spot OCR measure different units; no live latency, tracking, or rendered mask verification.",
              ]}
    with TemporaryDirectory(prefix="privacyshield-carrier-cadence-") as directory:
        root = Path(directory)
        clips, labels = [], {}
        for name in SCENES:
            media = root / (name + ".mp4")
            labels[name] = generate(name, media)
            sha = hashlib.sha256(media.read_bytes()).hexdigest()
            clips.append(Clip(name, name, media, sha))
            report["clips"].append({"case": name, "sha256": sha, **cadence(media, labels[name]),
                                    "ocr_spots": None})
        if args.run_ocr:
            from backend.app.ai.ocr import load_ocr_engine
            from backend.app.main import create_app
            from fastapi.testclient import TestClient
            from evaluation.experiments.synthetic_video_smoke import LOCAL_BASE_URL, LOCAL_ORIGIN, run_batch

            rapid = load_ocr_engine("rapidocr", args.models, cpu_only=True)
            for clip, data, indices in zip(clips, report["clips"], ({0, 16}, {30, 60}, {15, 49})):
                data["ocr_spots"] = frame_spots(clip, labels[clip.clip_id], indices, rapid)
            with TestClient(create_app(root=root / "studio", engines={"rapidocr": rapid}),
                            base_url=LOCAL_BASE_URL, headers={"Origin": LOCAL_ORIGIN}) as client:
                report["studio_upload"] = run_batch(client, clips, 60)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, allow_nan=False, indent=2)
        handle.write("\n")
    return int(report["studio_upload"] is not None and any(
        row["status"] != "review_required" or row["deleted"] is not True
        for row in report["studio_upload"]["clips"]
    ))


if __name__ == "__main__":
    raise SystemExit(main())
