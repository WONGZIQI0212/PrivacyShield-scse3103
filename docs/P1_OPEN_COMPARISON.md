# P1 open development comparison

## R465 local browser integration note

The user's Windows Chrome connected to local Studio at `127.0.0.1:5173`. The R463 synthetic source in MPEG-4 Part 2 format reached Review but did not play in Chrome. A private H.264/YUV420P copy from the same fictional video uploaded, played in the upload preview, completed OCR analysis and reached the Review page with the source frame and detections visible. No UI review decision or export was made. The source detection metrics below remain tied to original files and are unchanged. This confirms the local UI upload/analysis handoff for H.264 only. It does not establish human review or browser export. The backend still accepts MPEG-4 Part 2 while the tested browser cannot preview that codec. The browser job ID and copy path are recorded in `evaluation/private/P1_FINAL_CHECKPOINT.md` under R465.

Each cell gives TP/FP/FN (precision, recall). Automatic same-class one-to-one IoU >= 0.50. Review proposals receive no credit. No held-out claims.

| Field | Language | Scenes | Truth | v10 | Candidate |
|---|---|---:|---:|---|---|
| PHONE R1 | EN | 7 | 5 | 0/8/5 (0.0%, 0.0%) | 0/8/5 (0.0%, 0.0%) |
| PHONE R1 | MS | 7 | 5 | 1/1/4 (50.0%, 20.0%) | 2/1/3 (66.7%, 40.0%) |
| PHONE R1 | ZH | 7 | 5 | 0/0/5 (N/A, 0.0%) | 1/0/4 (100.0%, 20.0%) |
| PHONE R1 | MIXED | 7 | 5 | 1/2/4 (33.3%, 20.0%) | 1/2/4 (33.3%, 20.0%) |
| ADDRESS R18 | EN | 9 | 9 | 0/0/9 (N/A, 0.0%) | 4/0/5 (100.0%, 44.4%) |
| ADDRESS R18 | MS | 9 | 9 | 8/13/1 (38.1%, 88.9%) | 6/0/3 (100.0%, 66.7%) |
| ADDRESS R18 | ZH | 9 | 9 | 0/0/9 (N/A, 0.0%) | 3/0/6 (100.0%, 33.3%) |
| ADDRESS R18 | MIXED | 9 | 9 | 0/0/9 (N/A, 0.0%) | 0/0/9 (N/A, 0.0%) |
| PHONE R2 focus | MIXED | 7 | 5 | 1/2/4 (33.3%, 20.0%) | 4/2/1 (66.7%, 80.0%) |
| ADDRESS R19 focus | ZH | 9 | 9 | 0/0/9 (N/A, 0.0%) | 3/0/6 (100.0%, 33.3%) |
| ADDRESS R19 focus | MIXED | 9 | 9 | 0/0/9 (N/A, 0.0%) | 3/0/6 (100.0%, 33.3%) |
| ADDRESS R18 no postcode | EN | 5 | 3 | 0/0/3 (N/A, 0.0%) | 3/0/0 (100.0%, 100.0%) |
| ADDRESS R18 no postcode | MS | 5 | 3 | 3/2/0 (60.0%, 100.0%) | 3/0/0 (100.0%, 100.0%) |
| ADDRESS R18 no postcode | ZH | 5 | 3 | 0/0/3 (N/A, 0.0%) | 3/0/0 (100.0%, 100.0%) |
| ADDRESS R18 no postcode | MIXED | 5 | 3 | 0/0/3 (N/A, 0.0%) | 3/0/0 (100.0%, 100.0%) |

The focus rows reuse scenes above. The no-postcode pack is separate.
R16 vs R18 on the same 20 no-postcode scenes: 10/0/2 (100.0%, 83.3%) vs 12/0/0 (100.0%, 100.0%)

## Miss triage

One-based receipt order. All stills sampled. These are scene-level diagnostic signals. A nearby field can supply a dual read. They cannot prove whether the target itself was unread, misassociated or localized incorrectly.

