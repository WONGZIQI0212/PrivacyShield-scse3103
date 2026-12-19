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
    assert c.post(url + "/render", json={"revision": 0}).status_code == 409
    assert c.post(url + "/render", json={"revision": 1}).status_code == 202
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
        ws.send_json(dict(message, seq=2, captured_monotonic_ms=10))
        assert ws.receive_json()["scan"]["coverage"] == "unscanned"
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


def render_and_wait(c, url, revision):
    response = c.post(url+"/render", json={"revision": revision})
    assert response.status_code == 202, response.text
    for _ in range(400):
        job = c.get(url).json()
        if job["status"] not in ("rendering", "verifying"):
            return job
        time.sleep(.03)
    pytest.fail("Render timeout")


def test_output_roundtrip(ctx):
    c, engine, _, store = ctx
    url, job = completed(ctx)
    assert job["tracks"] and "baseline" not in job
    assert c.post(url+"/render", json={"revision": 0}).status_code == 409
    assert c.put(url+"/review", json=payload(job)).status_code == 200
    engine.mode = "empty"
    checked = render_and_wait(c, url, 1)
    assert checked["status"] == "ready_for_confirmation", checked["error"]
    assert checked["verification"]["checked_frame_count"] >= 4
    assert c.get(url+"/export").status_code == 409
    assert c.post(url+"/confirm", json=dict(revision=1, confirm_reviewed=False)).status_code == 422
    assert c.post(url+"/confirm", json=dict(revision=1, confirm_reviewed=True)).status_code == 200
    assert c.get(url+"/export", headers={"range": "bytes=0-7"}).status_code == 206
    assert c.get(url+"/export").content == c.get(url+"/rendered-preview").content
    report = c.get(url+"/report").json()
    assert report["user_confirmed"] and report["counts"]["applied_masks"] == 4
    assert "012-345" not in json.dumps(report)
    path = store.media(job["job_id"], ".mp4")
    with av.open(str(path)) as video:
        frames = [f.to_ndarray(format="bgr24") for f in video.decode(video=0)]
        assert len(frames) == 40 and all(f[20:40, 20:100].mean() < 5 for f in frames)
    path.write_bytes(b"changed")
    assert c.get(url+"/export").status_code == 409
    assert c.delete(url).status_code == 204 and not path.exists()


def test_known_gap_requires_correction(ctx):
    c, engine, *_ = ctx
    url, job = completed(ctx)
    review = json.loads(json.dumps(payload(job)))
    review["masks"][0]["keyframes"][0]["box"]["width"] = 2
    assert c.put(url+"/review", json=review).status_code == 200
    engine.mode = "empty"
    checked = render_and_wait(c, url, 1)
    assert checked["status"] == "verification_review"
    issue = checked["verification"]["issues"][0]
    assert issue["reason"] == "mask_gap"
    body = dict(revision=1, issue_ids=[issue["issue_id"]], note="test")
    assert c.post(url+"/verification/resolve", json=dict(body, action="dismiss_false_positive")).status_code == 422
    assert c.post(url+"/verification/resolve", json=dict(body, action="re_edit")).status_code == 200
    assert c.get(url+"/rendered-preview").status_code == 409
    assert c.put(url+"/review", json=dict(payload(job), revision=2)).status_code == 200
    assert render_and_wait(c, url, 3)["status"] == "ready_for_confirmation"


def test_residual_and_specific_disposition(ctx):
    c, *_ = ctx
    url, job = completed(ctx)
    assert c.put(url+"/review", json=payload(job)).status_code == 200
    checked = render_and_wait(c, url, 1)
    issues = checked["verification"]["issues"]
    assert len(issues) > 1 and checked["status"] == "verification_review"
    body = dict(revision=1, issue_ids=[issues[0]["issue_id"]], action="dismiss_false_positive")
    assert c.post(url+"/verification/resolve", json=body).status_code == 422
    assert c.post(url+"/verification/resolve", json=dict(body, note="Staged false alarm")).status_code == 200
    second = render_and_wait(c, url, 2)
    assert sum(i["resolved"] for i in second["verification"]["issues"]) == 1
    assert c.get(url+"/export").status_code == 409
    assert c.get(url+"/report").json()["counts"]["reviewed_false_positives"] == 1


