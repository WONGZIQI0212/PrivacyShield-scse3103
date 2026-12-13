"""PrivacyShield Design API. Run a single ASGI worker from the repository root."""
import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
from threading import BoundedSemaphore
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import TypeAdapter, UUID4, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ai.ml.infer import load_model, ModelUnavailable
from .ai.ocr import load_ocr_engine, OCRModelError
from .api.live import live
from .api.models import CaptureEvent, Created, Error, Failure, Health, Job, Review, Saved, Session
from .api.review import apply_review
from .storage.store import Store, TTL
from .video.ingest import MAX_BYTES, InvalidMedia, inspect_video
from .video.worker import Worker

ROOT = Path(__file__).resolve().parents[2]
API = "/api/v1"
COOKIE = "ps_session"
DEV_ORIGINS = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1")
               for port in (5173, 8000)}


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.error = Error(code=code, message=message, retryable=status in (429, 503))

    def response(self):
        return JSONResponse({"error": self.error.model_dump(mode="json")}, status_code=self.status,
                            headers={"Cache-Control": "no-store"})


def load_engines():
    engines = {}
    for name in ("rapidocr", "easyocr"):
        try:
            engines[name] = load_ocr_engine(name, ROOT / "models")
        except (OCRModelError, ImportError, OSError, KeyError, ValueError):
            continue
    return engines


def stage(source, path, suffix):
    size = 0
    with path.open("xb") as out:
        while data := source.read(1024 * 1024):
            size += len(data)
            if size > MAX_BYTES:
                raise InvalidMedia("FILE_TOO_LARGE", 413)
            out.write(data)
    return inspect_video(path, suffix)


