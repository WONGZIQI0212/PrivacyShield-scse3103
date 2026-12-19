> Local Windows review kit: P1_Design_Kit/Source_Grid_R23/. Artifact filenames below refer to that folder. The ignored kit does not travel with Git.

# P1 recorded evaluation | Source-grid study R23

17 December 2026 · feature/p1-recorded-evaluation · base 9b9fcf07e40c20399f5a05f9f10f5ff35840fcd5

**Release gate: FAIL on OPEN development. Recorded acceptance: BLOCKED.** v10 remains selected. R23 is a disconnected evaluation entry point, not the service installed on teammates' machines. No promotion, staging, commit, push, merge or deployment is justified. The stricter user gate is ≥98% precision and ≥98% recall separately in all eight language–field cells, not a pooled score or a change to the proposal baseline. Applying it on known synthetic development inputs is a diagnostic only.

## What changed

1. Preserve v10 and compare it on the very same source arrays. The existing path uses local RapidOCR, preprocessing, Malaysian context/format rules, spatial association and the existing classifier. No weights were changed or trained. An extra local PP-OCR recognizer is independent evidence, not a new public interface. R13 remains intact.
2. R18 uses native paper support to bound validated text, preserves punctuation, and restores an already confirmed two-line legacy address only with complete line reads, compatible administrative geography and containment. One mixed development address recovered 5,854/5,854 value-core pixels at IoU 0.94962 with 382/3,420 self-caption core pixels and 0/21,177 other core pixels. That is one measured example, not a general coverage rate.
3. R19–R21 link six roles on the local paper axes: a destination heading, address cue, civic line, locality, contact cue and printed number. Require a unique, locally scoped assignment and corroboration. Administrative conflicts, unexpected rows, ambiguous or incomplete readings, or an unsafe envelope prevent promotion. The detector is not told the language, fixture, split, case number, layout family, filename, target regions or expected values.
4. The R21 graph missed one mixed-language pair. A Han-only retry in R22 did not recover it: the disagreement was an accented Latin character. R23 accepts one non-ASCII letter disagreement in a locality only after an exact postcode, repeated primary readings, local geographic compatibility and two confident English EasyOCR reads matching the primary. No numeral is substituted. If the accessory model fails, its evidence is not used. No language-wide EasyOCR semantic claim is made.
5. Disjoint source strips are separate **review drafts**. First protect competing polygons, then constrained neighbouring ink. If ambiguous, do not clip a value. Blank-padding-only and connected-stroke alternatives are tested separately. Edge completion never narrows the original mask suggestion. The bounded transition experiment supplies offline timestamps, not a production change to P3.

## Matched OPEN runs

| Set | Images | v10 TP / FP / FN | R23 TP / FP / FN | P | R | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| Primary phone | 28 | 2 / 11 / 18 | 20 / 0 / 0 | 100.0% | 100.0% | 100.0% |
| Primary address | 36 | 8 / 13 / 28 | 36 / 0 / 0 | 100.0% | 100.0% | 100.0% |
| No postcode | 20 | 3 / 2 / 9 | 12 / 0 / 0 | 100.0% | 100.0% | 100.0% |
| Dual forms / Phone | 28 | 5 / 11 / 15 | 16 / 0 / 4 | 100.0% | 80.0% | 88.9% |
| Dual forms / Address | 28 | 4 / 2 / 16 | 16 / 0 / 4 | 100.0% | 80.0% | 88.9% |
| Shifted forms / Phone | 48 | 0 / 0 / 40 | 27 / 0 / 13 | 100.0% | 67.5% | 80.6% |
| Shifted forms / Address | 48 | 0 / 0 / 40 | 19 / 0 / 21 | 100.0% | 47.5% | 64.4% |

Each source hash, language and baseline score was checked across revisions. Matching is one-to-one within each annotated class, IoU ≥0.50. Absent, unscanned or uncertain-only positives are misses; wrong extra confirmations are FP. A missing denominator is N/A. The primary tests score their designated field, not an exhaustive two-class benchmark. The separate fully annotated dual and shifted forms score both. Do not sum overlapping breakdowns.

