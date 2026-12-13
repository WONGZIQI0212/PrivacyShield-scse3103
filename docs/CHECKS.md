# Design verification

## Responsive Studio integration · 13 December 2026

After integrating P2 revision `e523813` into `p3/design-dec21`, reinstalled the locked client dependencies and ran `.\scripts\test.ps1 -Smoke -Browser` at `2bb16fa`. All 36 backend and 33 frontend tests, the contract check, production build, four OCR cases, MP4 job, live alert and Edge WebM walkthrough passed. Edge exercised the updated Studio against the real provider, including save, reload, HTTP 409 on export and deletion. The device and evaluation limits below still apply. This run covered the integrated walkthrough only, separate from the fixture browser suite.

## Integrated checkpoint · 13 December 2026

Tested commit `367683c` on Windows using Python 3.12.14, Node 24.13.1, CPU RapidOCR and the shared classifier trained on synthetic data. A fresh extraction of the committed source on the same computer installed its own Python environment and client dependencies. No prior project cache or private recording was copied into that directory. This is a clean checkout check on one machine. Independent reproduction remains open.

Follow the [setup guide](PROOF_OF_CONCEPT.md). In the prepared checkout, with Edge available and local servers stopped, run

```powershell
.\scripts\test.ps1 -Smoke -Browser
```

| Check | Observed result | Evidence boundary |
|---|---|---|
| Backend and contracts | 36 tests passed, including 25 AI and 11 provider tests. Contract regeneration matched the committed files. | Injected scans cover failure paths. Real scan evidence follows below. |
| Client | 33 unit tests passed. TypeScript and Vite production build succeeded. | Zod annotation and Starlette TestClient dependency warnings did not fail the checks. |
| Paired OCR comparison | All four contextual decisions in the table below matched. The format-only method also flagged the reference. | Previously used development cards, excluded from held-out testing. |
| [MP4 job and WebSocket](../scripts/smoke_design.py) | Two samples with candidates (PHONE, ADDRESS), two empty, no failed or skipped scans and zero rules fallbacks. Review revision 1 persisted and cancellation succeeded. A generated JPEG produced a live phone alert. | One sample per second. Motion between samples is unresolved. No physical camera or throughput measurement. |
| [Edge walkthrough](../frontend/scripts/provider-smoke.mjs) | VP8 WebM upload, hybrid analysis, original playback, manual mask, save, reload and deletion passed. Export returned the expected HTTP 409. | Real browser and server. This checks the export restriction only. No protected video was produced. |

The nine evaluation entries remain pending. See the [handoff](P3_HANDOFF.md) for the outstanding device and prototype checks.

## Historical baseline · 12 December 2026

Based on [main 8987a9d](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/tree/8987a9dbd863268aa1ad94af532a8945d9078b57) plus the local changes listed below. No GitHub release or submission was made.

### Design experiment

Can the same phone-shaped digits yield different decisions when the surrounding label changes? [The demo](../scripts/design_clip.py) writes a temporary four-second MP4 with fictitious text, decodes all 40 frames at 960×240 and 10 fps, then removes the file. It samples each scene once. Both methods receive exactly the same tokens from one CPU RapidOCR read per sample. Only categories, timings and counts appear in the output.

| Time | Synthetic card | OCR boxes | Format only | Context rules | OCR time on rerun |
|---|---|---:|---|---|---:|
| 0 s | Telephone label and number | 1 | PHONE | PHONE | 5,355.0 ms |
| 1 s | Malay address label and street | 3 | ADDRESS | ADDRESS | 5,944.1 ms |
| 2 s | Reference label and the same number | 1 | PHONE | No candidate | 4,377.8 ms |
| 3 s | Price in RM | 1 | No candidate | No candidate | 3,685.4 ms |

The first run missed the address in both methods. RapidOCR placed part of the value in the label box and split the rest across two more boxes. [Spatial grouping](../backend/app/ai/spatial.py) previously dropped the first part. The local change retains it, includes its full box for review and stops at another field or a distant column. [Two regression tests](../backend/tests/ai/test_spatial.py) cover the split and the neighbouring-field boundary. All four expected contextual outputs appeared on the repeat run. The reference result illustrates how context can avoid a false alert.

This is a development example used to diagnose the code. Keep it outside the held-out evaluation. It does not test motion, tracking, hybrid ML, rendering, camera handling or the web service. The timings measure only the OCR call on this machine during concurrent work. They exceed a one-second interval and do not establish live throughput. Benchmark on the actual laptop with a controlled workload. The proposal's 80% precision and 85% recall remain targets.

**Report replay, 12 December.** A subsequent run from the extracted design ZIP used the same Python 3.12.14 environment. All four contextual decisions matched again. OCR calls took 1,694.3, 2,081.0, 1,812.7 and 1,372.1 ms in scene order. Section 8 reports this replay, rounded to milliseconds. The independent appendix script counted 1, 3, 1 and 1 boxes. Neither run is a controlled speed benchmark.

### Historical test commands

Run from the repository root in PowerShell. This checkout has an ignored Python 3.12.14 environment with the RapidOCR subset of the AI dependencies and an ignored cache of its three ONNX files. The intended team setup uses Python 3.11. For a fresh checkout, follow the [AI handoff](P1_HANDOFF.md) for dependencies and model caching, then use the matching interpreter. The demo only needs RapidOCR and the rules by default.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/ai -q
.\.venv\Scripts\python.exe scripts/design_clip.py
Push-Location frontend
npm.cmd ci --ignore-scripts --no-audit --no-fund
npm.cmd test
npm.cmd run build
$env:PW_CHANNEL = 'msedge'
npm.cmd run test:browser
Pop-Location
```

| Check | Local evidence |
|---|---|
| AI unit tests | 23 passed before the change. 25 passed with the two additional tests. The installed subset passed `pip check`. |
| OCR proof of concept | RapidOCR 1.4.4, ONNX Runtime 1.20.1, OpenCV 4.10.0.84, NumPy 1.26.4, rules my_v1. EasyOCR and production ML weights were not loaded in this run. |
| Frontend | Node 24.13.1. 32 unit tests passed. TypeScript and Vite production build passed with non-blocking third-party annotation warnings. |
| Browser suite | Headless Edge, 24 of 25 passed together. The recording and multipart upload case timed out at 30 seconds waiting for Stop recording. The same case passed in 7.3 seconds on an isolated rerun with `npm.cmd run test:browser -- --grep "recording keeps camera"`. No frontend code or timeout was changed. Check repeatability before the live demo. |
| Repository review | Checked the Git blob hashes of all 114 distinct paths across both branch tips, compiled the tracked Python sources and parsed the JSON and web manifest. The [progress script](../scripts/progress.py) was checked against both refs. |

The browser tests use synthetic capture and intercepted provider responses. They cannot establish an integrated backend, real-device usability or safe export. The [progress tracker](PROGRESS.md) lists remaining acceptance work.