def create_app(root=None, engines=None, origins=None):
    private = Path(root or ROOT / "backend/private")
    origins = set(origins or DEV_ORIGINS)
    events_type = TypeAdapter(list[CaptureEvent])

    @asynccontextmanager
    async def lifespan(app):
        state = app.state
        state.store = Store(private)
        state.store.cleanup(restart=True)
        loaded = engines if engines is not None else load_engines()
        state.worker = Worker(state.store, loaded.get("rapidocr") or loaded.get("easyocr"))
        state.origins = origins
        state.live_slots = BoundedSemaphore(4)
        try:
            load_model(Path(os.environ.get("PRIVACYSHIELD_MODEL_DIR", ROOT / "models/ml")))
            ml = True
        except ModelUnavailable:
            ml = False
        cli = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
        easy, rapid = "easyocr" in loaded, "rapidocr" in loaded
        state.health = Health(status="ready" if all((easy, rapid, ml, cli)) else "degraded",
                              easyocr_ready=easy, rapidocr_ready=rapid, ml_ready=ml, ffmpeg_ready=cli)

        async def reap():
            while True:
                await asyncio.sleep(60)
                for key in await run_in_threadpool(state.store.cleanup):
                    state.worker.cancel(key)

        cleaner = asyncio.create_task(reap())
        try:
            yield
        finally:
            cleaner.cancel()
            with suppress(asyncio.CancelledError):
                await cleaner
            await run_in_threadpool(state.worker.close)

    app = FastAPI(title="PrivacyShield Design", version="3.0.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, responses={"default": {"model": Failure}})
    state = app.state
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.exception_handler(Problem)
    async def problem(request, exc):
        return exc.response()

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return Problem(exc.status_code, "INVALID_REQUEST", "Request unavailable.").response()

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return Problem(422, "INVALID_MASK" if request.url.path.endswith("/review") else "INVALID_REQUEST",
                       "Check the request fields.").response()

    @app.middleware("http")
    async def policy(request: Request, call_next):
        origin = request.headers.get("origin")
        if ((origin and origin not in origins) or
                (request.method not in ("HEAD", "GET") and origin not in origins)
                or request.headers.get("sec-fetch-site") == "cross-site"):
            return Problem(403, "SESSION_REQUIRED", "Use the local application.").response()
        if request.url.path.startswith(API + "/jobs"):
            request.state.owner = state.store.owner(request.cookies.get(COOKIE))
            if not request.state.owner:
                return Problem(401, "SESSION_REQUIRED", "Start a local session.").response()
        if request.method in ("POST", "PUT"):
            limit = MAX_BYTES + 65536 if request.url.path == API + "/jobs" else 4 * 1024 * 1024
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 10 or int(size) > limit or "transfer-encoding" in request.headers:
                return Problem(413, "FILE_TOO_LARGE", "A bounded request body is required.").response()
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get(API + "/health")
    def health() -> Health:
        return state.health

    @app.get(API + "/session")
    def session(request: Request, response: Response) -> Session:
        token = state.store.session(request.cookies.get(COOKIE))
        response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="strict",
                            path=API, max_age=TTL)
        return Session()

    def owned(request, job_id):
        job = state.store.get(job_id, request.state.owner)
        if not job:
            raise Problem(404, "JOB_NOT_FOUND", "Job unavailable or expired.")
        return job

    @app.post(API + "/jobs", status_code=201, openapi_extra={"requestBody": {
        "required": True, "content": {"multipart/form-data": {"schema": {
            "type": "object", "required": ["file"], "properties": {
                "file": {"type": "string", "format": "binary"},
                "capture_events": {"type": "string", "description": "JSON list of up to 120 CaptureEvent values"}
            }}}}}})
    async def upload(request: Request) -> Created:
        if not state.worker.engine:
            raise Problem(503, "MODEL_UNAVAILABLE", "Cache a CPU OCR engine first.")
        if not state.worker.slots.acquire(blocking=False):
            raise Problem(429, "JOB_BUSY", "One active and one waiting job are allowed.")
        key = uuid4()
        submitted = False
        try:
            size = int(request.headers["content-length"])
            if shutil.disk_usage(private).free < 2 * size + 16 * 1024 * 1024:
                raise Problem(507, "STORAGE_FULL", "Insufficient private staging space.")
            async with request.form(max_files=1, max_fields=1, max_part_size=65536) as form:
                file = form.get("file")
                if not isinstance(file, UploadFile) or set(form) - {"file", "capture_events"}:
                    raise InvalidMedia()
                suffix = Path(file.filename or "").suffix.lower().lstrip(".")
                hints = events_type.validate_json(form.get("capture_events", "[]"))
                if len(hints) > 120 or len({h.event_id for h in hints}) != len(hints):
                    raise InvalidMedia()
                probe = await run_in_threadpool(stage, file.file, state.store.media(key), suffix)
            if any(h.recording_time_ms > probe.video.duration_ms or
                   (h.category != "UNCERTAIN" and h.category != h.proposed_category) for h in hints):
                raise InvalidMedia()
            now = datetime.now(timezone.utc)
            job = Job(job_id=key, video=probe.video, capture_events=hints,
                      created_at=now, expires_at=now + timedelta(seconds=TTL))
            state.store.create(job, request.state.owner)
            state.worker.start(job, probe)
            submitted = True
            return Created(job_id=key)
        except InvalidMedia as exc:
            raise Problem(exc.status, exc.code, "Check the video format, limits and timestamps.")
        except (ValidationError, HTTPException):
            raise Problem(422, "INVALID_VIDEO", "Check the recording and capture hints.")
        except OSError:
            raise Problem(507, "STORAGE_FULL", "Unable to stage the video.")
        finally:
            if not submitted:
                state.worker.slots.release()
                state.store.unlink(key)

    @app.get(API + "/jobs/{job_id}")
    def poll(request: Request, job_id: UUID4) -> Job:
        return owned(request, job_id)

    @app.get(API + "/jobs/{job_id}/source", response_class=FileResponse)
    def source(request: Request, job_id: UUID4):
        job = owned(request, job_id)
        path = state.store.media(job_id)
        if not path.is_file():
            raise Problem(404, "JOB_NOT_FOUND", "Source unavailable.")
        return FileResponse(path, media_type="video/" + job.video.container)

    @app.delete(API + "/jobs/{job_id}", status_code=204)
    def cancel(request: Request, job_id: UUID4):
        owned(request, job_id)
        state.worker.cancel(job_id)
        state.store.delete(job_id, request.state.owner)
        return Response(status_code=204)

    @app.put(API + "/jobs/{job_id}/review")
    def save_review(request: Request, job_id: UUID4, review: Review) -> Saved:
        job = owned(request, job_id)
        if job.status != "review_required":
            raise Problem(409, "INVALID_JOB_STATE", "Wait for analysis before saving.")
        conflict = Problem(409, "REVISION_CONFLICT", "Reload the latest saved review.")
        if review.revision != job.revision:
            raise conflict
        try:
            apply_review(job, review)
        except ValueError as exc:
            raise Problem(422, str(exc), "Check review decisions, intervals and mask bounds.")
        if not state.store.save(job, review):
            raise conflict
        return Saved(revision=job.revision, job=job)

    @app.post(API + "/jobs/{job_id}/render", status_code=409, response_model=Failure)
    @app.get(API + "/jobs/{job_id}/export", status_code=409, response_model=Failure)
    def blocked(request: Request, job_id: UUID4):
        owned(request, job_id)
        raise Problem(409, "REVIEW_REQUIRED", "Design preview only. Rendering and export are unavailable.")

    @app.get(API + "/evaluation/manifest")
    def manifest():
        registry = json.loads((ROOT / "evaluation/artifacts/manifest.json").read_text(encoding="utf-8"))
        if registry.get("schema_version") != 3 or any(
                item["status"] not in ("pending", "failed") or item["artifact_id"] is not None
                for item in registry["experiments"]):
            raise Problem(503, "ARTIFACT_NOT_FOUND", "Publication requires verified artifacts.")
        return {"schema_version": 3, "artifacts": [
            {k: row[k] for k in ("experiment_id", "status", "artifact_id", "created_at", "dataset_version")}
            for row in registry["experiments"]]}

    @app.get(API + "/evaluation/artifacts/{artifact_id}", status_code=404, response_model=Failure)
    def missing(artifact_id: str):
        raise Problem(404, "ARTIFACT_NOT_FOUND", "No measured artifact is published.")

    app.websocket(API + "/live")(live)
    return app


app = create_app()
