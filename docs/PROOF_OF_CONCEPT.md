# PrivacyShield Design demonstration

> Historical Design checkpoint. See the [15 December video pipeline](P3_VIDEO_PIPELINE.md) for current features, test results and open release checks.

**SCSE3103, team 404SleepNotFound, 13 December 2026**

The experiment asks whether context can distinguish a Malaysian telephone number from a reference with identical digits. A second test follows an upload through real inference, mask editing, saving and deletion. Both use generated media. Neither relies on a working camera, real customer records or a cloud inference service.

## 1. Set up a clean Windows copy

Use 64-bit Python 3.11 or 3.12, Node 22.12 or newer and PowerShell. Run from a checkout of this revision. Dependencies download during initial setup. Leave room for Python packages, the frontend and temporary video files. A near-limit upload can require two temporary copies.

```powershell
git clone https://github.com/WONGZIQI0212/PrivacyShield-scse3103.git
Set-Location PrivacyShield-scse3103
git switch --detach f8a61c49b092ad35aef2f6cd0eb1dde4022e1bdc
.\scripts\setup.ps1
```

The checkout pins the [13 December demonstration](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/tree/f8a61c49b092ad35aef2f6cd0eb1dde4022e1bdc) so the test inputs and dependencies stay reproducible as development continues. The application code matches the [tested Studio integration](CHECKS.md). For ongoing development, use `git switch main` before creating your own branch.

Setup defaults to the Python 3.11 launcher when creating a virtual environment. To select 3.12 on a new checkout use `.\scripts\setup.ps1 -Python (py -3.12 -c "import sys; print(sys.executable)")`. For an already provisioned environment, `-UseInstalled` skips dependency installation. Setup puts the project in `.venv`, caches packaged RapidOCR weights under `models/` and trains the shared classifier on fictitious rows. It does not overwrite the evaluation registry.

## 2. Run the paired comparison

```powershell
.\.venv\Scripts\python.exe scripts/design_clip.py
```

The [demo script](../scripts/design_clip.py) creates a four-second 960 × 240 MP4 at ten frames per second. It decodes all 40 frames, reads the first frame of each second and passes each token list to both P1 classifiers. It removes its temporary file after the run. An unexpected contextual decision or missing OCR tokens causes a non-zero exit.

| Second | Fictitious card | Format only | Contextual rules |
|---:|---|---|---|
| 0 | English telephone label | PHONE | PHONE |
| 1 | Malay address label | ADDRESS | ADDRESS |
| 2 | Reference with the same digits | PHONE | No candidate |
| 3 | Price | No candidate | No candidate |

These are [observations from the development clip](CHECKS.md), which was used to correct a grouping error. Do not calculate held-out precision or recall from these four scenes.

## 3. Verify the integrated service

```powershell
.\scripts\test.ps1 -Smoke
```

This runs the backend suite, checks the committed contracts for drift, exercises the frontend validators, builds the client, repeats the comparison and runs [real inference through the API](../scripts/smoke_design.py). Inspect the JSON for the actual method, candidate counts, scan failures, live status and saved revision. The API test uses a temporary workspace. Its last check sends a generated JPEG through the WebSocket.

## 4. Demonstrate review in a browser

With Edge installed and port 5173 free, run the following command **before starting any manual servers**.

```powershell
.\.venv\Scripts\python.exe scripts/smoke_design.py --browser
```

The test starts an isolated provider and Vite proxy, uploads a generated VP8 WebM, waits for analysis, opens the original source, adds a mask, saves, reloads and verifies persistence. It expects a 409 refusal on export. Finally it deletes the job and closes both servers. Set `PW_CHANNEL` to `chrome` for installed Chrome.

For a manual demonstration, use two PowerShell windows from the repository root. Run `.\scripts\run-backend.ps1` in the first and `.\scripts\run-frontend.ps1` in the second. Open http://127.0.0.1:5173. To create a disposable browser-compatible example in the ignored private evaluation folder, run

```powershell
.\.venv\Scripts\python.exe -B -c "from scripts.smoke_design import webm, Path; p=Path('evaluation/private/design/demo.webm'); p.parent.mkdir(parents=True,exist_ok=True); assert not p.exists(); webm(p)"
```

Upload that sample. Inspect proposed boxes, add a mask and save. Reload the same review URL. The original media remains visible and unprotected. Stop the servers with Ctrl+C. The manual sample belongs to the user and remains separate from the temporary job copy.

## Limits and access

- The Design profile uses RapidOCR and PyAV. A degraded readiness label is expected when EasyOCR or the standalone FFmpeg/FFprobe executables are absent. Check `/api/v1/health` on the provider. An unavailable OCR engine prevents upload. A missing classifier causes a visible rules fallback.
- The service is local. No trusted phone deployment, tracking, rendering, verified export or final evaluation is claimed. Review masks use sampled positions and can miss motion between samples.
- GitHub access depends on repository permissions. Before handing in the PDF, open the exact link from an account with the same access as the lecturer. Retain the independently executable OCR appendix. Do not make the repository public or upload private media to solve an access problem.

