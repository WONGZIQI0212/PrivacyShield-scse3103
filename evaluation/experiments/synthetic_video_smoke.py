"""Exercise the studio upload API on verified synthetic fixtures, never the metric registry."""
from __future__ import annotations

import argparse
import json
import math
import time
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

API = "/api/v1"
LOCAL_BASE_URL = "https://localhost"
LOCAL_ORIGIN = "http://localhost:5173"
REPO_ROOT = Path(__file__).resolve().parents[2]
CATEGORIES = ("ADDRESS", "PHONE", "UNCERTAIN")
SCAN_KEYS = (
    "completed_with_candidates", "completed_empty", "low_quality",
    "skipped", "failed", "rules_fallback", "unscanned_intervals",
)
METHODS = ("format_only", "rules", "ml_only", "hybrid")
ENGINES = ("rapidocr", "easyocr")
WARNINGS = (
    "FIXED_SAMPLES_NO_TRACKING", "MODEL_UNAVAILABLE", "OCR_INFERENCE_FAILED",
    "FRAME_DROPPED", "OCR_WARNING",
)
ERROR_CODES = (
    "MODEL_UNAVAILABLE", "DECODER_FAILED", "INVALID_VIDEO", "FILE_TOO_LARGE",
    "STORAGE_FULL", "JOB_BUSY", "JOB_NOT_FOUND", "SESSION_REQUIRED", "BAD_ORIGIN",
)
LIMITATIONS = [
    "Synthetic upload/review smoke only; not held-out, training, real-world accuracy, or live latency.",
    "The app uses one-second fixed sampling without tracking; between-sample or first-frame coverage is unknown.",
    "Detection start times are video sample times; they are not wall-clock latency or ground-truth matches.",
    "Mask counts are preview candidates only. No protected media was rendered or verified.",
    "Phone fields contain literal XXX placeholders; not a numeric-phone positive test.",
]


def _error(response, fallback):
    try:
        value = response.json().get("error") or {}
        code = value.get("code")
        return code if code in ERROR_CODES else fallback
    except (ValueError, AttributeError, TypeError):
        return fallback


def _summary(job):
    analysis = job["analysis"]
    counts = {name: analysis[name] for name in SCAN_KEYS}
    if any(type(value) is not int or value < 0 for value in counts.values()):
        raise ValueError("INVALID_SCAN_COUNTS")
    detections = job["detections"]
    by_category = Counter(d["category"] for d in detections)
    starts = {
        name: sorted({d["start_ms"] for d in detections if d["category"] == name})
        for name in CATEGORIES
    }
    return {
        "scan_counts": counts,
        "requested_method": "hybrid",
        "methods_used": sorted(set(analysis["methods_used"]).intersection(METHODS)),
        "ocr_engines_used": sorted(set(analysis["engines_used"]).intersection(ENGINES)),
        "warnings": sorted(set(analysis["warnings"]).intersection(WARNINGS)),
        "candidate_counts": {name: by_category[name] for name in CATEGORIES},
        "candidate_sample_starts_ms": starts,
        "preview_mask_count": len(job["masks"]),
        "review_interval_count": len(job["review_intervals"]),
    }


def run_clip(client, entry, job_timeout, *, clock=time.monotonic, pause=time.sleep):
    start = clock()
    deadline = start + job_timeout
    row = {
        "clip_id": entry.clip_id, "case": entry.case, "sha256": entry.sha256,
        "label_variant": entry.label_variant,
        "status": "failed", "error_code": None, "observations": None, "deleted": None,
    }
    job_url = None
    stage = "UPLOAD_FAILED"
    try:
        with entry.path.open("rb") as stream:
            response = client.post(f"{API}/jobs", files={"file": ("fixture.mp4", stream, "video/mp4")})
        if response.status_code != 201:
            row["error_code"] = _error(response, stage)
        else:
            key = str(UUID(response.json()["job_id"]))
            job_url = f"{API}/jobs/{key}"
            stage = "POLL_FAILED"
            while clock() < deadline:
                response = client.get(job_url)
                if response.status_code != 200:
                    row["error_code"] = _error(response, stage)
                    break
                job = response.json()
                if job["status"] == "review_required":
                    row["observations"] = _summary(job)
                    row["status"] = "review_required"
                    break
                if job["status"] == "failed":
                    row["error_code"] = _error(response, "ANALYSIS_FAILED")
                    break
                if job["status"] not in {"queued", "validating", "analyzing"}:
                    row["error_code"] = "UNEXPECTED_JOB_STATUS"
                    break
                pause(min(0.20, max(0.0, deadline - clock())))
            else:
                row["status"] = "timed_out"
                row["error_code"] = "JOB_TIMEOUT"
    except Exception:
        # Errors may include private paths/text. Retain only the operation code.
        row["error_code"] = stage
    finally:
        row["elapsed_wall_ms"] = round((clock() - start) * 1000)
        if job_url is not None:
            try:
                row["deleted"] = client.delete(job_url).status_code == 204
            except Exception:
                row["deleted"] = False
    return row