| Shifted OPEN | EN | MS | ZH | MIXED |
| --- | --- | --- | --- | --- |
| PHONE | 6/10 | 7/10 | 7/10 | 7/10 |
| ADDRESS | 4/10 | 4/10 | 8/10 | 3/10 |

Full precision, recall, F1, TP, FP, FN and denominator information is in by_language.csv. case_level.csv holds each source hash and revision. dense_failure_audit.csv links each of the 120 dual/shift targets to the single-rectangle test and source veto. Four nonconforming synthetic landlines remain FN in the original dual test. Separate counterfactual cases retained 4/4 eligible hits and no hard confirmation on the eight excess-digit or opposing-context controls. Do not delete or relabel the original targets.

## Original seven image-level cases

| Label condition | Historical | v10 | R23 |
| --- | --- | --- | --- |
| brackets | UNCERTAIN | PHONE | PHONE |
| plain | UNCERTAIN | UNCERTAIN | UNCERTAIN |
| address_en | UNCERTAIN | ADDRESS | ADDRESS |
| unit | UNCERTAIN | ADDRESS | ADDRESS |
| unlabelled | UNCERTAIN | UNCERTAIN | UNCERTAIN |
| tracking | UNCERTAIN | None | None |
| postcode | UNCERTAIN | None | None |

These are output categories, not localisation labels. Legacy replay compares all 21, preserving v10 categories, two separate numbers and the 14 originally expected outputs. Bare unlabelled values remain for inspection. Removing unsupported alerts on a reference or postcode must not suppress a real neighbouring field. The two-engine smoke and four-context examples are historical; they are not a new recorded benchmark.

## Protective coverage is separate

| Set | Field | Fully covered by typed or review proposal | Targets | Uncertain candidates on frames |
| --- | --- | --- | --- | --- |
| Primary phone | PHONE | 18 | 20 | 90 |
| Primary address | ADDRESS | 36 | 36 | 100 |
| No postcode | ADDRESS | 12 | 12 | 23 |
| Dual forms | PHONE | 17 | 20 | 47 |
| Dual forms | ADDRESS | 13 | 20 | 47 |
| Shifted forms | PHONE | 39 | 40 | 137 |
| Shifted forms | ADDRESS | 36 | 40 | 137 |

The complete-line test checks annotated line **area**. The uncertainty burden is a frame total, repeated across field rows if both are annotated. Do not add it across fields. One geometric hit can still omit thin strokes. For exact source glyphs the core is opacity above 63/255, and inclusive ink means any opacity above zero:

| Matched subset | Typed hits | Complete core | Complete inclusive | Other-field core pixels |
| --- | --- | --- | --- | --- |
| Automatic | 78 | 77 | 70 | 0 |
| Review expansion | 78 | 78 | 75 | 0 |

The expansion did not introduce a new caption or other-field core pixel. This does not make pre-existing overreach disappear. Three matched dual-form phone envelopes already exceeded the caption budget. The OCR contact estimators are not perfect substitutes for the labelled raster. Keep this candidate isolated. Of 7 rejected original group drafts, 2 additional drafts were verified to cover all core ink with zero caption or other core spill. These follow-ups are not part of the earlier automatic counts or standard group draft column.

A separate diagnostic reconstituted the printed layers of 76 fully labelled rasters, verifying the source hashes. Even the *smallest* axis-aligned box enclosing every core pixel overlaps forbidden ink or more than 12.5% of its own caption for 9/40 shifted phone targets and 17/40 shifted addresses. Any larger such box contains the same offending pixels. On this specific raster and policy, the simultaneous full-core + neighbour-safety ceilings for one box are therefore at most 31/40 and 23/40. This is not a mathematical upper bound on IoU-only detection, the synthetic population or a future grouped renderer. The four dual-form address conflicts touch 47.8%–86.6% of the caption. The remaining residuals include conservative localisation vetoes. A separate group draft is never an automatic TP.