## Latest integration evidence (20 December 2026)

The user's approved `origin/main` commit `2bfd8ef` has been integrated into the feature worktree without a merge commit. P3 now provides the real render, decoded verification, explicit user confirmation and export gate. A fresh four-clip fictional R452 TestClient run exercised the workflow end to end using scripted review decisions. Verification passed for all clips, checked 15 frames and 10 intervals each, output remained 30 frames/3000ms, export correctly returned 409 before confirmation and 200 after confirmation. Scripted decisions are not human review. These results verify workflow integration, not automatic accuracy acceptance or recorded privacy protection.

A same-source, same-time paired comparison at 0/1000/1300/1400/1700/2700ms measured current at 6 TP, 0 FP, 0 FN for each English/Malay PHONE/ADDRESS cell (N=12 scans, 6 positives and 6 negatives). Pinned v10 measured English PHONE 0/0/6, English ADDRESS 0/0/6, Malay PHONE 0/0/6, Malay ADDRESS 0/1/6. This is generated development data only. Current scanner CPU latency was mean 3114.6ms, p50 2009.7ms and p95 8038.5ms, compared with v10 at 1408.6ms, 1030.1ms and 3858.2ms. No real-time claim is supported.

Source pixel audit found 100% target-ink coverage and no blank-frame masks, with 52 adjacent non-target ink pixels overlapped on one Malay address. The max masked frame area was 7.37%. Fresh independent fictional phone recordings are still needed. Keep the formal blind sealed until runtime/protocol freeze. Current validation is 472 backend tests, contract snapshot check, 33 frontend tests and a successful frontend build. Full receipts and reproduction commands are in `P1_OPEN_COMPARISON.md`; private frame/video artifacts are under `evaluation/private/p1-r452-v10-video-paired/` and `evaluation/private/p1-render-export-r452/`.

## 20 December 2026 — R453–R459 continuation note

The current runtime incorporates valid generated Malaysian mobile formats, additional English delivery-location and Malay delivery-phone label cues (`my_v3`), a two-extra-samples-per-rolling-second adaptive budget with an independent one-second baseline clock, punctuation-tolerant but word-boundary-preserving address crop verification, same-value broad-review suppression after verified localization, and explicit postcode-only negatives. Phone digit reads remain exact. The unsupported English label “Delivery location” remains in the development fixtures.

R458 sampled-frame results on four new 12-second generated videos were EN PHONE 17/1/0, EN ADDRESS 17/0/0, MS PHONE 20/1/2 and MS ADDRESS 22/0/0 (TP/FP/FN). Denominators were 17 positive/18 negative samples for English and 22 positive/18 negative for Malay. Per-batch precision/recall were 94.4%/100%, 100%/100%, 95.2%/90.9% and 100%/100%. All eight event records were sampled and marked detected in that run. R458 ran before the postcode-only correction completed loading, so its large mask collateral includes a postcode-only uncertain mask and is not the current behavior. Its source-pixel audit showed target ink coverage EN phone 100%, EN address 100%/95.5%, MS phone 100%, MS address 100%, with 48,138–278,979 non-target ink pixels masked across clips. A fresh current-process scan of the same exposed Malay frame now returns only the exact PHONE and ADDRESS boxes, with the postcode-only negative excluded.

The current changed scheduler has a separate baseline clock so supplemental scans no longer delay regular sampling. Decode-only R458 replay selected 4500, 8000 and 10000ms events with maximum 2 extras per rolling second. Unit tests also cover two brief arrivals in one second plus the baseline tick. R459 is processing four new generated videos with two one-frame events at 4500 and 4800ms. Results are not available yet.

These are generated fictional development results. One batch does not establish stable generalization. The formal blind set remains sealed. Real recorded acceptance still needs fresh fictional phone recordings. The native browser Studio E2E is still incomplete. High CPU cost and mask collateral remain open.

Reproduction commands from repository root:

```powershell
$env:PYTHONPATH='.'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r458-moving-video/run_r458.py
.venv311\Scripts\python.exe evaluation/private/p1-dev-r459-moving-video/run_r459.py
.venv311\Scripts\python.exe -m pytest backend/tests -q
.venv311\Scripts\python.exe scripts/export_contracts.py --check
Push-Location frontend; npm test -- --run; npm run build; Pop-Location
```

Use each run's `summary.json`, source hashes, `private_predictions.json`, appearance-event records and source-pixel audit. Do not reuse these development fixtures as blind acceptance.

