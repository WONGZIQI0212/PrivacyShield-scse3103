# P3 video pipeline · 15 December 2026

See the [16 December accuracy comparison](P3_ACCURACY.md) for the latest results.

This is the local development update after the 13 December Design checkpoint. The older demonstration is pinned to an earlier commit. Use this working tree for the new workflow.

## Try it on Windows

Use staged footage. From an existing prepared checkout open two PowerShell windows in the repository and run `./scripts/run-backend.ps1` and `./scripts/run-frontend.ps1`. For a fresh checkout run `./scripts/setup.ps1` first. Visit [the local Studio](http://127.0.0.1:5173). Jobs created before tracking was available need a new upload.

1. Choose MP4 or WebM and a sampling mode. Adaptive is the browser default for uploads and recordings. Fixed 1 Hz and 2 Hz remain available for uploads. The API defaults to fixed 1 Hz when the query is omitted. The equivalent API query is `POST /api/v1/jobs?sampling=adaptive` or `?sampling=fixed2`.
2. Inspect detections, tracked keyframes and gaps. Accept, edit or dismiss detections with a reason. Check every review interval. Add missing masks, save, then mark the review complete.
3. Select Render. The worker applies the mask pixels and checks the new file. The source stays unchanged. Use solid masks when readability matters. Blur and pixelation can leave visible details.
4. If verification finds problems, seek to the issue and correct the masks. Save and complete review again. Only a residual OCR finding can be dismissed as a false positive with a reason. Select Render again after a disposition. An actual gap needs correction.
5. Play the rendered preview and inspect the full timeline and audio. A passing check only means no unresolved candidate was found in checked frames. Confirm explicitly to enable download. The Report tab shows counts, versions, verification results, processing times and limitations.

## Implementation checklist

- [x] R12–13 · Validate MP4/WebM, decode and orient by presentation time, process one job plus one waiting, report progress, cancel and expire private jobs.
- [x] R14 · Fixed and adaptive schedules, change detection, capture hints, targeted retries and coverage warnings. The two-calls-per-second budget applies to discretionary retries. Required full scans, hints and abrupt changes can exceed it. Slow inference suppresses retries without skipping mandatory full scans.
- [x] R15–16 · Match using geometry and transient P1 hints, track by forward/backward optical flow, retain review gaps, expire lost tracks and pad masks. A track can link several independently reviewable detections.
- [x] R17–18 · Persist P2 decisions, keyframes and tracked masks with atomic revision checks.
- [x] R19 · Interpolate every frame, apply three styles, encode H.264 using PyAV's FFmpeg libraries and validate decoded timing and dimensions. Mono/stereo AAC, MP3, Opus and Vorbis are transcoded to AAC. Other tracks are marked unsupported and the confirmation text warns about silent output. No separate FFmpeg executable is needed for this path.
- [x] R20 · Check original proposal coverage against the union of masks on every output frame, check solid fill and rescan rendered samples with P1. A justified OCR disposition can match only once at the same time, category, geometry, confidence and unchanged file digest. Edits clear pending matches. The report retains disposition counts and times, excluding free-text notes.
- [x] R21–22 · Serve session-owned preview, report and confirmed export. Check output digest on access. Default expiry is 24 hours from creation. Set PRIVACYSHIELD_TTL_SECONDS before startup to change this, with a 60-second minimum.
- [x] R26 · Validate WebSocket sessions, JPEGs and sequence numbers. Throttle CPU contention, drop stale timestamps and restrict the server queue to one waiting frame per connection.
- [x] R27 · Validate an immutable startup snapshot of the P1 registry. Each complete experiments row needs a SHA-256 hex digest in sha256, matching IDs, date, dataset and split hash, and an adjacent <artifact_id>.json file. Restart after publication. Invalid publications return 503. Missing IDs return 404. Keep unmeasured entries pending.

## Reproduce the checks

Run from the repository root. Leave port 15173 free for the Edge test.

```powershell
.venv/Scripts/python.exe -B -m pytest backend/tests -q
.venv/Scripts/python.exe -B scripts/export_contracts.py --check
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.venv/Scripts/python.exe -B scripts/smoke_design.py
.venv/Scripts/python.exe -B scripts/smoke_design.py --sampling adaptive
.venv/Scripts/python.exe -B scripts/smoke_design.py --browser
```

Local checks passed with Python 3.12, PyAV 18.1.1 and the cached RapidOCR and lr_my_v1 model. The expanded suite has 52 backend tests including 27 P3 cases. The 33 frontend tests, TypeScript/Vite build and OpenAPI snapshot check passed. Edge exercised the local provider with a generated VP8 upload, mask addition, reload, blocked early export, review completion, render, preview, scripted confirmation, download and deletion. This verifies the browser workflow. A person still needs to evaluate actual readability.

The timings below describe the 15 December version before the accuracy update.

| Generated 4 s clip | Analysis | Render | Verification | Rescanned frames |
| --- | ---: | ---: | ---: | ---: |
| Fixed 1 Hz | 8.30 s | 0.25 s | 13.79 s | 9 |
| Adaptive | 7.98 s | 0.23 s | 13.50 s | 9 |

Both runs detected PHONE and ADDRESS. Both used four analysis samples on this clip. The adaptive run flagged slow OCR. These are single development runs during implementation, unsuitable for comparing accuracy or claiming throughput. The test suite separately checks moving regions, a known coverage gap with empty OCR, a corrected re-render, scoped dismissal, encoder and verifier failures, tamper blocking, audio and variable timestamps.

## Phone deployment

Build the UI first. Use a certificate trusted by the phone for the chosen host and keep its private key outside the repository. Run `./scripts/run-https.ps1 -Hostname <DNS-name> -Certificate <cert.pem> -PrivateKey <key.pem> -BindAddress <laptop-LAN-IP>` on a trusted network. The default bind is loopback. The default port is 8443. Use the same HTTPS origin for the client, API and WebSocket. The routing test uses a simulated HTTPS client. No certificate was installed and no LAN server was started during this update.

## Remaining release evidence

- [ ] Verify real desktop and phone cameras, trusted HTTPS/WSS, reconnects, recordings, device rotation, audio sync and unsupported audio acknowledgement.
- [ ] Tune against consented validation footage. Evaluate English and Malay, brief text, adjacent labels, occlusion, re-entry, scene cuts, identity switches and readable leakage. Compare on frozen held-out clips with P1 and inspect every labelled interval.
- [ ] Measure CPU, memory, tail latency and queue behavior under concurrent live/video load. Audit locked-file deletion, large reviews and Windows restart recovery. Repeat clean installation and codec/license checks.
- [ ] P1 must publish measured results and hashes for the nine pending experiments. Run a real dashboard round trip with P2. The artifact tests currently use synthetic fixtures. Review all free-text examples for privacy before publication.
- [ ] Confirm EasyOCR on the target laptop and perform final team acceptance. The staged runs used RapidOCR only.