## Video and resources

- Previously completed generated unboxing batch: 40/40 reached review after one timeout and retry (fixture 03); 440 scans, no final sample failure or fallback, all cleaned up. No redundant batch was started. No full frame-by-frame truth or physical authenticity audit: misses, false positives and export safety remain unknown. Placeholder digits are not telephone positives. For the legacy ten direct probes v10 identified 1/7 addresses automatically, 7/7 had complete review reach and 0/3 controls returned an address. Only three of the seven were on the nominal upload grid. See video40.csv and ten_spots.csv.
- Earlier generated 20-clip address-flash study: ordinary 5/40 events; offline midpoint hints 40/40. This is separate from the four R23 dual-field clips and was not relabelled as a new rerun.
- New dual-field replay: 4 generated H.264 videos, 1148×756, 30 fps, 62 frames each. Identical bytes across schedules; actual isolated local TestClient uploads and review persistence, not a browser or public deployment. The ordinary schedule had 12 scans across four jobs; midpoint 28; burst 35. The burst experiment sampled all visible frames. All 12 jobs cleaned up without a release. The saved Chinese draft added 12 strips to 9 existing proposals, recorded zero decisions and reloaded correctly. Render/export 409 means **unavailable**, not safe masking.

| Mode | Visible sampled | Phone events | Address events | Phone frames | Address frames | FP |
| --- | --- | --- | --- | --- | --- | --- |
| Ordinary | 1/12 | 1/8 | 1/8 | 1/12 | 1/12 | 0 |
| Midpoint hints | 9/12 | 8/8 | 6/8 | 9/12 | 7/12 | 0 |
| Burst hints | 12/12 | 8/8 | 6/8 | 12/12 | 9/12 | 0 |

Windows x64, 12th Gen Intel Core i5-1240P, CPU-only. Python 3.11.9, RapidOCR ONNX Runtime 1.4.4, ONNX Runtime 1.20.1, EasyOCR 1.7.2 (English cache), PyTorch 2.15.0, NumPy 1.26.4, OpenCV 4.10.0.84, PyAV 18.1.1. Numerical library thread limits were requested. No external inference, training service, API key or new model download was used. The isolated mixed-form retry was run in separate processes with identical source hash and six calls per endpoint. These times include concurrent workload; a first call may lazily load additional readers. Peak working set is per process, not GPU or whole-machine usage.

| Path | Rapid init s | First s | Warm p50 s | Warm p95 s | Warm fps | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| v10 | 3.047 | 7.703 | 3.265 | 3.359 | 0.313 | 429 |
| R23 | 2.828 | 36.735 | 9.812 | 9.828 | 0.104 | 1512 |

Five warm repetitions, nearest-rank p95 (maximum for n=5). Do not extrapolate a repeated hard crop to all uploads. The stronger candidate costs materially more than v10 and is **not real-time**. Repeated raw timings and CPU times are in repeated_profile.json; paired population latencies in timing.csv; source sampling, measured job time, throughput and delays in upload_timings.csv and studio_dual_events.csv. A delay for a missed event is undefined, not zero.

## Implementation locations and verification

- Reusable source geometry, endpoint roles, strip partitioning, review edge protection and transition hints: evaluation/experiments/p1_*.py listed in source_fingerprints.csv. Offline unit regressions: backend/tests/ai/test_p1_*.py. These tests do not need the ignored report kit.
- Private Windows lab: evaluation/private/p1-dec17-sourced-r17. R23 entry candidate_r23.py + locality23.py imports the preserved R18/R13 stack. The experiment and its receipts are intentionally excluded from Git. A bare public checkout cannot reproduce private models, renders or receipts.
- Backend plus isolated locality regression: 409 passed, 1 warning in 15.24s. No failures or skips. The warning concerns the TestClient dependency. Development metrics and review evidence remain separate from these software tests.
- Commands for a fresh local run are below. They create a new sibling output; existing result writers are exclusive. First inspect active processes and durable receipts so overlapping studies are not launched. The original R23 orchestration ran the equivalent scorers in parallel; the example serialises them to reduce contention. Rebuilding reports from stored evidence uses aggregate23.py, report1_23.py, report2_23.py and publish_notes23.py in a fresh evidence directory with the same historical pins. Do not run generators over a prior bundle.