| Run | Row | Language | FN | Evidence gap |
|---|---:|---|---:|---|
| PHONE R1 | 1 | EN | 1 | no dual caption |
| PHONE R1 | 2 | EN | 1 | no dual full number |
| PHONE R1 | 3 | EN | 1 | no dual full number |
| PHONE R1 | 4 | EN | 1 | owner or geometry unresolved |
| PHONE R1 | 5 | EN | 1 | owner or geometry unresolved |
| PHONE R1 | 8 | MS | 1 | no dual caption |
| PHONE R1 | 9 | MS | 1 | owner or geometry unresolved |
| PHONE R1 | 10 | MS | 1 | no dual full number |
| PHONE R1 | 15 | ZH | 1 | no dual caption |
| PHONE R1 | 16 | ZH | 1 | no dual full number |
| PHONE R1 | 17 | ZH | 1 | no dual full number |
| PHONE R1 | 18 | ZH | 1 | owner or geometry unresolved |
| PHONE R1 | 22 | MIXED | 1 | no dual caption |
| PHONE R1 | 23 | MIXED | 1 | no dual caption |
| PHONE R1 | 24 | MIXED | 1 | no dual full number |
| PHONE R1 | 26 | MIXED | 1 | owner or geometry unresolved |
| ADDRESS R18 | 2 | EN | 2 | caption or pane unresolved |
| ADDRESS R18 | 3 | EN | 1 | no recognized private caption |
| ADDRESS R18 | 5 | EN | 1 | whole block unresolved |
| ADDRESS R18 | 6 | EN | 1 | whole block unresolved |
| ADDRESS R18 | 11 | MS | 2 | caption or pane unresolved |
| ADDRESS R18 | 14 | MS | 1 | whole block unresolved |
| ADDRESS R18 | 20 | ZH | 2 | caption or pane unresolved |
| ADDRESS R18 | 21 | ZH | 1 | caption or pane unresolved |
| ADDRESS R18 | 23 | ZH | 1 | caption or pane unresolved |
| ADDRESS R18 | 24 | ZH | 2 | caption or pane unresolved |
| ADDRESS R18 | 28 | MIXED | 1 | civic line unresolved |
| ADDRESS R18 | 29 | MIXED | 2 | caption or pane unresolved |
| ADDRESS R18 | 30 | MIXED | 1 | caption or pane unresolved |
| ADDRESS R18 | 31 | MIXED | 1 | civic line unresolved |
| ADDRESS R18 | 32 | MIXED | 1 | caption or pane unresolved |
| ADDRESS R18 | 33 | MIXED | 2 | civic line unresolved |
| ADDRESS R18 | 35 | MIXED | 1 | civic line unresolved |
| PHONE R2 focus | 5 | MIXED | 1 | owner or geometry unresolved |
| ADDRESS R19 focus | 2 | ZH | 2 | caption or pane unresolved |
| ADDRESS R19 focus | 3 | ZH | 1 | caption or pane unresolved |
| ADDRESS R19 focus | 5 | ZH | 1 | caption or pane unresolved |
| ADDRESS R19 focus | 6 | ZH | 2 | caption or pane unresolved |
| ADDRESS R19 focus | 10 | MIXED | 1 | whole block unresolved |
| ADDRESS R19 focus | 11 | MIXED | 2 | caption or pane unresolved |
| ADDRESS R19 focus | 12 | MIXED | 1 | caption or pane unresolved |
| ADDRESS R19 focus | 14 | MIXED | 1 | caption or pane unresolved |
| ADDRESS R19 focus | 15 | MIXED | 1 | whole block unresolved |

## 17 December 2026: unified local candidate R6

[Paired development](P1_UNIFIED_COMPARISON_DEC17_R6.md) | [Acceptance](P1_ACCEPTANCE_DEC17_R6.md) | [Video manifest](P1_VIDEO_MANIFEST_DEC17.csv) | [P3 handoff](P1_P3_HANDOFF_DEC17_R6.md)

v10 remains selected. No independent recorded acceptance has been verified.

## 17 December 2026: unified local candidate R7

[Paired development](P1_UNIFIED_COMPARISON_DEC17_R7.md) | [Acceptance](P1_ACCEPTANCE_DEC17_R7.md) | [Video manifest](P1_VIDEO_MANIFEST_DEC17.csv) | [P3 handoff](P1_P3_HANDOFF_DEC17_R7.md)

v10 remains selected. No independent recorded acceptance has been verified.

## 17 December 2026: R13 geometry continuation

See [the new measured R13 continuation](P1_R13_SHAPE_CONTINUATION_DEC17.md), [acceptance addendum](P1_SHAPE_ACCEPTANCE_DEC17_R13.md) and [P3 shape handoff](P1_P3_SHAPE_HANDOFF_DEC17_R13.md). The R7 section and earlier results are preserved.


## 17 December 2026 | Local R23 checkpoint (OPEN only, release withheld)

The branch base remains 9b9fcf0 and the installed endpoint remains v10. The isolated P1 code now corroborates multilingual delivery fields with native stroke checks and an optional local locality reader. See the [R23 implementation, exact commands and before/after evidence](P1_Source_Grid_Dec17_R23.md) and the [P3 test boundary](P1_P3_Source_Handoff_Dec17_R23.md). This replaces no historical evidence.

Same-input v10 → R23, TP/FP/FN: primary PHONE 2/11/18 → 20/0/0; primary ADDRESS 8/13/28 → 36/0/0; no-postcode 3/2/9 → 12/0/0. Dual forms: PHONE 5/11/15 → 16/0/4; ADDRESS 4/2/16 → 16/0/4. Shifted forms: PHONE 0/0/40 → 27/0/13, ADDRESS 0/0/40 → 19/0/21. Recall by language (EN, MS, ZH, MIXED): PHONE 60/70/70/70%; ADDRESS 40/40/80/30%. All of these are development-only.

409 software checks passed with one dependency warning. One-rectangle feasibility and printed-stroke replay are separate from detection and export. Burst hints selected 12/12 visible dual-label frames, but Chinese address misses persisted; review drafts were saved without completing review. No independent or recorded acceptance. No change to P3. The local-only kit is under P1_Design_Kit/Source_Grid_R23/.