def test_failed_verification(ctx):
    c, engine, _, store = ctx
    url, job = completed(ctx)
    assert c.put(url+"/review", json=payload(job)).status_code == 200
    engine.mode = "fail"
    checked = render_and_wait(c, url, 1)
    assert checked["verification"]["status"] == "failed"
    assert c.get(url+"/export").status_code == 409
    assert not list(store.root.glob("*.mp4"))


def test_adaptive_and_fixed2(ctx):
    c, engine, raw, store = ctx
    for mode in ("adaptive", "fixed2"):
        engine.times.clear()
        result = c.post(API+"/jobs?sampling="+mode, files={"file": ("test.mp4", raw)})
        url = API+"/jobs/"+result.json()["job_id"]
        job = wait(c, url)
        times = sorted(engine.times) + [4000]
        assert max(b-a for a, b in zip(times, times[1:])) <= 1000
        assert len(times) == 9 if mode == "fixed2" else len(times) >= 5
        assert job["tracks"]


def test_audio_and_vfr(ctx, tmp_path):
    from fractions import Fraction
    c, engine, _, store = ctx
    engine.mode = "empty"
    path = tmp_path/"audio.mp4"
    with av.open(str(path), "w") as out:
        video = out.add_stream("libx264", rate=10)
        video.width, video.height = 320, 180
        video.pix_fmt = "yuv420p"
        video.codec_context.time_base = Fraction(1, 1000)
        sound = out.add_stream("aac", rate=48000)
        sound.layout = "mono"
        for i in range(10):
            frame = av.VideoFrame.from_ndarray(np.full((180, 320, 3), 130, np.uint8), format="bgr24")
            frame.pts, frame.time_base = i*100+(20 if i == 3 else 0), Fraction(1, 1000)
            out.mux(video.encode(frame))
            tone = np.sin(np.arange(4800)*2*np.pi*440/48000).astype(np.float32)
            audio = av.AudioFrame.from_ndarray(tone[None, :], format="fltp", layout="mono")
            audio.sample_rate, audio.pts, audio.time_base = 48000, i*4800, Fraction(1, 48000)
            out.mux(sound.encode(audio))
        out.mux(video.encode())
        out.mux(sound.encode())
    url = API+"/jobs/"+upload(c, path.read_bytes()).json()["job_id"]
    job = wait(c, url)
    assert job["video"]["variable_frame_rate"]
    assert c.put(url+"/review", json=payload(job)).status_code == 200
    result = render_and_wait(c, url, 1)
    assert result["status"] == "ready_for_confirmation", result["error"]
    assert result["video"]["audio_preservation"] == "preserved"
    with av.open(str(store.media(job["job_id"], ".mp4"))) as output:
        assert sum(f.samples for f in output.decode(audio=0)) >= 48000


def test_styles_and_interpolation():
    from backend.app.api.models import Mask
    from backend.app.video.output import box_at, protect
    mask = Mask(mask_id=uuid4(), source_detection_id=None, track_id=None,
                category=None, proposed_category=None, style="solid", strength=1,
                start_ms=10, end_ms=110, review_status="edited",
                keyframes=[dict(time_ms=t, source="user", box=dict(x=x, y=0, width=20, height=20))
                           for t, x in [(10, 0), (90, 40)]])
    assert not box_at(mask, 9) and not box_at(mask, 110)
    assert box_at(mask, 50).x == 20 and box_at(mask, 109).x == 40
    for style in ("solid", "blur", "pixelate"):
        mask.style = style
        frame = np.random.default_rng(1).integers(0, 255, (20, 60, 3), dtype=np.uint8)
        original = frame.copy()
        protect(frame, [mask], 50)
        assert np.array_equal(original[:, :20], frame[:, :20])
        assert not np.array_equal(original[:, 20:40], frame[:, 20:40])


