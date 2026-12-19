"""Exercise the real CPU engine with a generated clip. No private inputs or mocked APIs."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

import av
import cv2
import numpy as np
from fastapi.testclient import TestClient
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.main import API, create_app
from scripts.design_clip import CARDS, FPS, SIZE, generate


def webm(path):
    """VP8 is decodable in the browser. Keep the original MP4 comparison separate."""
    with av.open(str(path), "w") as out:
        stream = out.add_stream("libvpx", rate=FPS)
        stream.width, stream.height = SIZE
        stream.pix_fmt = "yuv420p"
        for _, text, _ in CARDS:
            image = np.full((SIZE[1], SIZE[0], 3), 255, np.uint8)
            cv2.putText(image, text, (35, 145), cv2.FONT_HERSHEY_SIMPLEX, 1.65,
                        (0, 0, 0), 3, cv2.LINE_AA)
            for _ in range(FPS):
                out.mux(stream.encode(av.VideoFrame.from_ndarray(image, format="bgr24")))
        out.mux(stream.encode())


def check_api(app, path, sampling="fixed"):
    generate(path)
    with TestClient(app, base_url="https://localhost", headers={"Origin": "http://localhost:5173"}) as c:
        health = c.get(API + "/health").json()
        assert health["rapidocr_ready"] and health["ml_ready"], "Run scripts/prepare_design.py first"
        assert c.get(API + "/session").status_code == 200
        start = monotonic()
        response = c.post(API + "/jobs", params={"sampling": sampling}, files={"file": ("sample.mp4", path.read_bytes(), "video/mp4")})
        assert response.status_code == 201, response.text
        url = API + "/jobs/" + response.json()["job_id"]
        while monotonic() - start < 180:
            job = c.get(url).json()
            if job["status"] in ("review_required", "failed"):
                break
            sleep(.5)
        assert job["status"] == "review_required", job["error"]
        a = job["analysis"]
        assert a["methods_used"] == ["hybrid"] and a["rules_fallback"] == 0
        count = a["completed_with_candidates"] + a["completed_empty"]
        assert count == 4 if sampling == "fixed" else count >= 4
        from collections import Counter
        with app.state.store.connect() as db:
            row = db.execute("SELECT payload FROM jobs WHERE id=?", (job["job_id"],)).fetchone()
        print("Scan reasons", dict(Counter(json.loads(row[0])["scans"].values())))
        assert job["masks"] and "012-345" not in json.dumps(job)
        assert c.get(url + "/source", headers={"Range": "bytes=0-9"}).status_code == 206
        draft = dict(revision=0, review_complete=False, detection_reviews=[],
                     masks=job["masks"], resolved_interval_ids=[])
        assert c.put(url + "/review", json=draft).status_code == 200
        assert c.get(url).json()["revision"] == 1
        assert c.put(url + "/review", json=draft).status_code == 409
        assert c.get(url + "/export").status_code == 409
        review = dict(revision=1, review_complete=True,
                      detection_reviews=[dict(detection_id=d["detection_id"], decision="accepted")
                                         for d in job["detections"]],
                      masks=[{**m, "review_status": "accepted"} for m in job["masks"]],
                      resolved_interval_ids=[i["interval_id"] for i in job["review_intervals"]])
        assert c.put(url + "/review", json=review).status_code == 200
        assert c.post(url + "/render", json={"revision": 2}).status_code == 202
        deadline = monotonic()+240
        while monotonic() < deadline:
            rendered = c.get(url).json()
            if rendered["status"] not in ("rendering", "verifying"):
                break
            sleep(.25)
        print("Output", rendered["status"], rendered["error"], rendered["verification"])
        assert rendered["status"] == "ready_for_confirmation"
        assert c.get(url + "/export").status_code == 409
        assert c.get(url + "/rendered-preview").status_code == 200
        assert c.post(url + "/confirm", json=dict(revision=2, confirm_reviewed=True)).status_code == 200
        assert c.get(url + "/export").status_code == 200
        print("Timing (ms)", c.get(url + "/report").json()["processing_ms"])
        assert c.delete(url).status_code == 204
        assert c.get(url).status_code == 404
        elapsed = round(monotonic()-start, 2)
        capture = cv2.VideoCapture(str(path))
        try:
            ok, frame = capture.read()
            assert ok
        finally:
            capture.release()
        encoded = base64.b64encode(cv2.imencode(".jpg", frame)[1]).decode()
        with c.websocket_connect("wss://localhost/api/v1/live",
                                 headers={"origin": "http://localhost:5173"}) as ws:
            ws.send_json(dict(type="hello", contract_version=3, client_id=str(uuid4()),
                              width=SIZE[0], height=SIZE[1]))
            ws.send_json(dict(type="frame", seq=1, captured_monotonic_ms=1, jpeg_base64=encoded))
            live = ws.receive_json()
            assert live["scan"]["actual_method"] == "hybrid" and live["scan"]["status"] == "completed"
            assert "012-345" not in json.dumps(live) and "private_association" not in json.dumps(live)
            assert any(d["category"] == "PHONE" for d in live["detections"])
        print(json.dumps({"elapsed_s": elapsed, "analysis": a, "live_status": live["scan"]["status"],
                          "categories": [d["category"] for d in job["detections"]],
                          "saved_revision": 2, "cancelled": True}, indent=2))


def check_browser(app, path):
    webm(path)
    config = uvicorn.Config(app, host="127.0.0.1", port=0, access_log=False,
                            ws_max_size=1500000, ws_max_queue=1, log_level="warning")
    server = uvicorn.Server(config)
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(1200):
            if server.started:
                break
            if not thread.is_alive():
                raise RuntimeError("Provider failed to start")
            sleep(.1)
        if not server.started:
            raise TimeoutError("Backend startup timed out")
        port = server.servers[0].sockets[0].getsockname()[1]
        subprocess.run(["node", "scripts/provider-smoke.mjs", str(port), str(path)],
                       cwd=ROOT / "frontend", check=True, timeout=240)
    finally:
        server.should_exit = True
        thread.join(timeout=45)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--sampling", choices=["fixed", "fixed2", "adaptive"], default="fixed")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        origins = {"http://127.0.0.1:15173"} if args.browser else None
        service = create_app(root / "private", origins=origins)
        if args.browser:
            check_browser(service, root / "cards.webm")
        else:
            check_api(service, root / "cards.mp4", args.sampling)