## 19 December 2026 — R447/R448/R449 current-code fictional development batches

These are three independent synthetic still-image batches, scored with one-to-one same-class IoU >=0.50. Each source image contains one PHONE and one ADDRESS target for its language. They are development data, not recorded video and not blind acceptance. Raw predictions and truth remain separate under `evaluation/private/p1-dev-r447-fresh-layouts/`, `p1-dev-r448-independent-layouts/`, and `p1-dev-r449-independent-batch/`.

| Batch | Group | Samples | TP | FP | FN | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|
| R447 | English PHONE | 2 | 2 | 0 | 0 | 100% | 100% |
| R447 | English ADDRESS | 2 | 2 | 0 | 0 | 100% | 100% |
| R447 | Malay PHONE | 2 | 2 | 0 | 0 | 100% | 100% |
| R447 | Malay ADDRESS | 2 | 2 | 0 | 0 | 100% | 100% |
| R448 | English PHONE | 2 | 2 | 0 | 0 | 100% | 100% |
| R448 | English ADDRESS | 2 | 2 | 0 | 0 | 100% | 100% |
| R448 | Malay PHONE | 2 | 2 | 0 | 0 | 100% | 100% |
| R448 | Malay ADDRESS | 2 | 2 | 0 | 0 | 100% | 100% |
| R449 | English PHONE | 6 | 6 | 0 | 0 | 100% | 100% |
| R449 | English ADDRESS | 6 | 6 | 0 | 0 | 100% | 100% |
| R449 | Malay PHONE | 6 | 6 | 0 | 0 | 100% | 100% |
| R449 | Malay ADDRESS | 6 | 6 | 0 | 0 | 100% | 100% |
| Combined | English PHONE | 10 | 10 | 0 | 0 | 100% | 100% |
| Combined | English ADDRESS | 10 | 10 | 0 | 0 | 100% | 100% |
| Combined | Malay PHONE | 10 | 10 | 0 | 0 | 100% | 100% |
| Combined | Malay ADDRESS | 10 | 10 | 0 | 0 | 100% | 100% |

R447 initially had one Malay PHONE and one Malay ADDRESS miss. A larger colon/separator search stabilized source-frame localization under a one-pixel OCR box height change, and ADDRESS scheduling now prefers a whitespace-preserving primary read when a duplicate compact read is harder to localize. R449 initially had English PHONE 5/6, English ADDRESS 4/6, Malay PHONE 5/6, and Malay ADDRESS 2/6. Explicit field aliases, address structures, wider field association and bounded compact-inline value localization improved the current replay to 6/6 in each cell. Crop OCR disagreement remains reviewable. No phone digits are altered.

R449's pixel audit separately measured target ink coverage of 99.92% EN PHONE, 100% EN ADDRESS, 99.65% MS PHONE, and 100% MS ADDRESS. Automatic boxes covered zero non-target ink pixels in all four cells, including the tracking, postcode and route control text. One duplicate ADDRESS review proposal remained in MS `ms_a`, overlapping an automatic address proposal. These still-image pixels do not establish temporal coverage or exported-video protection.

Commands, from repository root, with `.venv311` and the current CPU RapidOCR model available:

```powershell
$env:PYTHONPATH='.'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r447-fresh-layouts/replay.py
.venv311\Scripts\python.exe evaluation/private/p1-dev-r448-independent-layouts/replay.py
.venv311\Scripts\python.exe evaluation/private/p1-dev-r449-independent-batch/replay.py
.venv311\Scripts\python.exe -m pytest backend/tests/ai -q --ignore=backend/tests/ai/test_synthetic_carrier_cadence.py
```

Latest full backend result after the compact-address and phone-geometry fixes is 446 passed with one non-failing Starlette/httpx deprecation warning. The PyAV-dependent cadence test now ran as part of the full suite. These small generated sets are an encouraging development result, not sufficient evidence for the P1 acceptance gate or blind video evaluation. Full recorded-video and decoded-export acceptance remains pending.

## R450–R451 continuation

R450 compared standard upload sampling with the new motion-triggered supplemental sampler on a fictional 5s/50-frame video. The original fixed grid sampled 5 frames and missed two one-frame off-grid label appearances. The current candidate retained all fixed-grid samples and added 1400ms and 3400ms after localized change detection, sampling 7 frames total. Both events were auto-detected with 0ms first-hit delay and IoU .632. A two-frame grid-aligned appearance was also detected at 0ms and IoU .632. A context-free number remained UNCERTAIN and is excluded from automatic detection success. Same clip and R450 receipts are under `evaluation/private/p1-dev-r450-brief-upload-video/run-{002,003}/`. The experiment establishes behavior for these generated events only. Broader motion-trigger cost/false-trigger performance is pending.

The current analyzer still returns HTTP 409 for render/export. R450 produced no redacted output, so proposal timelines do not establish exported masking or temporal privacy protection.

