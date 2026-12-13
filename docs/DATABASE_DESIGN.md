# Private storage and database design

The implemented [SQLite store](../backend/app/storage/store.py) initialises schema version 1 with foreign keys, WAL and secure deletion enabled. Run one backend instance per private directory. SQLite is the authority for access. The filesystem holds source bytes outside the frontend root.

| Table | Key and relationships | Data and constraints |
|---|---|---|
| sessions | owner hash is primary key | Hash of random cookie secret and expiry. The browser receives the secret over the session route. |
| jobs | UUID primary key, owner references sessions | Expiry, revision and validated job JSON. Ownership and expiry indexes support lookup. Generated UUID maps to one private media file. |
| decisions | Composite key of job, revision and detection. Job deletion cascades. | Decision code and whether a reason was supplied. No free-text reason or raw OCR value is persisted. |

## Consistency rules

A review request carries the last observed revision and the complete snapshot. The server checks IDs, decisions, intervals, boxes, mask style and strictly ordered keyframes. It updates the job only if its revision still matches, then writes decision audit rows in the same transaction. Concurrent writers cannot both claim the next revision. A cancelled row cannot be recreated by worker progress.

The Design snapshot contains nested video, detections, review intervals, masks, keyframes and capture hints. Job state expires after 24 hours. Cleanup runs at startup and every minute. A cancelled job becomes inaccessible immediately. A Windows file held open by a reader can require a later cleanup after the handle closes. Interrupted jobs are marked failed at startup. Never interpret database deletion as a guarantee of forensic erasure.

## Logical model for the final ERD

The later migration should keep Session 1:N Job, Job 1:N Media, Job 1:N Track and Job 1:N Detection. A detection has zero or one track. Each revision owns its decisions and masks. Each mask has one or more ordered keyframes and can be manually created without a detection. Intervals reference a job and optionally a detection. Each rendered revision has verification attempts with zero or more issues. Published evaluation artifacts remain independent of private jobs. Only the three tables above exist in the current schema.

Test ownership, transaction rollback, simultaneous edits, path isolation, cancel, expiry and restart with the [provider suite](../backend/tests/p3/test_provider.py).
