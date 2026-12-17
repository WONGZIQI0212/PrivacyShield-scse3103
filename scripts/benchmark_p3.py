"""Synthetic development comparison only. No release scores, model fitting or manual corrections."""
import argparse
from collections import Counter
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

import av
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.ai.ocr import load_ocr_engine
from backend.app.api.models import StoredJob
from backend.app.storage.store import Store
from backend.app.video.analyze import analyze
from backend.app.video.ingest import inspect_video
from backend.app.video.output import box_at, produce, digest
from evaluation.experiments.metrics import metric

# Half-open intervals at 10 fps. Visible glyphs, excluding category cues, form ground truth.
CASES = {
    "cards": [
        (0, 10, "PHONE", "Tel: ", "012-345 6789", 1.15, 0),
        (10, 20, "ADDRESS", "Alamat: ", "No. 18 Jalan Contoh", 1.05, 0),
        (20, 30, "-", "Ref: ", "012-345 6789", 1.15, 0),
        (30, 40, "-", "", "RM 12.00", 1.15, 0)],
    "flashes": [
        (1, 5, "PHONE", "Tel: ", "012-345 6789", 1.05, 0),
        (13, 18, "ADDRESS", "Alamat: ", "No. 18 Jalan Contoh", .95, 0),
        (22, 27, "-", "Ref: ", "012-345 6789", 1.05, 0),
        (33, 38, "PHONE", "Tel: ", "013-456 7890", .68, 0)],
    "motion": [
        (3, 17, "PHONE", "Tel: ", "012-345 6789", 1.12, 8),
        (19, 25, "PHONE", "Tel: ", "012-345 6789", 1.12, 8),
        (26, 40, "ADDRESS", "Alamat: ", "No. 18 Jalan Contoh", .93, 6)],
}
SIZE = (640, 240)


def generate(path, events):
    labels = []
    with av.open(str(path), "w", format="mp4") as out:
        stream = out.add_stream("libx264", rate=10)
        stream.width, stream.height = SIZE
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "15", "threads": "1"}
        for i in range(40):
            image = np.full(SIZE[::-1], 245, np.uint8)
            truth = np.zeros_like(image)
            kind, event = "-", None
            for k, (a, b, category, cue, value, scale, dx) in enumerate(events):
                if not a <= i < b:
                    continue
                kind, event = category, k
                x = 30+(i-a)*dx
                y = 130+(i-a)*2 if dx else 130
                font = cv2.FONT_HERSHEY_SIMPLEX
                cv2.putText(image, cue, (x, y), font, scale, 15, 2, cv2.LINE_AA)
                x += cv2.getTextSize(cue, font, scale, 2)[0][0] if cue else 0
                cv2.putText(image, value, (x, y), font, scale, 15, 2, cv2.LINE_AA)
                if kind != "-":
                    cv2.putText(truth, value, (x, y), font, scale, 255, 2, cv2.LINE_AA)
                    assert not truth[:, -1].any()
            labels.append((kind, event, np.where(truth > 128)))
            out.mux(stream.encode(av.VideoFrame.from_ndarray(image, format="gray")))
        out.mux(stream.encode())
    return labels


def score(job, output, labels):
    counts = Counter()
    events = {}
    hits = set()
    negative_hits = 0
    pixels = 0
    with av.open(str(output)) as src:
        for i, frame in enumerate(src.decode(video=0)):
            kind, event, coords = labels[i]
            t = i*100
            active = [(m.category, b) for m in job.masks if (b := box_at(m, t))]
            pixels += sum(b.width*b.height for _, b in active)
            if kind == "-":
                negative_hits += bool(active)
                counts["fp"] += len(active)
                continue
            y, x = coords
            correct = any(c == kind and np.mean((x >= b.x) & (x < b.x+b.width) &
                          (y >= b.y) & (y < b.y+b.height)) >= .5 for c, b in active)
            counts["tp" if correct else "fn"] += 1
            counts["fp"] += len(active)-int(correct)
            if correct:
                hits.add(event)
            # Black fill on a light background. Check every labelled core glyph pixel after H.264.
            protected = np.all(frame.to_ndarray(format="gray")[coords] < 10)
            # Dark glyphs alone are not evidence. Require mask geometry as well.
            union = np.zeros(len(x), bool)
            for _, b in active:
                union |= (x >= b.x) & (x < b.x+b.width) & (y >= b.y) & (y < b.y+b.height)
            protected = bool(protected and union.all())
            counts["fully_covered"] += int(protected)
            counts[kind] += 1
            counts[kind+"_covered"] += int(protected)
            events[event] = events.get(event, True) and protected
    assert i+1 == len(labels)
    return dict(tp=counts["tp"], fp=counts["fp"], fn=counts["fn"], fully_covered=counts["fully_covered"],
                phone=counts["PHONE"], phone_covered=counts["PHONE_covered"],
                address=counts["ADDRESS"], address_covered=counts["ADDRESS_covered"],
                events=len(events), detected_events=len(hits), covered_events=sum(events.values()),
                masked_negative_frames=negative_hits, mask_pixels=pixels)


def run(store, engine, name, mode):
    key = uuid4()
    path = store.media(key)
    labels = generate(path, CASES[name])
    probe = inspect_video(path, "mp4")
    now = datetime.now(timezone.utc)
    job = StoredJob(job_id=key, video=probe.video, created_at=now, expires_at=now+timedelta(hours=1),
                    sampling=mode)
    owner = store.owner(store.session(None))
    store.create(job, owner)
    start = perf_counter()
    analyze(job, path, probe, engine, store.save, lambda: False)
    assert job.status == "review_required" and job.analysis.methods_used == ["hybrid"]
    assert not (job.analysis.failed or job.analysis.rules_fallback)
    # Isolated worker harness. Render proposals as-is without granting export or simulating user approval.
    produce(job, store, engine, lambda: False)
    elapsed = perf_counter()-start
    assert job.verification.status in ("passed", "needs_review")
    counts = score(job, store.media(key, ".mp4"), labels)
    return dict(clip=name, sha256=digest(path), counts=counts, seconds=round(elapsed, 2),
                scans=len(job.scans), reasons=dict(Counter(job.scans.values())),
                tracks=len(job.tracks), gaps=sum(len(tr.gap_interval_ids) for tr in job.tracks),
                verify_scans=job.verification.checked_frame_count, gate=job.verification.status,
                residuals=len(job.verification.issues), versions=job.versions)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--modes", nargs="+", choices=["fixed", "adaptive", "fixed2"], default=["fixed","adaptive"])
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new results filename")
    engine = load_ocr_engine("rapidocr", ROOT/"models")
    results = {"fixture_sha256": digest(Path(__file__)), "model_sha256": digest(ROOT/"models/ml/classifier.joblib"),
               "ocr_manifest_sha256": digest(ROOT/"models/manifest.json"),
               "source": {p.name: digest(p) for p in sorted((ROOT/"backend/app/video").glob("*.py"))},
               "runs": {}}
    with TemporaryDirectory() as tmp:
        store = Store(Path(tmp))
        for mode in args.modes:
            rows = []
            total = Counter()
            for name in CASES:
                row = run(store, engine, name, mode)
                rows.append(row)
                total.update(row["counts"])
                print(mode, name, row["counts"], row["gate"], row["seconds"], flush=True)
            summary = metric(total["tp"], total["fp"], total["fn"])
            results["runs"][mode] = dict(rows=rows, total=dict(total), metrics=summary)
            args.output.write_text(json.dumps(results, indent=2)+"\n", encoding="utf-8")
            print(summary, flush=True)


if __name__ == "__main__":
    main()
