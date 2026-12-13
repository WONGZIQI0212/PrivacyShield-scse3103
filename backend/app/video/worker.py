from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Event, Lock

from ..api.models import Error
from .analyze import analyze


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
        try:
            if not stop.is_set():
                job.status = "validating"
                if self.store.save(job):
                    with self.inference:
                        if not stop.is_set():
                            analyze(job, self.store.media(key), probe, self.engine,
                                    self.store.save, stop.is_set)
        except Exception:
            job.status = "failed"
            job.error = Error(code="DECODER_FAILED", message="Analysis failed. Check the clip and retry.")
            self.store.save(job)
        finally:
            with self.lock:
                self.active.pop(key, None)
            if stop.is_set():
                self.store.unlink(key)
            self.slots.release()

    def cancel(self, key):
        with self.lock:
            stop = self.active.get(str(key))
            if stop:
                stop.set()

    def close(self):
        self.pool.shutdown(wait=True)