def test_artifact_roundtrip_and_validation(tmp_path):
    import hashlib
    from backend.app.api.artifacts import snapshot
    row = dict(experiment_id="sampling_ablation", artifact_id="test_v1", dataset_version="fixture",
               status="complete", created_at="2026-12-13T00:00:00Z")
    metric = dict(tp=0, fp=0, fn=0, precision_denominator=0, recall_denominator=0,
                  precision=None, recall=None, f1=None)
    data = dict(**row, schema_version=3, split_manifest_hash="a"*64, frozen_configuration_hash="b"*64,
                method_versions={"sampling": "fixture"}, evaluation_partition="synthetic_validation",
                partition_counts=dict(synthetic_train=0, synthetic_validation=1, synthetic_test=0,
                                      recorded_validation=0, recorded_final_test=0),
                machine=dict(cpu="fixture", os="Windows", ram_gb=8, gpu_used=False),
                dataset_composition={}, configuration={}, selection=None, calibration=None, ocr_benchmarks=[],
                tracking_results={}, sampling_results={}, verification_results={}, cross_validation=[],
                protocol=dict(unit="frame_instance", iou_threshold=None, uncertainty_policy="review", seed=42),
                metrics={"test": metric}, comparisons={}, latency_ms={}, memory_mb={}, slices={},
                sanitized_failures=[], limitations=[])
    path = tmp_path/"test_v1.json"

    def publish_fixture():
        path.write_text(json.dumps(data))
        row["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        (tmp_path/"manifest.json").write_text(json.dumps(dict(schema_version=3, split_manifest_hash="a"*64,
                                                              experiments=[row])))

    publish_fixture()
    with TestClient(create_app(tmp_path/"private", {}, artifacts=tmp_path), base_url=BASE) as c:
        assert c.get(API+"/evaluation/artifacts/test_v1").json()["metrics"]["test"]["precision"] is None
        path.write_text("{}")
        assert c.get(API+"/evaluation/artifacts/test_v1").status_code == 200
        with pytest.raises(ValueError):
            snapshot(tmp_path)
    metric["precision"] = 0
    publish_fixture()
    with pytest.raises(ValueError):
        snapshot(tmp_path)
    metric["precision"] = None
    data["limitations"] = ["Tel: 012-345 6789"]
    publish_fixture()
    with pytest.raises(ValueError):
        snapshot(tmp_path)


def test_motion_and_association():
    from backend.app.api.models import Box
    from backend.app.ai.types import AssociationHint
    from backend.app.video.tracking import movement, cost
    prev = np.zeros((180, 320), np.uint8)
    cv2.putText(prev, "LABEL", (48, 95), cv2.FONT_HERSHEY_SIMPLEX, 1.2, 255, 2)
    initial = Box(x=40, y=50, width=140, height=60)
    next_frame = cv2.warpAffine(prev, np.float32([[1, 0, 6], [0, 1, -3]]), (320, 180))
    moved = movement(prev, next_frame, initial)
    assert abs(moved.x-46) <= 1 and abs(moved.y-47) <= 1
    old = AssociationHint("a", "label", [], .9)
    new = AssociationHint("b", "other", [], .9)
    assert cost(initial, moved, old, old, True) is not None
    assert cost(initial, moved, old, new, False) is None
    assert cost(initial, moved, old, None, True) is None


def test_encoder_failure_cleans_files(ctx, monkeypatch):
    from backend.app.video import output
    c, _, _, store = ctx
    url, job = completed(ctx)
    def broken(job, source, temp, *args):
        temp.write_bytes(b"partial")
        raise OSError("simulated failure")
    monkeypatch.setattr(output, "encode", broken)
    assert c.put(url+"/review", json=payload(job)).status_code == 200
    assert render_and_wait(c, url, 1)["error"]["code"] == "RENDER_FAILED"
    assert not list(store.root.glob("*.part"))
    assert c.get(url+"/rendered-preview").status_code == 409