R451 adds 8 newly generated, source-disjoint still images with unfamiliar field aliases and multiline English/Malay addresses. Latest same-class one-to-one IoU >=.50 metrics are:

| Group | N | TP | FP | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| English PHONE | 4 | 4 | 0 | 0 | 100% | 100% |
| English ADDRESS | 4 | 4 | 0 | 0 | 100% | 100% |
| Malay PHONE | 4 | 4 | 0 | 0 | 100% | 100% |
| Malay ADDRESS | 4 | 4 | 0 | 0 | 100% | 100% |

The R451 automatic pixel audit measured target ink coverage of 99.90%, 100%, 99.82%, and 100% in the four cells in table order. Automatic boxes covered zero non-target ink pixels. One English ADDRESS duplicate review-only proposal remains. It covers 31.6% of that target's ink in addition to the automatic proposal and is not an automatic hit. Per-scene CPU latency ranged 2.57–6.54s. R451 is synthetic development evidence, N=4 per cell. R447/R448/R449 still require replay against the latest shared code before the 4-batch pool can be stated for the current candidate.

Current changed-path focused tests passed with `backend/tests/ai/test_p1_*.py` (267 passed) and `backend/tests/p3/test_motion_sampler.py` (3 passed). Full regression and frontend validation are pending after the R450/R451 implementation changes.


## R452 final current-code sampled-video development result

The final current-code run is `evaluation/private/p1-dev-r452-video-batch/run-006/`. It contains four fictional, source-disjoint 3-second MP4 files, two English and two Malay. `run.py` performs actual local upload/analyze using TestClient and PyAV, and `frame_metrics.json` scores only frames actually scanned. It uses one-to-one same-class matching at IoU >=0.50.

| Group | Scanned samples | Positive target samples | Negative scanned samples | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| English PHONE | 12 | 6 | 6 | 6 | 0 | 0 | 100% | 100% |
| English ADDRESS | 12 | 6 | 6 | 6 | 0 | 0 | 100% | 100% |
| Malay PHONE | 12 | 6 | 6 | 6 | 0 | 0 | 100% | 100% |
| Malay ADDRESS | 12 | 6 | 6 | 6 | 0 | 0 | 100% | 100% |

All four clips sampled at 0, 1000, 1200, 1400, 1500 and 2000ms. Source timeline audit records 13/13 readable target-visible frames with proposals per clip, including brief re-entry, and no readable visible source frame without a proposal. This is proposal coverage, not rendered protection. Source-pixel audit records 100% automatic target ink coverage, 0 automatic non-target ink pixels, no blank-frame mask pixels and maximum mask area fraction 6.65%. `/export` returned 409 on all clips, so there is no output to decode or verify. Detailed machine evidence is in `run-006/frame_metrics.json`, `summary.json`, and `pixel_temporal_audit.json`.

This small generated development batch is not recorded acceptance, and its scanned-sample recall does not measure unsampled time. R447/R448/R449/R451 same-revision still-image development batches each also score 100% in all four cells, N=14 per cell combined. The full backend suite passed 457 tests; contract check passed; frontend passed 33 tests and built successfully. The formal blind remains sealed. No same-input v10 comparison or fictional phone-recorded held-out result is available. Do not promote these numbers to final acceptance.


## Frozen v10 paired development comparison — R451 (not held-out)
- Verified every file listed by `evaluation/private/p1-localization-v10/pin.json`: 21/21 SHA-256 matches. Copied the exact R451 source images, truth and ink masks into isolated `evaluation/private/p1-v10-current-r451-paired-dev/{v10,current}/` directories and ran the identical replay script against the pinned snapshot and current candidate. This data was already used during development, so this is a paired regression comparison only, not an independent evaluation. Original R451 receipts were not overwritten.
- At same-class IoU >=.50, each group has N=4 targets. Pinned v10: EN PHONE 0/0/4 (precision undefined, recall 0%); EN ADDRESS 0/0/4 (undefined, 0%); MS PHONE 1/1/3 (50%, 25%); MS ADDRESS 0/0/4 (undefined, 0%). Current: all groups 4/0/0 (100% precision/recall).
- Pixel audit shows pinned v10 automatic target ink coverage EN PHONE 0%, EN ADDRESS 0%, MS PHONE 49.39%, MS ADDRESS 0%; current is 99.90%, 100%, 99.82%, 100%. V10 automatic non-target ink covered 344 pixels in MS PHONE; current covered zero in all groups. Current also generated no duplicate review-only proposals on these inputs.
- Commands/reproduction: run the shared `replay.py` from each isolated data directory with the corresponding `PYTHONPATH`. Pinned command used `.venv311\Scripts\python.exe` and `PYTHONPATH` set to `evaluation/private/p1-localization-v10/snapshot`; current used the same interpreter with `PYTHONPATH='.'`. Exact outputs and copied inputs are private at `evaluation/private/p1-v10-current-r451-paired-dev/`.

## 20 December 2026 main integration, paired video replay and export verification

