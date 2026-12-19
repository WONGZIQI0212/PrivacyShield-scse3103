"""Compile local Studio receipts without exposing source media, text or personal paths."""
from collections import Counter
import csv
from pathlib import Path
import json
import statistics

from evaluation.data.synthetic_video import load_batch

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "evaluation/private/p1-cycle-dec17"


def lines(file):
    return [json.loads(line) for line in file.read_text().splitlines() if line.strip()]


def paired_events(run):
    for scenario in range(20):
        pair = [json.loads((run / f"event-{scenario:02d}-{n}/verified.json").read_text())
                for n in (0, 1)]
        a, b = pair
        assert a["source_hash"] == b["source_hash"]
        assert len(a["events"]) == len(b["events"]) == 2
        for j, (left, right) in enumerate(zip(a["events"], b["events"])):
            assert all(left[k] == right[k] for k in ("start_ms", "end_ms", "frames"))
            for row, event in zip(pair, (left, right)):
                assert row["source_cleanup"] and row["live_assets_unchanged"]
                assert row["mask_coordinates_in_source"] and row["no_private_association_serialized"]
                yield dict(
                    fixture_id=f"brief-{scenario:02d}", language=row["language"],
                    source="controlled synthetic", scenario="entry" if not j else "re-entry",
                    expected="ADDRESS", sampling="motion" if row["hinted"] else "ordinary",
                    **event, review=row["job"], render_http=row["render"], export_http=row["export"],
                    rendered_exposure="unmeasured", acceptance="development only",
                    job_seconds=round(row["seconds"], 3),
                    all_sample_indices=" ".join(str(x["frame"]) for x in row["per_sample"]),
                    job_fp=sum(x["assessment"]["fp"] for x in row["per_sample"]),
                )


def video_rows(run, clips):
    attempts = lines(run / "clips.jsonl") + lines(run / "resume.jsonl")
    for retry in sorted(run.glob("retry-*.jsonl")):
        attempts += lines(retry)
    first = lines(run / "frames.jsonl")
    split = next((i for i, r in enumerate(first) if i and r["index"] == 0), len(first))
    attempts[0]["frames"] = first[:split]
    visibility = json.loads((run / "visibility.json").read_text())["rows"]
    assert {r["sha256"] for r in attempts} == {clip.sha256 for clip in clips}
    for clip in clips:
        history = [r for r in attempts if r["sha256"] == clip.sha256]
        row = history[-1]
        assert row["clip_id"] == clip.clip_id
        obs = row["observations"] or {}
        frames = row["frames"]
        spot = [p for p in visibility if p["clip_id"] == clip.clip_id]
        targets = [p for p in spot if p["kind"] == "recipient_address"]
        on_grid = {f["index"] for f in frames}
        counts = Counter(d["category"] for f in frames for d in f["detections"])
        yield dict(
            fixture_id=clip.clip_id, source="AI-generated with synthetic overlay",
            language="unverified", scenario=clip.case, template=clip.label_variant,
            width=clip.width, height=clip.height, fps=clip.fps, frame_count=clip.decoded_frames,
            expected="sender/recipient address template; XXX phones excluded",
            source_phone=counts["PHONE"], source_address=counts["ADDRESS"],
            source_uncertain=counts["UNCERTAIN"], sample_count=len(frames),
            sample_indices=" ".join(str(f["index"]) for f in frames),
            sampling_failures=sum(f["status"] != "completed" for f in frames),
            fallback=obs.get("scan_counts", {}).get("rules_fallback"),
            spot_address_targets=len(targets),
            spot_not_sampled=sum(p["source_frame_index"] not in on_grid for p in targets),
            spot_direct_misses=sum(not p["auto_address_hit"] for p in targets) if targets else None,
            spot_direct_complete_review=sum(p["review_proposals_cover_target"] for p in targets) if targets else None,
            missed_fields="unknown without full labels", false_positives="unknown without full labels",
            review=row["status"], deleted=row["deleted"], export="unavailable",
            attempts=" ".join(r["status"] for r in history), elapsed_ms=row["elapsed_wall_ms"],
            acceptance="ineligible for recorded gate", quality="placeholder phones, realism unverified",
        )


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    clips = load_batch(Path.home() / "Downloads/PrivacyShield_Young_Creator_40_Verified")
    events = list(paired_events(RUN))
    videos = list(video_rows(RUN, clips))
    assert len(events) == 80 and len(videos) == 40
    write_csv(ROOT / "docs/P1_BRIEF_EVENTS_DEC17.csv", events)
    write_csv(ROOT / "docs/P1_VIDEO_MANIFEST_DEC17.csv", videos)
    print(Counter(v["review"] for v in videos))
    print(sum(v["sample_count"] for v in videos), statistics.median(v["elapsed_ms"] for v in videos))
    for mode in ("ordinary", "motion"):
        subset = [e for e in events if e["sampling"] == mode]
        print(mode, Counter(e["state"] for e in subset),
              Counter(e["delay_ms"] for e in subset), sum(e["frames"] for e in subset if e["state"] != "hit"))


if __name__ == "__main__":
    main()