def test_adaptive_retry_budget():
    from types import SimpleNamespace
    from backend.app.video.sampling import Scheduler
    job = SimpleNamespace(sampling="adaptive", capture_events=[])
    scheduler = Scheduler(job, list(range(0, 2000, 100)))
    gray = np.zeros((100, 100), dtype=np.uint8)
    assert scheduler.step(gray, 0, False)[0] == "max_gap"
    assert scheduler.step(gray, 300, True)[0] == "retry"
    assert scheduler.step(gray, 600, True)[0] == "retry"
    assert scheduler.step(gray, 900, True)[0] is None
    assert scheduler.step(gray, 1000, True)[0] == "max_gap"
    assert scheduler.step(255-gray, 1300, False) == ("cut", True)


def test_https_shell_and_origin(tmp_path, monkeypatch):
    from backend.app import main
    origin = "https://phone.test:8443"
    monkeypatch.setenv("PRIVACYSHIELD_HTTPS_ORIGIN", origin)
    monkeypatch.setattr(main, "ROOT", tmp_path)
    dist = tmp_path/"frontend/dist"
    dist.mkdir(parents=True)
    (dist/"index.html").write_text("shell")
    with TestClient(create_app(tmp_path/"private", {}), base_url=origin) as c:
        for path in ("/", "/lab", "/camera", f"/jobs/{uuid4()}/review"):
            assert c.get(path).text == "shell"
        assert c.get(API+"/session").status_code == 200
        assert c.get(API+"/health", headers={"origin": ORIGIN}).status_code == 403
        assert c.get("/private/jobs.sqlite").status_code == 404


def test_unseen_flash_blocks_export_even_if_analysis_empty(ctx, tmp_path):
    from scripts.benchmark_p3 import generate as generate_fixture, CASES
    c, engine, _, _ = ctx
    clip = tmp_path/"flashes.mp4"
    generate_fixture(clip, CASES["flashes"])
    original = engine.read

    def brief(image, meta, roi=None):
        if 100 <= meta.time_ms < 500:
            return original(image, meta, roi)
        return []

    engine.read = brief
    url = API+"/jobs/"+upload(c, clip.read_bytes()).json()["job_id"]
    job = wait(c, url)
    assert not job["detections"]
    assert c.put(url+"/review", json=payload(job)).status_code == 200
    checked = render_and_wait(c, url, 1)
    assert checked["status"] == "verification_review"
    assert checked["verification"]["issues"][0]["start_ms"] == 100
    assert c.get(url+"/export").status_code == 409


def test_accepts_above_1080p_and_persists_edited_mask_size_to_output(ctx, tmp_path):
    large = tmp_path/"large.mp4"
    with av.open(str(large), "w", format="mp4") as out:
        stream = out.add_stream("libx264", rate=10)
        stream.width, stream.height, stream.pix_fmt = 2048, 1200, "yuv420p"
        frame = av.VideoFrame.from_ndarray(np.full((1200, 2048, 3), 240, np.uint8), format="bgr24")
        for _ in range(10):
            out.mux(stream.encode(frame))
        out.mux(stream.encode())
    assert inspect_video(large, "mp4").video.width == 2048

    c, engine, _, store = ctx
    url, job = completed(ctx)
    review = json.loads(json.dumps(payload(job)))
    edited = {"x": 0, "y": 0, "width": 200, "height": 80}
    for m in review["masks"]:
        m["review_status"] = "edited"
        for k in m["keyframes"]:
            k["box"] = edited
            k["source"] = "user"
    for r in review["detection_reviews"]:
        r["decision"] = "edited"
    assert c.put(url+"/review", json=review).status_code == 200
    saved = c.get(url).json()
    assert saved["masks"][0]["keyframes"][0]["box"] == edited
    engine.mode = "empty"
    checked = render_and_wait(c, url, saved["revision"])
    assert checked["status"] == "ready_for_confirmation", checked["error"]
    assert c.post(url+"/confirm", json=dict(revision=saved["revision"], confirm_reviewed=True)).status_code == 200
    path = store.media(job["job_id"], ".mp4")
    with av.open(str(path)) as video:
        frames = [f.to_ndarray(format="bgr24") for f in video.decode(video=0)]
        assert all(f[0:80, 0:200].mean() < 5 for f in frames)
