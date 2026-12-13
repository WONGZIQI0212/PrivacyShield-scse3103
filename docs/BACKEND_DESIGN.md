# P3 backend and video intelligence

## Request lifecycle

The [FastAPI application](../backend/app/main.py) listens on loopback through one Uvicorn process. The browser uses the Vite proxy, one Secure, HttpOnly, SameSite=Strict cookie and API prefix `/api/v1`. The interface contract version is 3. The API prefix and contract version serve different purposes.

| Step | Provider responsibility | Observable outcome |
|---|---|---|
| Health and session | Load OCR and model capabilities, issue or renew an opaque session | Degraded readiness is explicit. A repeated session call retains access to the same user's jobs. |
| Ingest | Reserve capacity before parsing. Bound multipart size and count file bytes. Validate suffix, signature, codec, dimensions, timestamp sequence, duration, frame count and hints. | A valid job returns 201. Invalid requests leave no staged source. A full queue returns 429. |
| Processing | Decode timestamped frames, call P1 and sanitize detections. Poll at most twice per second. | Queued → validating → analysing → review required. A cancelled job becomes inaccessible. Failed scans create review intervals. |
| Review | Authenticate the original video, validate source-pixel edits and enforce revision checks. | Range playback, explicit decisions and revisions survive reload. Stale saves return 409. |
| Live camera | Authenticate the upgrade, validate hello and each sequence, then check JPEG length and dimensions. Share a lock with video inference. | One response per accepted frame. Busy inference returns skipped/unscanned. A replay closes the connection. |
| Dashboard | Map the internal pending/failed manifest to the API. Reject an unsupported publication. | Pending results have no score. Unknown artifact IDs return 404. |

## Input and scheduling boundaries

The Design decoder accepts H.264 or MPEG-4 video in MP4 and VP8 or VP9 in WebM. Browser codec support may differ. The tested browser example uses VP8. User filenames never determine the storage location. Inputs must fit 200 MiB, 60 seconds and a 1920 by 1080 envelope in either orientation. The Design profile caps work at 3,600 frames, limits uploads to two reservations and rejects media without usable increasing presentation times. The local disk must have space for multipart staging and the private copy.

P3 schedules the first frame at or after each grid point and each optional hint. A hint never skips the ordinary schedule. Mask times are half-open intervals. Durations and timestamps are integer milliseconds. A conservative uncertain mask starts without a confirmed category. A gap beyond the sampling budget receives a separate review interval. Untracked movement remains a limitation even for intervals shorter than one second.

## Planned next steps

R14–R16 will use scene differences and track confidence to trigger additional scans. Compare fixed and adaptive runs on the same validation clips. Associate compatible regions one-to-one and use forward/backward optical flow checks between observations. Terminate on scene cuts and surface loss to the reviewer.

R19–R21 require actual per-frame rendering, playback validation, compatible audio preservation, independent coverage checks and a rescan of rendered output. A failure must block export. A correction or justified dismissal requires a fresh verification run. Only then may a human confirm the current revision. The safety report must disclose remaining risk. See the [full contracts](../CONTRACTS.md) for future types.