The user authorized integrating `origin/main` at `2bfd8ef`. Main's P3 implementation is present in the feature worktree and the merge is still uncommitted. The P1 runtime remains the feature branch's existing inference implementation. `backend/app/video/analyze.py` calls the shared `scan_frame`; Studio submits adaptive sampling. The P3 output worker now renders, decodes and OCR-verifies a separate MP4, requires review and explicit confirmation, and gates export. No source media is modified.

A fresh isolated R452 replay was generated at `evaluation/private/p1-main-adaptive-padding-r452/run-001/`. It used four fictional 3-second clips, 30 decoded source frames each, and adaptive sample times `[0,1000,1300,1400,1700,2700]` ms. At one-to-one same-class IoU >=0.50, every group had 12 sampled frames (6 positive and 6 negative), TP=6, FP=0, FN=0, precision=100%, recall=100%. The single-frame return at 1400ms was sampled and detected with 0ms delay. This remains a small synthetic development batch. It is not independent recorded acceptance.

The same four source videos and six timestamps were replayed directly through the pinned v10 snapshot and current P1 scanner. Each English/Malay PHONE/ADDRESS group had 12 scanned samples, 6 positive and 6 negative. Current scored 6/0/0 in all four cells. V10 scored English PHONE 0/0/6, English ADDRESS 0/0/6, Malay PHONE 0/0/6, and Malay ADDRESS 0/1/6 (TP/FP/FN). Current inference scan latency was mean 3114.6ms, p50 2009.7ms, p95 8038.5ms. V10 measured mean 1408.6ms, p50 1030.1ms, p95 3858.2ms. These timings cover `scan_frame` only on the local CPU, not end-to-end upload/render. Current detection improved on this synthetic comparison with a substantial latency cost. Do not claim real-time performance. Full receipts, exact frame hashes and predictions are in `evaluation/private/p1-r452-v10-video-paired/`.

The isolated real API pipeline test used scripted decisions only to exercise the review endpoint. All four videos reached `ready_for_confirmation`, the independent output verifier returned `passed` after 15 frames and 10 mask intervals per clip, each export was blocked with HTTP 409 before confirmation and returned HTTP 200 afterward. The downloaded MP4s each decoded to 30 frames and 3000ms. This is an API and verification integration test, not human-review evidence or recorded accuracy acceptance. Detailed receipt and output hashes are in `evaluation/private/p1-render-export-r452/pipeline-summary.json`. These clips have no audio. The P3 provider suite separately exercises AAC audio preservation and variable-frame-rate output.

Source-ink audit on the same generated clips found 100% target-ink coverage across visible frames, no blank-frame mask pixels, and at most 7.37% of a frame covered. Three clip audits reported zero non-target ink pixels under masks; the Malay apartment-address example covered 52 non-target ink pixels. This indicates a small remaining adjacent-text overlap. Keep it visible in reports and continue reducing collateral without compromising target coverage. The conservative mask-area figure is separate from classification precision and recall.

The confirmed-padding change in `backend/app/video/tracking.py` adds only a minimum larger margin for low-confidence detections and uncertainty retains a larger margin. Regression tests pass. Latest suite results after merge and this change are 472 backend tests passed, `scripts/export_contracts.py --check` passed, 33 frontend tests passed, production build passed, and `git diff --check` passed. Build emitted two upstream Rollup annotation warnings and the backend emitted one Starlette/httpx deprecation warning.

Remaining acceptance gaps are material. No new independent fictional phone-recorded footage has been supplied or evaluated, so the four mandatory >90% targets are unverified outside generated development data. The formal blind test remains sealed. Current CPU latency is high and slower than v10 on paired samples. No post-freeze final blind test has run. The merge has not been committed, and no commit or push has been made.

Reproduce from the repository root with `.venv311` and cached CPU models:

```powershell
$env:PYTHONPATH='.'
.venv311\Scripts\python.exe evaluation/private/p1-main-adaptive-padding-r452/run.py
.venv311\Scripts\python.exe evaluation/private/p1-render-export-r452/run_pipeline.py
.venv311\Scripts\python.exe evaluation/private/p1-r452-v10-video-paired/replay.py
.venv311\Scripts\python.exe -m pytest backend/tests -q
.venv311\Scripts\python.exe scripts/export_contracts.py --check
Push-Location frontend; npm test -- --run; npm run build; Pop-Location
```

For the paired v10 replay, use the same `replay.py` with `R452_DATA` set to `evaluation/private/p1-main-adaptive-padding-r452/run-001`, `OUT_DIR` set to `evaluation/private/p1-r452-v10-video-paired/v10`, `PYTHONPATH` set to `evaluation/private/p1-localization-v10/snapshot`, and working directory `evaluation/private/p1-localization-v10/snapshot`.

## 20 December 2026 — tighter mask guard and decoded output check

After the first export integration run, source ink localization identified a 52-pixel non-target overlap in one Malay ADDRESS box. The cause was a 2-pixel high-confidence horizontal tracking margin just touching a compact adjacent label. In `backend/app/video/tracking.py`, the high-confidence horizontal margin was reduced; low-confidence and uncertain detections retain larger protective padding. Focused temporal/sampling tests passed, 6/6.

