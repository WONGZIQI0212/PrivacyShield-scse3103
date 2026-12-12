"""Rebuild Design provider OpenAPI, WebSocket inputs and deterministic client examples."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.main import app
from backend.app.api.live import Frame, Hello
from backend.app.api.models import (
    Box, Detection, Error, Failure, Health, Interval, Job, Keyframe, Mask, Review, Video,
)
from backend.app.api.review import apply_review


def uid(n):
    return UUID(int=n, version=4)


def fixture():
    now = datetime(2026, 12, 13, tzinfo=timezone.utc)
    video = Video(width=960, height=240, duration_ms=1000, fps_nominal=10, variable_frame_rate=False,
                  has_audio=False, audio_preservation="not_present", container="webm",
                  video_codec="vp8", rotation_applied=True)
    box = Box(x=20, y=30, width=240, height=45)
    detection = Detection(detection_id=uid(2), category="UNCERTAIN", proposed_category=None,
                          confidence=.4, method="rules", box=box, start_ms=0, end_ms=1000, evidence=[])
    mask = Mask(mask_id=uid(3), source_detection_id=uid(2), track_id=None, category=None,
                proposed_category=None, style="solid", strength=1, start_ms=0, end_ms=1000,
                keyframes=[Keyframe(time_ms=0, box=box, source="detected")], review_status="unreviewed")
    gap = Interval(interval_id=uid(4), reason="uncertain_classification", start_ms=0,
                   end_ms=1000, related_detection_id=uid(2))
    job = Job(job_id=uid(1), status="review_required", progress=1, video=video,
              created_at=now, expires_at=now + timedelta(days=1),
              detections=[detection], masks=[mask], review_intervals=[gap])
    job.analysis.low_quality = 1
    job.analysis.rules_fallback = 1
    job.analysis.methods_used = ["rules"]
    job.analysis.engines_used = ["rapidocr"]
    job.analysis.warnings = ["MODEL_UNAVAILABLE"]
    request = Review(revision=0, review_complete=True, resolved_interval_ids=[uid(4)],
                     detection_reviews=[dict(detection_id=uid(2), decision="accepted", resolved_category=None)],
                     masks=[mask.model_copy(update={"review_status": "accepted"})])
    saved = apply_review(job.model_copy(deep=True), request)
    return dict(health=Health(status="degraded", easyocr_ready=False, rapidocr_ready=True,
                              ffmpeg_ready=False, ml_ready=False),
                job=job, review=request, saved=saved,
                conflict=Failure(error=Error(request_id=uid(5), code="REVISION_CONFLICT",
                                             message="Reload the latest saved review.")))


def export(check=False):
    outputs = {"contracts/openapi.json": app.openapi(),
               "contracts/hello.schema.json": Hello.model_json_schema(),
               "contracts/frame.schema.json": Frame.model_json_schema(),
               "fixtures/design.json": {k:v.model_dump(mode="json") for k,v in fixture().items()}}
    for name, obj in outputs.items():
        path = ROOT / "shared" / name
        expected = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        if check:
            if path.read_text(encoding="utf-8") != expected:
                raise SystemExit("Contract drift: " + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    export(parser.parse_args().check)
