"""SQLite is authoritative. A worker can update an existing job but never recreate one."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import secrets
import sqlite3
from time import time
from uuid import UUID

from ..api.models import Error, Job

TTL = 86400


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = self.root / "jobs.sqlite"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError("Unsupported storage version")
            if not version:
                db.executescript("""
                BEGIN;
                CREATE TABLE sessions (owner TEXT PRIMARY KEY, expires REAL NOT NULL);
                CREATE TABLE jobs (id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES sessions(owner),
                    expires REAL NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX expiry ON jobs(expires);
                CREATE INDEX ownership ON jobs(owner);
                CREATE TABLE decisions (job TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                    revision INTEGER NOT NULL, detection TEXT NOT NULL, action TEXT NOT NULL,
                    reason_supplied INTEGER NOT NULL, PRIMARY KEY(job,revision,detection));
                PRAGMA user_version=1;
                COMMIT;
                """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    def media(self, job_id):
        path = self.root / (str(UUID(str(job_id))) + ".media")
        if path.is_symlink():
            raise ValueError("Unsafe media path")
        return path

    def owner(self, token):
        if not token or len(token) > 100:
            return None
        key = digest(token)
        with self.connect() as db:
            return key if db.execute("SELECT 1 FROM sessions WHERE owner=? AND expires>?",
                                     (key, time())).fetchone() else None

    def session(self, token):
        if not self.owner(token):
            token = secrets.token_urlsafe(32)
        with self.connect() as db:
            db.execute("INSERT INTO sessions VALUES (?,?) ON CONFLICT(owner) DO UPDATE SET expires=excluded.expires",
                       (digest(token), time() + TTL))
        return token

    def create(self, job, owner):
        expires = job.expires_at.timestamp()
        with self.connect() as db:
            db.execute("UPDATE sessions SET expires=max(expires,?) WHERE owner=?", (expires, owner))
            db.execute("INSERT INTO jobs VALUES (?,?,?,?,?)",
                       (str(job.job_id), owner, expires, job.revision, job.model_dump_json()))

    def get(self, job_id, owner):
        with self.connect() as db:
            row = db.execute("SELECT payload FROM jobs WHERE id=? AND owner=? AND expires>?",
                             (str(job_id), owner, time())).fetchone()
        return Job.model_validate_json(row[0]) if row else None

    def save(self, job, review=None):
        expected = review.revision if review else job.revision
        with self.connect() as db:
            updated = db.execute("UPDATE jobs SET payload=?,revision=? WHERE id=? AND revision=? AND expires>?",
                                 (job.model_dump_json(), job.revision, str(job.job_id), expected, time()))
            if not updated.rowcount:
                return False
            if review:
                # Audit decisions without retaining free-text notes that could contain PII.
                db.executemany("INSERT INTO decisions VALUES (?,?,?,?,?)", [
                    (str(job.job_id), job.revision, str(r.detection_id), r.decision,
                     bool((r.note or "").strip())) for r in review.detection_reviews])
            return True

    def delete(self, job_id, owner):
        with self.connect() as db:
            deleted = db.execute("DELETE FROM jobs WHERE id=? AND owner=?", (str(job_id), owner))
        if deleted.rowcount:
            self.unlink(job_id)
        return bool(deleted.rowcount)

    def unlink(self, job_id):
        try:
            self.media(job_id).unlink(missing_ok=True)
        except PermissionError:
            # Windows may hold the source until the decoder/response closes.
            return False
        return True

    def cleanup(self, restart=False):
        with self.connect() as db:
            expired = db.execute("SELECT id FROM jobs WHERE expires<=?", (time(),)).fetchall()
            db.executemany("DELETE FROM jobs WHERE id=?", expired)
            db.execute("DELETE FROM sessions WHERE expires<=? AND NOT EXISTS "
                       "(SELECT 1 FROM jobs WHERE owner=sessions.owner)", (time(),))
        for (key,) in expired:
            self.unlink(key)
        if restart:
            with self.connect() as db:
                rows = db.execute("SELECT id,payload FROM jobs").fetchall()
            known = {key for key, _ in rows}
            for path in self.root.glob("*.media"):
                try:
                    key = str(UUID(path.stem))
                except ValueError:
                    continue
                if key == path.stem and key not in known and not path.is_symlink():
                    self.unlink(key)
            for key, data in rows:
                job = Job.model_validate_json(data)
                if job.status in ("queued", "validating", "analyzing") or not self.media(key).is_file():
                    job.status = "failed"
                    job.error = Error(code="DECODER_FAILED", message="Interrupted job. Upload again.")
                    self.save(job)
        return [key for (key,) in expired]