A fresh isolated run of the same R452 generator verified that every language/field group remained at 6 TP, 0 FP, 0 FN from 12 sampled frames (six positive, six negative). Target ink coverage stayed 100%, non-target ink under masks fell to zero in all four clips, blank frames remained unmasked, and maximum mask area was 7.3336%. This is a targeted development regression on reused generator rules, not an independent accuracy test.

The full P3 render/verify/confirm/export integration was repeated against that tightened candidate. All four outputs passed verification and retained 30 frames/3000ms. Before confirmation export returned 409 and after explicit confirmation returned 200. A new pixel audit decoded every output frame. All target-mask ink pixels were darkened, minimum black fraction inside solid mask rectangles was 99.73%, 100%, 100%, and 99.98% for ENa, ENb, MSa and MSb, respectively. No blank frame received mask pixels. The source mask rectangles contained zero non-target ink pixels in this replay. This is synthetic evidence only.

Latest backend validation after this change passed 472 tests and the contract snapshot check. The frontend suite/build remain passing from the preceding same-tree run (33 tests and successful production build); no frontend source changed since then. `git diff --check` passed.

Reproduce the isolated candidate and decoded output checks:

```powershell
$env:PYTHONPATH='.'
.venv311\Scripts\python.exe evaluation/private/p1-main-adaptive-padding-r452-tight/run.py
.venv311\Scripts\python.exe evaluation/private/p1-dev-r452-video-batch/audit_pixels.py evaluation/private/p1-main-adaptive-padding-r452-tight/run-001
.venv311\Scripts\python.exe evaluation/private/p1-render-export-r452-tight/run_pipeline.py
.venv311\Scripts\python.exe evaluation/private/p1-render-export-r452-tight/audit_decoded.py
```

The browser smoke itself is not yet accepted. Its first Edge launch failed under the managed sandbox. A Chrome retry reached Studio and observed the expected early export 409, but the smoke did not finish before its 240-second timeout. The test helper was corrected to click dynamic Accept buttons without stale indices, and frontend tests/build pass. The generated video browser path needs better step logging and a latency diagnosis. API-level pipeline checks passed separately.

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

## 20 December 2026 — v2 development stability and paired v10 comparison

The current candidate is `my_v6` rules with `fusion_v10`, `features_v1` and the existing `lr_my_v1` model. The v10 baseline snapshot remains unchanged (`my_v2`/`fusion_v9`). The synthetic generator is now `synthetic_my_v2` because the previous generator could emit invalid `010` mobile prefixes. V1 datasets and manifests were preserved. R461's affected batch is retained only as defect evidence and excluded from accuracy acceptance.

### Independent synthetic batches

R462 and R463 each use four fresh, source-disjoint 12-second fictional videos with adjacent order/tracking/route/postcode negatives, movement, exit/re-entry, and two one-frame appearances at 4500 and 4800ms. R463 changes labels and value offsets relative to R462. Each denominator is scanned positive/negative target samples. Matching is one-to-one, same-class, IoU >= 0.50. UNCERTAIN and review masks are excluded from TP.

| Batch | Cell | TP | FP | FN | Positive | Negative | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| R462 | EN PHONE | 23 | 0 | 0 | 23 | 20 | 100% | 100% |
| R462 | EN ADDRESS | 23 | 0 | 0 | 23 | 20 | 100% | 100% |
| R462 | MS PHONE | 29 | 0 | 0 | 29 | 20 | 100% | 100% |
| R462 | MS ADDRESS | 29 | 0 | 0 | 29 | 20 | 100% | 100% |
| R463 | EN PHONE | 24 | 0 | 0 | 24 | 20 | 100% | 100% |
| R463 | EN ADDRESS | 23 | 0 | 1 | 24 | 20 | 100% | 95.8% |
| R463 | MS PHONE | 30 | 0 | 0 | 30 | 20 | 100% | 100% |
| R463 | MS ADDRESS | 30 | 0 | 0 | 30 | 20 | 100% | 100% |

Both batches independently clear the four >90% gates. This establishes limited synthetic development stability for two v2 batches, not recorded-video or blind acceptance. The single R463 EN ADDRESS frame FN remains in raw metrics even though neighbouring masks provide full timeline ink coverage.

### Paired raw v10 comparison on R463

The v10 snapshot and current candidate were each run on the exact same R463 source videos, source hashes and adaptive sample timestamps. Both raw reports are under `evaluation/private/p1-dev-r463-moving-video/v10-paired/report.json` and `current-paired/report.json`. No UNCERTAIN proposal counts as a hit.

| Cell | v10 TP/FP/FN | v10 positive/negative | v10 P/R | Candidate TP/FP/FN | Candidate positive/negative | Candidate P/R |
|---|---:|---:|---:|---:|---:|---:|
| EN PHONE | 11/0/13 | 24/20 | 100%/45.8% | 24/0/0 | 24/20 | 100%/100% |
| EN ADDRESS | 13/0/11 | 24/20 | 100%/54.2% | 23/0/1 | 24/20 | 100%/95.8% |
| MS PHONE | 19/0/11 | 30/20 | 100%/63.3% | 30/0/0 | 30/20 | 100%/100% |
| MS ADDRESS | 12/5/18 | 30/20 | 70.6%/40.0% | 30/0/0 | 30/20 | 100%/100% |

