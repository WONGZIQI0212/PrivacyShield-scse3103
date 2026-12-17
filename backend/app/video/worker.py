from concurrent.futures import ThreadPoolExecutor
import logging
from time import monotonic
from threading import BoundedSemaphore, Event, Lock

from ..api.models import Error
from .analyze import analyze
from .output import produce, now


class Worker:
    """One running job and one reserved upload/queued job per application process."""

    def __init__(self, store, engine):
        self.store = store
        self.engine = engine
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video")
        self.slots = BoundedSemaphore(2)
        self.inference = Lock()
        self.lock = Lock()
        self.active = {}

    def start(self, job, probe):
        key = str(job.job_id)
        stop = Event()
        with self.lock:
            self.active[key] = stop
        self.pool.submit(self._run, job, probe, stop)

    def _run(self, job, probe, stop):
        key = str(job.job_id)
        started = monotonic()
        try:
            if probe is None:
                with self.inference:
                    if not stop.is_set():
                        produce(job, self.store, self.engine, stop.is_set)
                return
            if not stop.is_set():
                job.status = "validating"
                if self.store.save(job):
                    with self.inference:
                        if not stop.is_set():
                            analyze(job, self.store.media(key), probe, self.engine,
                                    self.store.save, stop.is_set)
        except Exception:
            job.status = "failed"
            if probe is None:
                for suffix in (".part", ".mp4"):
                    try:
                        self.store.media(key, suffix).unlink(missing_ok=True)
                    except PermissionError:
                        pass
                if job.verification.status == "running":
                    job.verification.status = "failed"
                    job.verification.finished_at = now()
                    job.error = Error(code="VERIFICATION_FAILED", message="Verification failed. Export blocked.")
                else:
                    job.error = Error(code="RENDER_FAILED", message="Cannot encode or validate video.")
            else:
                job.error = Error(code="DECODER_FAILED", message="Analysis failed. Check the clip and retry.")
            self.store.save(job)
        finally:
            with self.lock:
                if self.active.get(key) is stop:
                    self.active.pop(key)
            if stop.is_set():
                self.store.unlink(key)
            self.slots.release()
            logging.getLogger("uvicorn.error").info(
                "job=%s phase=%s duration_ms=%d scans=%d masks=%d issues=%d error=%s",
                key, "cancelled" if stop.is_set() else job.status, (monotonic()-started)*1000,
                len(job.scans), len(job.masks), len(job.verification.issues),
                job.error.code if job.error else "-")

    def cancel(self, key):
        with self.lock:
            stop = self.active.get(str(key))
            if stop:
                stop.set()

    def close(self):
        self.pool.shutdown(wait=True)
