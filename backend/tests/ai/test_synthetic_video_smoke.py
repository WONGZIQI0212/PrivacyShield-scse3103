import json
from pathlib import Path
from types import SimpleNamespace

from evaluation.experiments.synthetic_video_smoke import run_batch


class Response:
    def __init__(self, status, body=None):
        self.status_code = status
        self.value = body

    def json(self):
        return self.value


class Client:
    job = "/api/v1/jobs/01234567-1234-4123-8123-012345678901"

    def __init__(self, queue=(), upload_status=201, session_status=200, delete_status=204):
        self.queue = list(queue)
        self.upload_status = upload_status
        self.session_status = session_status
        self.delete_status = delete_status
        self.calls = []

    def get(self, path):
        self.calls.append(("GET", path))
        if path.endswith("/health"):
            return Response(200, {"rapidocr_ready": True, "secret": "private"})
        if path.endswith("/session"):
            return Response(self.session_status, {})
        assert path == self.job
        return Response(200, self.queue.pop(0) if self.queue else {"status": "queued"})

    def post(self, path, *, files):
        self.calls.append(("POST", path))
        name, handle, mime = files["file"]
        assert (name, mime) == ("fixture.mp4", "video/mp4")
        assert handle.read(1) == b"x"
        if self.upload_status != 201:
            return Response(self.upload_status, {"error": {"code": "MODEL_UNAVAILABLE",
                                                          "message": "private OCR cache path"}})
        return Response(201, {"job_id": self.job.rsplit("/", 1)[1]})

    def delete(self, path):
        self.calls.append(("DELETE", path))
        return Response(self.delete_status)


def _entries(tmp_path):
    path = tmp_path / "private-original-clip.mp4"
    path.write_bytes(b"x")
    return [SimpleNamespace(clip_id=key, path=Path(path), case="full_edge_exit_return",
                            label_variant=key, sha256="2" * 64) for key in ("34", "41")]


def _clock():
    state = [0.0]

    def pause(seconds):
        state[0] += seconds

    return {"clock": lambda: state[0], "pause": pause}


def _review():
    return {
        "status": "review_required",
        "analysis": {
            "completed_with_candidates": 1, "completed_empty": 3, "low_quality": 2,
            "skipped": 3, "failed": 2, "rules_fallback": 1, "unscanned_intervals": 0,
            "methods_used": ["hybrid", "rules", "private"],
            "engines_used": ["rapidocr"],
            "warnings": ["FIXED_SAMPLES_NO_TRACKING", "private error detail"],
        },
        "detections": [
            {"category": "ADDRESS", "start_ms": 6000, "text": "secret raw OCR"},
            {"category": "ADDRESS", "start_ms": 6000},
            {"category": "UNCERTAIN", "start_ms": 3000},
        ],
        "masks": [{"private": "raw mask data"}],
        "review_intervals": [{}, {}],
    }


def test_records_review_and_sanitizes(tmp_path):
    client = Client([{"status": "analyzing"}, _review()])
    report = run_batch(client, _entries(tmp_path)[:1], 2, **_clock())
    row, = report["clips"]
    data = row["observations"]
    assert row["status"] == "review_required"
    assert row["deleted"] is True
    assert data["scan_counts"]["low_quality"] == 2
    assert data["scan_counts"]["rules_fallback"] == 1
    assert data["methods_used"] == ["hybrid", "rules"]
    assert data["candidate_sample_starts_ms"]["ADDRESS"] == [6000]
    assert data["candidate_counts"] == {"ADDRESS": 2, "PHONE": 0, "UNCERTAIN": 1}
    assert data["preview_mask_count"] == 1
    assert data["warnings"] == ["FIXED_SAMPLES_NO_TRACKING"]
    assert "private" not in json.dumps(report)
    assert "secret" not in json.dumps(report)
    assert client.calls[-1] == ("DELETE", client.job)


def test_timeout_cancels_and_keeps_every_selection(tmp_path):
    client = Client()
    report = run_batch(client, _entries(tmp_path), 1, **_clock())
    assert report["job_status_counts"] == {"timed_out": 2}
    assert [row["clip_id"] for row in report["clips"]] == ["34", "41"]
    assert all(row["observations"] is None and row["deleted"] is True for row in report["clips"])
    assert client.calls.count(("DELETE", client.job)) == 2


def test_upload_failure_does_not_fabricate_zero_metrics(tmp_path):
    report = run_batch(Client(upload_status=503), _entries(tmp_path), 2, **_clock())
    assert all(row["observations"] is None and row["error_code"] == "MODEL_UNAVAILABLE"
               and row["deleted"] is None for row in report["clips"])


def test_session_failure_keeps_rows_and_stops_upload(tmp_path):
    client = Client(session_status=403)
    report = run_batch(client, _entries(tmp_path), 2, **_clock())
    assert report["job_status_counts"] == {"not_run": 2}
    assert all(row["observations"] is None for row in report["clips"])
    assert [method for method, _ in client.calls] == ["GET", "GET"]


def test_real_job_failure_and_cleanup_failure_are_visible(tmp_path):
    client = Client([{"status": "failed", "error": {"code": "DECODER_FAILED"}}], delete_status=500)
    report = run_batch(client, _entries(tmp_path)[:1], 2, **_clock())
    row, = report["clips"]
    assert row["status"] == "failed"
    assert row["error_code"] == "DECODER_FAILED"
    assert row["deleted"] is False
    assert row["observations"] is None

def test_progress_contains_completed_and_failed_rows(tmp_path):
    from evaluation.experiments.synthetic_video_smoke import report_path_allowed
    rows = []
    report = run_batch(Client([_review()]), _entries(tmp_path), 1, on_clip=rows.append, **_clock())
    assert [row["status"] for row in rows] == ["review_required", "timed_out"]
    assert rows == report["clips"]
    assert report["held_out_metrics"] is report["rendered_leakage_metrics"] is None
    repo = tmp_path.resolve()
    assert not report_path_allowed(repo / "evaluation/artifacts/manifest.json", repo)
    assert report_path_allowed(repo / "evaluation/private/smoke.json", repo)