Paired direct inference latency was close on this local CPU run. v10 mean 1938.2ms, p50 2044.1ms and p95 4115.4ms. Candidate mean 1936.9ms, p50 2037.7ms and p95 4131.9ms. This is inference wall time on the same sampled frames. It does not establish real-time processing or whole-job throughput. The paired comparison measures raw classification only. Candidate full-video source-pixel audit is separate and reports 100% target ink coverage, zero collateral pixels and no blank-frame masks in R463.

### Current API pipeline and limits

The latest R463 Malay compact video completed the current detection-to-review-to-render-to-export API flow. Scripted acceptance was only a pipeline exercise and is not human review. Verification passed 49 decoded/checkpoint frames across 38 intervals. Export returned 409 before confirmation and 200 after confirmation. The final file decoded to all 120 frames and 12.0 seconds. Receipt and hashes are under `evaluation/private/p1-integration-r463/pipeline.json`. R463 source-pixel audit is not a substitute for recorded footage. Native browser Studio E2E remains incomplete after an earlier 240-second timeout. Physical fictional phone-recorded acceptance is pending.

The actual exported MP4 was independently decoded and checked against its source truth masks and accepted keyframes. All PHONE/ADDRESS target ink was inside active export masks. All 471,239 target ink pixels decoded at grayscale <=32 and none decoded above 32. No target ink was outside masks, no non-target ink was inside masks, and blank-frame mask area was zero. The audit is `evaluation/private/p1-integration-r463/run-002/decoded-pixel-audit.json`. This is one fictional synthetic clip with scripted decisions.

Reproduction commands from repository root:

```powershell
$env:PYTHONPATH='.'
$env:P1_RUN_OUTPUT='evaluation/private/p1-dev-r462-replay-001'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r462-moving-video/run_r462.py
$env:P1_RUN_OUTPUT='evaluation/private/p1-dev-r463-replay-001'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r463-moving-video/run_r463.py
$env:PS_ROOT=(Get-Location).Path
$env:P1_RUN_OUTPUT=Join-Path $env:PS_ROOT 'evaluation/private/p1-dev-r463-moving-video/current-paired-replay-001'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r463-moving-video/paired_current.py
$env:PS_ROOT=(Get-Location).Path; $env:PYTHONPATH=Join-Path $env:PS_ROOT 'evaluation/private/p1-localization-v10/snapshot'
$env:P1_RUN_OUTPUT=Join-Path $env:PS_ROOT 'evaluation/private/p1-dev-r463-moving-video/v10-paired-replay-001'
Push-Location evaluation/private/p1-localization-v10/snapshot
try { & (Join-Path $env:PS_ROOT '.venv311/Scripts/python.exe') (Join-Path $env:PS_ROOT 'evaluation/private/p1-dev-r463-moving-video/paired_v10.py') } finally { Pop-Location }
$env:P1_RUN_OUTPUT=Join-Path $env:PS_ROOT 'evaluation/private/p1-integration-r463/replay-001'
.venv311\Scripts\python.exe evaluation/private/p1-integration-r463/run_pipeline_audit.py
.venv311\Scripts\python.exe evaluation/private/p1-integration-r463/audit_export.py
.venv311\Scripts\python.exe -m pytest backend\tests -q
.venv311\Scripts\python.exe scripts\export_contracts.py --check
Push-Location frontend; npm test -- --run; npm run build; Pop-Location
```
# R462–R463 re-evaluation on current my_v7 runtime

The invalid Malaysian `010` prefix discovered in the synthetic generator prompted a runtime regex correction. Rules version `my_v7` rejects `010` while retaining valid mobile formats. The previous R462/R463 metrics above were produced before this correction. Both source-disjoint fictional batches were therefore replayed with the current `my_v7` / `fusion_v10` runtime. Their source video hashes were unchanged. The R463 replay also used the same adaptive timestamps as the pinned v10 comparison.

| Batch | Cell | TP | FP | FN | Positive samples | Negative samples | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| R462-v7 | English PHONE | 23 | 0 | 0 | 23 | 20 | 100% | 100% |
| R462-v7 | English ADDRESS | 23 | 0 | 0 | 23 | 20 | 100% | 100% |
| R462-v7 | Malay PHONE | 29 | 0 | 0 | 29 | 20 | 100% | 100% |
| R462-v7 | Malay ADDRESS | 29 | 0 | 0 | 29 | 20 | 100% | 100% |
| R463-v7 | English PHONE | 24 | 0 | 0 | 24 | 20 | 100% | 100% |
| R463-v7 | English ADDRESS | 23 | 0 | 1 | 24 | 20 | 100% | 95.8% |
| R463-v7 | Malay PHONE | 30 | 0 | 0 | 30 | 20 | 100% | 100% |
| R463-v7 | Malay ADDRESS | 30 | 0 | 0 | 30 | 20 | 100% | 100% |