~~~powershell
$ErrorActionPreference='Stop'
if ((git branch --show-current) -ne 'feature/p1-recorded-evaluation') { throw 'Wrong branch' }
if ((git rev-parse --short HEAD) -notlike '9b9fcf0*') {throw 'Base changed: inspect before using archive'}
$z="$PWD/evaluation/private"
$a="$z/p1-direct-address-20261216"
$p="$z/p1-phone-authority-dev"
$w="$z/p1-cycle-dec17"
$u="$z/p1-cycle-dec17-unified"
$r="$z/p1-dec17-sourced-r17"
$py='.venv311/Scripts/python.exe'
$env:OMP_NUM_THREADS=$env:MKL_NUM_THREADS=$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONUTF8='1'
$env:PYTHONPATH="$r;$u;$w;$p;$a/api-dev-deps;$a;$z/p1-open32-inline-phone-dev;$z/p1-direct-phone-panel-20261216;$z/p1-v23-endpoint-phone-dev;$z/p1-phone-contact-graph-dev;$PWD"
& $py -B "$w/check_progress.py"
if ($LASTEXITCODE) {throw 'Progress check failed'}
& $py -B -m pytest -q -p no:cacheprovider backend/tests "$r/test_locality23.py"
if ($LASTEXITCODE) {throw 'Fix test failure before running the study'}
$trial=Join-Path $z ('p1-verify-r23-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $trial | Out-Null
$files=@('full23.py','shift_r21.py','dual23.py','controls23.py','studio_zh23.py','performance23.py','proofs-r18.jsonl','bounds.py','pixels_resume_23.py','edge_replay_23.py','fringe_replay_23.py','padding23.py','recheck23.py','resumed-shift-r21.jsonl')
foreach($name in $files) { Copy-Item -LiteralPath (Join-Path $r $name) -Destination $trial -ErrorAction Stop }
$env:PYTHONPATH="$trial;$env:PYTHONPATH"
function Invoke-Run([string]$file, [string[]]$options=@()){
  & $py -B (Join-Path $trial $file) @options
  if ($LASTEXITCODE) {throw "Failed: $file"}
}
Invoke-Run 'full23.py' @('core','0','1')
Invoke-Run 'full23.py' @('cross','0','1')
Invoke-Run 'shift_r21.py' @('r23')
Invoke-Run 'controls23.py'
Invoke-Run 'dual23.py'
Invoke-Run 'studio_zh23.py'
Invoke-Run 'pixels_resume_23.py'
Invoke-Run 'edge_replay_23.py'
Invoke-Run 'fringe_replay_23.py'
Invoke-Run 'padding23.py' @('r23')
Invoke-Run 'recheck23.py' @('r23')
Invoke-Run 'performance23.py' @('v10')
Invoke-Run 'performance23.py' @('R23')
Write-Host "Review isolated receipts in $trial"
~~~

## Ownership and next evidence

P1 owns M2 R04–R11 and M6 R23–R24. P2 owns the review experience and dashboard. P3 owns production sampling, tracking, retention, renderer and export. See P3_Handoff_R23.md for the proposed interface tests. Do not edit production scheduling in this study. V5 and the motion reserve were not opened for tuning; no new final holdout was consumed. A valid next study requires a versioned, adjudicated field contract; non-overlapping layout families; fresh consented phone recordings with fictional details only; a double-labelled subset; and an independently replayable exported-pixel check.

AI assistance was used for code, test generation, analysis and drafting. The student and team remain responsible for independent verification, course disclosure, fixture consent and redistribution rights. Existing generated inputs were used locally, not redistributed. No link to prior shared Git code implies inclusion of local changes. Access to a team-facing demonstration link is not verified.
