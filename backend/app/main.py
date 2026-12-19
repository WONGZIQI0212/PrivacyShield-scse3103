"""PrivacyShield Design API. Run a single ASGI worker from the repository root."""
import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path
import shutil
from threading import BoundedSemaphore
from time import monotonic
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

import av
from fastapi.staticfiles import StaticFiles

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
from .api.artifacts import Artifact, Manifest, snapshot
from .api.live import live
from .api.models import CaptureEvent, Created, Error, Failure, Health, Job, Review, Saved, Session
from .api.models import StoredJob, Verification, Revision, Resolution, Confirmation, Report
from .api.review import apply_review
from .storage.store import Store, TTL
from .video.ingest import MAX_BYTES, InvalidMedia, inspect_video
from .video.worker import Worker
from .video.output import digest, report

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
                            headers={"Cache-Control": "no-store", "X-Request-ID": str(self.error.request_id)})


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


def create_app(root=None, engines=None, origins=None, artifacts=None):
    private = Path(root or ROOT / "backend/private")
    trusted = os.getenv("PRIVACYSHIELD_HTTPS_ORIGIN")
    if trusted:
        url = urlsplit(trusted)
        if url.scheme != "https" or not url.hostname or url.username or url.path or url.query or url.fragment:
            raise ValueError("Expected one HTTPS origin")
    origins = set(origins or ([trusted] if trusted else DEV_ORIGINS))
    events_type = TypeAdapter(list[CaptureEvent])

    @asynccontextmanager
    async def lifespan(app):
        state = app.state
        try:
            state.publication = snapshot(artifacts or ROOT / "evaluation/artifacts")
        except (OSError, ValueError, TypeError, KeyError):
            state.publication = None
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
        cli = all(name in av.codecs_available for name in ("libx264", "aac", "h264"))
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

    app = FastAPI(title="PrivacyShield", version="3.0.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, responses={"default": {"model": Failure}})
    state = app.state
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted({urlsplit(o).hostname for o in origins}))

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
        started = monotonic()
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
        ref = response.headers.get("X-Request-ID", str(uuid4()))
        response.headers["X-Request-ID"] = ref
        route = getattr(request.scope.get("route"), "path", "unknown")
        logging.getLogger("uvicorn.error").info(
            "request_id=%s route=%s job=%s status=%s duration_ms=%d", ref, route,
            request.path_params.get("job_id") if response.status_code < 400 else "-",
            response.status_code, (monotonic()-started)*1000)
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
    async def upload(request: Request, sampling: Literal["fixed", "fixed2", "adaptive"] = "fixed") -> Created:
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
            job = StoredJob(sampling=sampling, job_id=key, video=probe.video, capture_events=hints,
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
            job.dispositions.clear()
            job.output_hash = None
            job.verification = Verification()
            job.user_confirmed = False
        except ValueError as exc:
            raise Problem(422, str(exc), "Check review decisions, intervals and mask bounds.")
        if not state.store.save(job, review):
            raise conflict
        return Saved(revision=job.revision, job=job)

    def require(job, revision, *statuses):
        if revision != job.revision:
            raise Problem(409, "REVISION_CONFLICT", "Reload the current revision.")
        if job.status not in statuses:
            raise Problem(409, "INVALID_JOB_STATE", "This action is unavailable in the current state.")

    def transition(job, previous, version):
        if not state.store.save(job, previous=previous, version=version):
            raise Problem(409, "REVISION_CONFLICT", "Reload the current job.")

    @app.post(API + "/jobs/{job_id}/render", status_code=202)
    def render(request: Request, job_id: UUID4, body: Revision) -> Job:
        job = owned(request, job_id)
        require(job, body.revision, "review_required")
        if (not job.review_complete or any(not i.resolved for i in job.review_intervals)
                or "FIXED_SAMPLES_NO_TRACKING" in job.analysis.warnings):
            raise Problem(409, "REVIEW_REQUIRED", "Complete review on a tracked upload first.")
        if not state.worker.slots.acquire(blocking=False):
            raise Problem(429, "JOB_BUSY", "Video queue is full.")
        try:
            job.status, job.progress = "rendering", 0
            transition(job, "review_required", body.revision)
            state.worker.start(job.model_copy(deep=True), None)
        except Exception:
            state.worker.slots.release()
            raise
        return job

    def checked_file(job):
        path = state.store.media(job.job_id, ".mp4")
        if not path.is_file() or digest(path) != job.output_hash:
            raise Problem(409, "INVALID_JOB_STATE", "Rendered media unavailable or changed.")
        return path

    @app.get(API + "/jobs/{job_id}/rendered-preview", response_class=FileResponse)
    def preview(request: Request, job_id: UUID4):
        job = owned(request, job_id)
        require(job, job.revision, "verifying", "verification_review", "ready_for_confirmation", "ready")
        return FileResponse(checked_file(job), media_type="video/mp4")

    @app.get(API + "/jobs/{job_id}/verification")
    def verification(request: Request, job_id: UUID4) -> Verification:
        return owned(request, job_id).verification

    @app.post(API + "/jobs/{job_id}/verification/resolve")
    def resolve(request: Request, job_id: UUID4, body: Resolution) -> Job:
        job = owned(request, job_id)
        require(job, body.revision, "verification_review")
        selected = [i for i in job.verification.issues if not i.resolved and i.issue_id in body.issue_ids]
        if len(selected) != len(body.issue_ids):
            raise Problem(422, "INVALID_REQUEST", "Select unresolved issues from this revision.")
        if body.action == "dismiss_false_positive":
            if not body.note.strip() or any(i.reason != "residual_ocr" for i in selected):
                raise Problem(422, "INVALID_REQUEST", "Only OCR findings can be dismissed with justification.")
            job.dispositions.extend(selected)
        else:
            job.review_complete = False
        job.status = "review_required"
        job.revision += 1
        job.verification = Verification()
        job.user_confirmed = False
        transition(job, "verification_review", body.revision)
        return job

    def passed(job):
        if (not job.review_complete or job.verification.status != "passed"
                or any(not i.resolved for i in job.verification.issues)):
            raise Problem(409, "REVIEW_REQUIRED", "Verification has not passed.")

    @app.post(API + "/jobs/{job_id}/confirm")
    def confirm(request: Request, job_id: UUID4, body: Confirmation) -> Job:
        job = owned(request, job_id)
        require(job, body.revision, "ready_for_confirmation")
        passed(job)
        checked_file(job)
        if not body.confirm_reviewed:
            raise Problem(422, "REVIEW_REQUIRED", "Explicit confirmation is required.")
        job.user_confirmed = True
        job.status = "ready"
        transition(job, "ready_for_confirmation", body.revision)
        return job

    @app.get(API + "/jobs/{job_id}/export", response_class=FileResponse)
    def export(request: Request, job_id: UUID4):
        job = owned(request, job_id)
        require(job, job.revision, "ready")
        passed(job)
        if not job.user_confirmed:
            raise Problem(409, "REVIEW_REQUIRED", "Confirm the reviewed output.")
        return FileResponse(checked_file(job), media_type="video/mp4", filename="protected.mp4")

    @app.get(API + "/jobs/{job_id}/report")
    def safety_report(request: Request, job_id: UUID4) -> Report:
        job = owned(request, job_id)
        if job.verification.status not in ("needs_review", "passed", "failed"):
            raise Problem(409, "INVALID_JOB_STATE", "Wait for verification.")
        return report(job)

    def published():
        if state.publication is None:
            raise Problem(503, "ARTIFACT_NOT_FOUND", "Evaluation publication failed validation.")
        return state.publication

    @app.get(API + "/evaluation/manifest")
    def manifest() -> Manifest:
        return published()[0]

    @app.get(API + "/evaluation/artifacts/{artifact_id}", response_model_exclude_unset=True)
    def artifact(artifact_id: str) -> Artifact:
        result = published()[1].get(artifact_id)
        if not result:
            raise Problem(404, "ARTIFACT_NOT_FOUND", "No measured artifact is published.")
        return result

    app.websocket(API + "/live")(live)
    if trusted:
        dist = ROOT / "frontend/dist"
        if not (dist/"index.html").is_file() or private.resolve().is_relative_to(dist.resolve()):
            raise RuntimeError("Build the UI first and keep private files outside dist")

        @app.get("/jobs/{job_id}/{view}", include_in_schema=False)
        def studio(job_id: UUID4, view: Literal["review", "verification", "report"]):
            return FileResponse(dist/"index.html")

        @app.get("/camera", include_in_schema=False)
        @app.get("/upload", include_in_schema=False)
        @app.get("/lab", include_in_schema=False)
        def page_shell():
            return FileResponse(dist/"index.html")

        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
