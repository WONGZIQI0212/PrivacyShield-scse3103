"""SQLite is authoritative. A worker can update an existing job but never recreate one."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
from time import time
from uuid import UUID

from ..api.models import Error, StoredJob

TTL = max(60, int(os.getenv("PRIVACYSHIELD_TTL_SECONDS", "86400")))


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

    def media(self, job_id, suffix=".media"):
        if suffix not in (".media", ".mp4", ".part"):
            raise ValueError("Bad suffix")
        path = self.root / (str(UUID(str(job_id))) + suffix)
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
        return StoredJob.model_validate_json(row[0]) if row else None

    def save(self, job, review=None, *, previous=None, version=None):
        expected = review.revision if review else job.revision
        if version is not None:
            expected = version
        if review:
            previous = "review_required"
        with self.connect() as db:
            updated = db.execute("UPDATE jobs SET payload=?,revision=? WHERE id=? AND revision=? AND expires>? "
                                 "AND (? IS NULL OR json_extract(payload, '$.status')=?)",
                                 (job.model_dump_json(), job.revision, str(job.job_id), expected,
                                  time(), previous, previous))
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
        ok = True
        for suffix in (".media", ".mp4", ".part"):
            try:
                self.media(job_id, suffix).unlink(missing_ok=True)
            except (PermissionError, ValueError):
                ok = False
        return ok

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
            for path in self.root.iterdir():
                if path.suffix not in (".media", ".part", ".mp4"):
                    continue
                try:
                    key = str(UUID(path.stem))
                except ValueError:
                    continue
                if key == path.stem and (key not in known or path.suffix == ".part") and not path.is_symlink():
                    path.unlink(missing_ok=True)
            for key, data in rows:
                job = StoredJob.model_validate_json(data)
                output = self.media(key, ".mp4")
                published = job.status in ("ready", "ready_for_confirmation", "verification_review")
                if not published:
                    output.unlink(missing_ok=True)
                if (job.status in ("queued", "validating", "analyzing", "rendering", "verifying")
                        or not self.media(key).is_file() or (published and not output.is_file())):
                    job.status = "failed"
                    job.error = Error(code="DECODER_FAILED", message="Interrupted job. Upload again.")
                    self.save(job)
        return [key for (key,) in expired]
