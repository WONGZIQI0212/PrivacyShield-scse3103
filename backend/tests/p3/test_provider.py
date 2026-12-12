"""Provider checks. Only the injected engine is synthetic. Media, API and storage are real."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event
import time
from uuid import uuid4

import av
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.ai.types import BoundingBox, OCRToken
from backend.app.main import create_app
from backend.app.video.ingest import inspect_video
from scripts.design_clip import generate

API = "/api/v1"
ORIGIN = "http://127.0.0.1:5173"
BASE = "https://127.0.0.1"


class Engine:
    engine_id = "rapidocr"

    def __init__(self):
        self.mode = "phone"
        self.entered, self.pause = Event(), Event()
        self.times = set()

    def read(self, image, meta, roi=None):
        self.times.add(meta.time_ms)
        self.entered.set()
        if self.pause.is_set():
            self.pause.wait(.01)
            for _ in range(300):
                if not self.pause.is_set():
                    break
                time.sleep(.02)
        if self.mode == "fail":
            raise RuntimeError("private text must not escape")
        if self.mode == "empty":
            return []
        return [OCRToken("test", "Tel: 012-345 6789", .25 if self.mode == "weak" else .99,
                         BoundingBox(12, 15, 110, 30), meta, self.engine_id)]


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("PRIVACYSHIELD_MODEL_DIR", str(tmp_path / "absent"))
    engine = Engine()
    app = create_app(tmp_path / "private", {"rapidocr": engine})
    video = tmp_path / "sample.mp4"
    generate(video)
    with TestClient(app, base_url=BASE, headers={"origin": ORIGIN}) as c:
        response = c.get(API + "/session")
        assert response.json() == {"session_ready": True}
        assert all(k in response.headers["set-cookie"].lower() for k in ("httponly", "secure", "samesite=strict"))
        try:
            yield c, engine, video.read_bytes(), app.state.store
        finally:
            engine.pause.clear()


def upload(c, raw, hints=None, name="sample.mp4"):
    return c.post(API + "/jobs", files={"file": (name, raw, "video/mp4")},
                  data={"capture_events": json.dumps(hints or [])})


def wait(c, url):
    for _ in range(200):
        job = c.get(url).json()
        if job["status"] in ("review_required", "failed"):
            assert job["status"] == "review_required", job.get("error")
            return job
        time.sleep(.02)
    pytest.fail("Job did not finish")


def completed(ctx):
    c, _, raw, _ = ctx
    result = upload(c, raw)
    assert result.status_code == 201, result.text
    url = API + "/jobs/" + result.json()["job_id"]
    return url, wait(c, url)


def payload(job):
    return dict(revision=job["revision"], review_complete=True,
                detection_reviews=[dict(detection_id=d["detection_id"], decision="accepted")
                                   for d in job["detections"]],
                masks=[{**m, "review_status": "accepted"} for m in job["masks"]],
                resolved_interval_ids=[i["interval_id"] for i in job["review_intervals"]])


def test_health_session_and_origin(ctx):
    c, _, raw, _ = ctx
    health = c.get(API + "/health").json()
    assert health["contract_version"] == 3 and health["rapidocr_ready"] and not health["ml_ready"]
    assert c.post(API + "/jobs", headers={"origin": "https://other.invalid"}).status_code == 403
    c.cookies.clear()
    assert upload(c, raw).status_code == 401
    manifest = c.get(API + "/evaluation/manifest").json()
    assert len(manifest["artifacts"]) == 9 and all(a["artifact_id"] is None for a in manifest["artifacts"])
    assert c.get(API + "/evaluation/artifacts/missing").status_code == 404


def test_ingest_rejects_spoofs_bad_events_and_empty_media(ctx):
    c, _, raw, store = ctx
    for data, name in [(b"", "x.mp4"), (raw, "x.webm"), (raw[:250], "x.mp4"), (raw, "x.txt")]:
        assert upload(c, data, name=name).status_code in (415, 422)
    event = dict(event_id=str(uuid4()), category="PHONE", proposed_category="PHONE",
                 recording_time_ms=5000, frame_seq=3, confidence=.9)
    assert upload(c, raw, [event]).status_code == 422
    assert upload(c, raw, [{**event, "private": "do not echo"}]).status_code == 422
    assert c.post(API + "/jobs", headers={"content-length": "220000000"}).status_code == 413
    assert not list(store.root.glob("*.media"))


def test_worker_full_scan_range_session_and_cancel(ctx):
    c, engine, raw, store = ctx
    event = dict(event_id=str(uuid4()), category="PHONE", proposed_category="PHONE",
                 recording_time_ms=500, frame_seq=3, confidence=.9)
    response = upload(c, raw, [event], name="../../outside.mp4")
    url = API + "/jobs/" + response.json()["job_id"]
    job = wait(c, url)
    assert engine.times == {0, 500, 1000, 2000, 3000}
    assert job["progress"] == 1 and job["analysis"]["rules_fallback"] == 5
    assert job["analysis"]["completed_with_candidates"] == 5
    assert "012-345" not in json.dumps(job) and "private_association" not in json.dumps(job)
    assert job["masks"][0]["end_ms"] == 500
    assert job["masks"][-1]["end_ms"] == job["video"]["duration_ms"]
    part = c.get(url + "/source", headers={"range": "bytes=0-15"})
    assert part.status_code == 206 and part.content == raw[:16]
    assert part.headers["cache-control"] == "no-store"
    assert c.get(url + "/source", headers={"range": "bytes=999999999-"}).status_code == 416
    c.get(API + "/session")
    original = c.cookies.get("ps_session")
    assert c.get(url).status_code == 200
    c.cookies.clear()
    c.get(API + "/session")
    for suffix in ("", "/source", "/export"):
        assert c.get(url + suffix).status_code == 404
    assert c.delete(url).status_code == 404
    c.cookies.clear()
    c.cookies.set("ps_session", original)
    assert c.delete(url).status_code == 204
    assert c.get(url).status_code == 404 and not list(store.root.glob("*.media"))


@pytest.mark.parametrize("mode,field", [("weak", "low_quality"), ("empty", "completed_empty"), ("fail", "failed")])
def test_scan_failure_is_not_negative(ctx, mode, field):
    c, engine, _, _ = ctx
    engine.mode = mode
    url, job = completed(ctx)
    assert job["analysis"][field] == 4
    assert "private text" not in json.dumps(job)
    if mode != "empty":
        assert job["review_intervals"]
        bad = {**payload(job), "resolved_interval_ids": []}
        assert c.put(url + "/review", json=bad).status_code == 422
    if mode == "weak":
        assert all(m["category"] is None for m in job["masks"])
    assert c.put(url + "/review", json=payload(job)).status_code == 200


def test_review_validation_atomicity_and_export_gate(ctx):
    c, _, _, store = ctx
    url, job = completed(ctx)
    review = payload(job)
    for bad in ({**review, "masks": []}, {**review, "detection_reviews": []},
                {**review, "resolved_interval_ids": [str(uuid4())]}):
        assert c.put(url + "/review", json=bad).status_code == 422
    for field, value in (("strength", 3), ("end_ms", 999999), ("track_id", str(uuid4()))):
        bad = payload(job)
        bad["masks"][0][field] = value
        assert c.put(url + "/review", json=bad).status_code == 422
    bad = json.loads(json.dumps(review))
    bad["masks"][0]["keyframes"][0]["box"]["x"] = 9999
    assert c.put(url + "/review", json=bad).status_code == 422
    assert c.get(url).json()["revision"] == 0
    with ThreadPoolExecutor(2) as pool:
        statuses = list(pool.map(lambda _: c.put(url + "/review", json=review).status_code, range(2)))
    assert sorted(statuses) == [200, 409]
    assert c.get(url).json()["review_complete"]
    assert c.post(url + "/render", json={"revision": 1}).status_code == 409
    assert c.get(url + "/export").status_code == 409
    with store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 4


def test_busy_cancel_and_cleanup(ctx):
    c, engine, raw, store = ctx
    engine.pause.set()
    first = upload(c, raw).json()["job_id"]
    assert engine.entered.wait(5)
    second = upload(c, raw).json()["job_id"]
    assert upload(c, raw).status_code == 429
    for key in [second, first]:
        assert c.delete(API + "/jobs/" + key).status_code == 204
    engine.pause.clear()
    for _ in range(150):
        if not list(store.root.glob("*.media")):
            break
        time.sleep(.02)
    assert not list(store.root.glob("*.media"))
    assert c.get(API + "/jobs/" + first).status_code == 404


def test_restart_and_expiry(ctx):
    c, _, _, store = ctx
    url, job = completed(ctx)
    orphan = store.media(uuid4())
    orphan.write_bytes(b"orphan")
    key = job["job_id"]
    with store.connect() as db:
        db.execute("UPDATE jobs SET payload=? WHERE id=?", (json.dumps({**job, "status":"analyzing"}), key))
    store.cleanup(restart=True)
    assert not orphan.exists() and c.get(url).json()["status"] == "failed"
    with store.connect() as db:
        db.execute("UPDATE jobs SET expires=0")
    assert c.get(url).status_code == 404
    assert store.cleanup() == [key]
    assert not store.media(key).exists()


def test_camera_uses_same_engine_and_rejects_replays(ctx):
    c, _, _, _ = ctx
    jpeg = cv2.imencode(".jpg", np.full((120, 200, 3), 255, np.uint8))[1]
    with c.websocket_connect("wss://127.0.0.1/api/v1/live", headers={"origin": ORIGIN}) as ws:
        ws.send_json(dict(type="hello", contract_version=3, client_id=str(uuid4()), width=200, height=120))
        message = dict(type="frame", seq=1, captured_monotonic_ms=12.5,
                       jpeg_base64=base64.b64encode(jpeg).decode())
        ws.send_json(message)
        result = ws.receive_json()
        assert result["detections"][0]["category"] == "PHONE" and "012-345" not in json.dumps(result)
        ws.send_json(message)
        assert ws.receive_json()["error"]["code"] == "CAMERA_FRAME_INVALID"


def test_webm_decode(tmp_path):
    path = tmp_path / "browser.webm"
    with av.open(str(path), "w") as output:
        stream = output.add_stream("libvpx", rate=10)
        stream.width, stream.height, stream.pix_fmt = 160, 120, "yuv420p"
        for _ in range(10):
            frame = av.VideoFrame.from_ndarray(np.zeros((120,160,3),np.uint8), format="bgr24")
            output.mux(stream.encode(frame))
        output.mux(stream.encode())
    probe = inspect_video(path, "webm")
    assert probe.video.duration_ms == 1000