def run_batch(client, entries, job_timeout, *, clock=time.monotonic, pause=time.sleep, on_clip=None):
    try:
        response = client.get(f"{API}/health")
        health = response.json() if response.status_code == 200 else {}
        session_ok = client.get(f"{API}/session").status_code == 200
    except Exception:
        health, session_ok = {}, False
    ready = {name: health.get(name) is True for name in
             ("rapidocr_ready", "easyocr_ready", "ml_ready", "ffmpeg_ready")}
    rows = []
    for entry in entries:
        if session_ok:
            rows.append(run_clip(client, entry, job_timeout, clock=clock, pause=pause))
        else:
            rows.append({
                "clip_id": entry.clip_id, "case": entry.case, "sha256": entry.sha256,
                "label_variant": entry.label_variant, "status": "not_run",
                "error_code": "SESSION_SETUP_FAILED", "observations": None,
                "elapsed_wall_ms": None, "deleted": None,
            })
        if on_clip is not None:
            on_clip(rows[-1])
    return {
        "schema_version": 1, "purpose": "synthetic_studio_video_upload_smoke",
        "readiness": ready, "job_timeout_seconds": job_timeout, "selected_clip_count": len(rows),
        "job_status_counts": dict(Counter(row["status"] for row in rows)),
        "clips": rows, "limitations": LIMITATIONS,
        "held_out_metrics": None, "rendered_leakage_metrics": None, "numeric_phone_metrics": None,
    }


def report_path_allowed(output: Path, repo: Path = REPO_ROOT) -> bool:
    """Prevent accidentally publishing a smoke result to the official registry."""
    resolved = output.resolve()
    return (not resolved.is_relative_to(repo)
            or resolved.is_relative_to(repo / "evaluation" / "private"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--progress", type=Path,
                        help="Optional new private JSONL file, flushed after each finished or failed clip.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--clip-id", action="append", help="Repeat for each clip; defaults to all.")
    mode.add_argument("--all", action="store_true", help="Run all verified clips.")
    parser.add_argument("--job-timeout", type=float, default=60,
                        help="Upload/poll deadline in seconds per job; cleanup may take longer.")
    args = parser.parse_args(argv)
    if not math.isfinite(args.job_timeout) or not 1 <= args.job_timeout <= 360:
        parser.error("--job-timeout must be finite and between 1 and 360 seconds")
    target = args.output.resolve()
    if not report_path_allowed(target):
        parser.error("--output must be outside the repo or under evaluation/private")
    if target.exists():
        parser.error("--output already exists (refusing to overwrite)")
    progress = args.progress.resolve() if args.progress is not None else None
    if progress is not None and (progress == target or progress.exists() or not report_path_allowed(progress)):
        parser.error("--progress must be a different new report outside the repo or under evaluation/private")

    from evaluation.data.synthetic_video import load_batch
    from backend.app.main import create_app
    from fastapi.testclient import TestClient

    try:
        entries = load_batch(args.input)
    except (OSError, ValueError):
        parser.error("verified synthetic batch import failed")
    if args.clip_id:
        wanted = set(args.clip_id)
        if len(wanted) != len(args.clip_id) or not wanted <= {entry.clip_id for entry in entries}:
            parser.error("unknown or duplicate --clip-id")
        entries = tuple(entry for entry in entries if entry.clip_id in wanted)
    if not entries:
        parser.error("no verified synthetic clips selected")
    with ExitStack() as stack:
        log = None
        if progress is not None:
            progress.parent.mkdir(parents=True, exist_ok=True)
            log = stack.enter_context(progress.open("x", encoding="utf-8", buffering=1))

        def checkpoint(row):
            if log is not None:
                log.write(json.dumps(row, allow_nan=False) + "\n")
                log.flush()

        private = stack.enter_context(TemporaryDirectory(prefix="privacyshield-synthetic-upload-"))
        client = stack.enter_context(TestClient(
            create_app(root=Path(private)), base_url=LOCAL_BASE_URL, headers={"Origin": LOCAL_ORIGIN},
        ))
        report = run_batch(client, entries, args.job_timeout, on_clip=checkpoint)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return int(any(row["status"] != "review_required" or row["deleted"] is not True
                   for row in report["clips"]))


if __name__ == "__main__":
    raise SystemExit(main())