## Current development state, 20 December 2026

The active candidate now uses `fusion_v10` and runtime rules `my_v6`. V10 itself remains preserved as the paired baseline. The synthetic data generator is `synthetic_my_v2`, which excludes the invalid Malaysian `010` mobile prefix while preserving the valid 011 form. Existing v1 data files and manifests were not overwritten.

Two fresh source-disjoint v2 video batches clear the English and Malay PHONE/ADDRESS development gates. R462 reached 100% precision and recall in each cell. R463 measured EN PHONE 100%/100%, EN ADDRESS 100%/95.8%, MS PHONE 100%/100%, and MS ADDRESS 100%/100%. Matching is one-to-one, same class, IoU >= 0.50. Counts and denominators are in `P1_OPEN_COMPARISON.md` and the private run summaries. These are synthetic development results, not real-recorded or blind acceptance.

On the exact R463 adaptive timestamps, current raw detections improved over v10 from 45.8% to 100% EN PHONE recall, 54.2% to 95.8% EN ADDRESS recall, 63.3% to 100% MS PHONE recall, and 40.0% to 100% MS ADDRESS recall. Paired mean inference time was 1936.9ms versus 1938.2ms for v10. Candidate p95 was 4131.9ms versus 4115.4ms. This local CPU measurement is not a real-time claim.

The R463 decoded source-pixel audit reported full phone/address target ink coverage, zero non-target ink masked and zero blank-frame mask area across four clips. A separate current P3 API run passed the verification gate and exported a decoded 120-frame, 12-second video after scripted test decisions. The export endpoint correctly returned 409 before confirmation. Scripted decisions are an integration test, not human review.

The actual exported file was also decoded and compared with its truth-mask and active keyframe geometry. All target ink was within solid masks, all 471,239 covered target pixels decoded at grayscale <=32, zero target pixels were outside masks, and no adjacent non-target ink or blank frame was masked.

Remaining completion conditions include independent physical recordings made with fictional data, native browser Studio E2E completion, final frozen-runtime regression, and a formal blind acceptance only after the runtime and protocol are frozen. The blind reserve remains sealed. No guarantee of privacy is implied.
# Current candidate verification addendum

## R465 local Studio check

Local Windows Chrome successfully connected to the running Studio. The MPEG-4 Part 2 synthetic source did not play in Chrome. A browser-compatible H.264 copy from the same fictional clip uploaded, played, completed analysis and opened the Review page with source video and detections visible. The UI was left unreviewed and no browser render or export was run. This confirms local connectivity and upload-to-review for H.264 while exposing the accepted-MPEG-4/browser-playback compatibility gap. It does not count as human review or full browser acceptance. No application code or evaluation scores changed.

The active runtime uses `my_v7` rules with `fusion_v10`. The v7 rule set fixes the invalid `010` generated-mobile case. On two source-disjoint fictional video development batches, every English/Malay PHONE and ADDRESS cell exceeded 90% precision and recall. R462-v7 scores were 23/0/0 for English and 29/0/0 for Malay in both classes. R463-v7 scores were English PHONE 24/0/0, English ADDRESS 23/0/1, Malay PHONE 30/0/0 and Malay ADDRESS 30/0/0. These are TP/FP/FN counts with one-to-one same-class IoU >=0.50. Each batch also had 20 scanned negative samples per cell.

Both batch pixel audits measured complete sensitive-glyph coverage, no masked adjacent non-target text and no blank-frame masks. The two one-frame 4500/4800ms events were both sampled and detected. Actual current-version P3 API export decoded to 120 frames and passed verification. Export remained blocked until explicit confirmation. Scripted workflow decisions were used for integration testing and do not establish human review.

This evidence does not establish recorded-video acceptance. The formal blind reserve remains sealed. New fictional phone recordings, native browser Studio E2E, and CPU/memory optimization remain open. The measured direct paired inference mean/p50/p95 was 1042/1154/2188ms. Current Windows private-memory profile reached about 1.71GB. No real-time performance claim is made.

R466 connected to the local Chrome Studio and loaded the fictional H.264 fixture. The UI displayed the source frame, candidate masks, timeline and review queue. Scripted integration decisions were applied to 26 detections. Ten tracking-gap review intervals remained open, so the UI review-complete safeguard stayed disabled and no browser render/export was attempted. The isolated API export result above remains separate evidence. The browser review exercise is not human review.

Final regression after candidate freeze passed 494 backend tests, 33 frontend tests, the contract snapshot check and frontend production build. Formal blind evaluation and physical recorded-video acceptance remain pending. The latest CPU measurement was 1042/1154/2188ms mean/p50/p95 across 158 direct scanner samples. A four-frame process profile reached approximately 965MB working set and 1.71GB private bytes. No real-time claim is made.