Scoring is one-to-one, same class, IoU >= 0.50 on sampled frames. R462 used 43 English and 49 Malay sampled frames. R463 used 44 English and 50 Malay sampled frames. All event records, including two one-frame appearances at 4500 and 4800ms in the same second, were sampled and detected at 0ms first-hit delay. The scheduler maintained its two-extra-scans-per-rolling-second cap and the independent baseline scan. The generator v2 excluded invalid `010` phone labels. Unsupported labels remain in the data as generalization tests.

Full source-frame pixel audits on R462-v7 and R463-v7 both measured 100% PHONE and ADDRESS glyph coverage, zero adjacent non-target ink masked, and zero mask pixels on blank frames. Maximum per-frame mask area was 10.18% on R462 and 10.75% on R463. This is synthetic development evidence. It does not establish performance on recorded videos.

R463-v7 was paired with the pinned v10 snapshot against identical source hashes and timestamps. The v10 TP/FP/FN counts remain EN PHONE 11/0/13, EN ADDRESS 13/0/11, MS PHONE 19/0/11, and MS ADDRESS 12/5/18. Current my_v7 counts are 24/0/0, 23/0/1, 30/0/0 and 30/0/0, respectively. Candidate mean/p50/p95 scan latency was 1042/1154/2188ms for the direct paired scanner, with 0 failed scans. The earlier full-upload-profile latency used a different call path, so the two timing samples should not be conflated. No real-time throughput is claimed.

The current-version API workflow on R463 `ms_compact` reached ready-for-confirmation after the scripted integration decisions, passed 49 frame and 38 interval verification checks, blocked pre-confirmation export with HTTP 409, then allowed HTTP 200 export after confirmation. Decoding yielded 120 frames over 12 seconds. The export audit found 100% target glyph coverage, all 471,239 target pixels inside masks at grayscale <=32, zero target ink outside masks, zero adjacent non-target ink masked, and zero blank-frame mask area. This remains a scripted integration test, not human review or recorded acceptance. Receipts are under `evaluation/private/p1-dev-r462-v7-run-003/`, `evaluation/private/p1-dev-r463-v7-run-001/` and `evaluation/private/p1-integration-r463/my-v7-run-001/`.

Reproduction commands from the repository root:

```powershell
$env:PYTHONPATH='.'
$env:P1_RUN_OUTPUT='evaluation/private/p1-dev-r462-v7-run-003'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r462-moving-video/run_r462.py
.venv311\Scripts\python.exe evaluation/private/p1-dev-r462-moving-video/replay_one.py evaluation/private/p1-dev-r462-v7-run-003 ms_compact
.venv311\Scripts\python.exe evaluation/private/p1-dev-r462-moving-video/evaluate_partial.py evaluation/private/p1-dev-r462-v7-run-003
$env:P1_RUN_OUTPUT='evaluation/private/p1-dev-r463-v7-run-001'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r463-moving-video/run_r463.py
.venv311\Scripts\python.exe evaluation/private/p1-dev-r462-moving-video/evaluate_partial.py evaluation/private/p1-dev-r463-v7-run-001
$env:PS_ROOT=(Get-Location).Path
$env:P1_RUN_DATA=(Resolve-Path 'evaluation/private/p1-dev-r463-v7-run-001').Path
$env:P1_RUN_OUTPUT='evaluation/private/p1-dev-r463-v7-run-001/current-paired-v7'
.venv311\Scripts\python.exe evaluation/private/p1-dev-r463-moving-video/paired_current.py
```

Two independent generated video batches now exceed the four accuracy gates. Formal blind acceptance remains sealed. Fresh fictional phone-recorded English and Malay footage is still needed for recorded acceptance. Browser Studio end-to-end acceptance and a meaningful CPU/memory reduction remain incomplete. The current 1–2 second scan latency and roughly 1.7GB private working memory in the updated profile remain material constraints. Do not mark P1 complete from synthetic results alone.

The automated browser smoke attempt could not start Edge because the browser process exited with a Crashpad pipe error. The desktop Chrome fallback could not reach the local service and returned `ERR_CONNECTION_TIMED_OUT`. No browser workflow completion is claimed.


## R466 frozen-candidate closeout

Final regression after freeze passed 494 backend tests, 33 frontend tests, shared contract snapshot validation and the frontend production build. The local browser Studio opened the fictional H.264 fixture and showed source-frame masks, the timeline and candidate review list. Scripted integration decisions were applied to 26 detection candidates. Ten tracking-gap review intervals remained open, so the completion safeguard was preserved and browser render/export was not run. Existing isolated API export and decoded-pixel audit results are separate evidence and do not establish browser export acceptance. Formal blind evaluation and physical recorded-video acceptance remain pending. CPU performance remains 1042/1154/2188ms mean/p50/p95 over 158 direct scanner samples; a small profile reached about 965MB working set and 1.71GB private bytes. No optimization was pursued after the candidate freeze.
