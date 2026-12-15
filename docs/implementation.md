# PrivacyShield P1 implementation review

- **Owner:** Bong Zi Shan (P1)
- **Branch:** feature/p1-recorded-evaluation
- **Implementation checked:** c443ff0, based on main at 8c3a6cf

Use this as a code and evidence checklist. It is not a final acceptance report.
Source of scope: [P1](../P1.md), [requirements](../REQUIREMENTS.md),
[contract v3](../CONTRACTS.md) and [the release test plan](../INTEGRATION_EVALUATION_TESTING.md).

## Start here: what works, and what is still open

- **The phone-recorded test is a prerecorded upload test.** Record ordinary
  clips with fictitious Malaysian phone/address labels, save them as files,
  then upload them later. The camera does not need to blur the live view while
  filming. Sampled live warnings/boxes are a separate feature; automatic
  live masking is optional R91.
- **A new clip is not a new training job.** The existing model was trained on
  fictitious text, not the 40 parcel videos. For a supported new upload, the
  fixed CPU OCR reads its sampled frames and P1 uses the frozen rules, spatial
  grouping and classifier. The final test must use unseen recordings to
  measure whether that actually generalizes.
- **An upload can succeed and still miss text.** File decoding, field and box
  detection, coverage over time, and verification of exported pixels are four
  separate checks. The 40 generated clips passed upload/analysis to review on
  a prior snapshot; that does not establish final accuracy or safe export.
- **The two reported box gaps were fixed in the P1 runtime.** For #38 at
  2.000 s and 5.700 s, the current Studio API returned review masks covering
  the full marked address region when those frames were scanned. They still
  require review. The 5.700 s frame was explicitly added using a test capture
  hint; an ordinary upload does not normally scan it.
- **Verified automatic redacted export is not complete on this branch.** The
  project's actual `/render` and `/export` endpoints return HTTP 409 in the
  Design build. The two locally verified samples below were manually masked
  synthetic demos, not outputs from those endpoints.

中文重点：先用手机把假资料拍成普通视频，存好再上传和评估，不用实时遮挡。
“上传成功”“看到了字”“每一帧都有盖住”和“导出后检查过”要分别验证。

## Requirement ownership

| Owner | Requirement IDs | What the owner is responsible for |
| --- | --- | --- |
| P1: AI and evaluation | R04–R11, R23–R24 | CPU OCR and preprocessing, rules, spatial address/phone value boxes, training data/classifier, hybrid decisions, annotation/evaluation, measured artifacts. |
| P2: frontend | R01–R03, R17–R18, R25 | Sampled camera warnings and boxes, phone PWA and recording UX; Studio review/manual correction and timeline controls; dashboard presenting actual artifacts. |
| P3: video/backend | R12–R16, R19–R22, R26–R27 | Upload validation and video decoding, fixed/adaptive sampling, tracking and temporal coverage, real masking/rendering/export, verification and safety report, private storage, live WebSocket and validated artifact API. |

An under-sized box on a frame already scanned is a P1 issue. Deciding which
frames to scan and how masks follow a moving parcel between samples is P3.
Providing the user controls to correct a proposed box is P2. The end-to-end
release needs all three; module ownership explains who must close each gap.

## P1 code and acceptance matrix

| ID | Implemented in this branch | What a reviewer should check / open evidence |
| --- | --- | --- |
| R04 | [EasyOCR CPU adapter](../backend/app/ai/ocr/easy.py) and [common OCR boundary](../backend/app/ai/ocr/base.py); cached model versions/checksums; [OCR tests](../backend/tests/ai/test_ocr.py). | Confirm word/line boxes map to oriented source pixels. The real same-frame recorded-validation OCR comparison is still open. |
| R05 | [RapidOCR ONNX adapter](../backend/app/ai/ocr/rapid.py) checks the active detector/classifier/recognizer use CPU. Studio smoke used real cached RapidOCR. [Paired benchmark](../evaluation/experiments/ocr_benchmark.py) measures both engines on the same frames. | Verify startup, warm median/p95, RSS and box/recognition metrics on recorded validation with the required repetitions. Its current Studio default is not yet the recorded-validation winner. |
| R06 | [Adaptive variants and coordinate transforms](../backend/app/ai/preprocess.py), and the [P1 frame entry point](../backend/app/ai/fusion.py). A partial, explicitly labelled address can use one bounded upscaled reread. It may extend a proposal with aligned address evidence, but does not shrink the existing box or replace its classification. An optional retry failure preserves the baseline result. | See [runtime tests](../backend/tests/ai/test_address_runtime_recovery.py) and [variant tests](../backend/tests/ai/test_scan_variants.py). Compare raw vs. adaptive on recorded validation, including missed scans and cost. |
| R07 | [Malaysian rules](../backend/app/ai/rules/my_v1.json) and [precedence](../backend/app/ai/rules/__init__.py), including English/Malay cues, phone/address components and order/invoice/reference/price/date/public-location cues. | Inspect [rule tests](../backend/tests/ai/test_rules.py). Check valid test-only numeric phone formats and similar-looking negatives on recorded scenes. XXX placeholders are not numeric positives. |
| R08 | [Source-pixel spatial grouping](../backend/app/ai/spatial.py) joins aligned multiline address evidence, accounts for slanted/overlapping OCR lines and constrained OCR label errors, and keeps unrelated shipping columns out of address runs. | Review [geometry tests](../backend/tests/ai/test_spatial.py). A line-level OCR box may still include the label cue. The recorded spatial-vs-token ablation and robustness comparison are open. |
| R09 | [Fictitious text generator](../evaluation/data/generate.py), [family-disjoint splits](../evaluation/data/split.py), [data sheet](../evaluation/data/DATA_SHEET.md), [recorded-session freeze](../evaluation/labels/freeze.py) and separate [synthetic video intake](../evaluation/data/synthetic_video.py). | Check reproducibility and partition membership. Recorded validation and untouched recorded test with consent and reconciled labels are still missing. Generated clips do not fill either partition. |
| R10 | [Shared text features](../backend/app/ai/ml/features.py), [grouped Logistic Regression training](../backend/app/ai/ml/train.py), [trusted checksummed inference](../backend/app/ai/ml/infer.py), [model card](../backend/app/ai/ml/model_card.md) and [calibration tool](../evaluation/experiments/calibration.py). | Verify feature parity and model integrity; OCR confidence and geometry are not classifier training columns. Calibration and feature drift need recorded validation. Scores are not established as calibrated probabilities. |
| R11 | The [hybrid adapter](../backend/app/ai/fusion.py) combines OCR confidence, rules, model and spatial evidence; [tests](../backend/tests/ai/test_fusion_confidence.py) cover conflicts, `UNCERTAIN`, fallback, OCR failure and bounded review geometry. An ML-suggested PHONE still needs a plausible number format for confirmation. Structured uncertain address proposals receive a bounded margin without being confirmed. | Inspect actual review boxes and separately count confirmed vs. uncertain. Never interpret a fallback/failed/empty scan or review proposal as proof that privacy risk is absent. Test numeric phone and address recordings against the actual app. |
| R23 | [Frozen replay](../evaluation/experiments/replay_frames.py), [box metrics](../evaluation/experiments/metrics.py) and [publisher](../evaluation/experiments/publish_frame_artifact.py); format-only and contextual rules are compared on identical cached OCR. | Run the final held-out recorded test once after freezing configuration. Report counts and observed scores against the proposal targets, not a synthetic score presented as final. |
| R24 | [Engine benchmark](../evaluation/experiments/ocr_benchmark.py), [replay and ablations](../evaluation/experiments/REPLAY.md), [diagnostic publisher](../evaluation/experiments/publish_diagnostics.py), [real Studio API smoke](../evaluation/experiments/synthetic_video_smoke.py), [frame probe](../evaluation/experiments/synthetic_visibility.py) and [pixel checker](../evaluation/experiments/verified_fixture_output.py). | Finish real recorded robustness, CPU/calibration and cross-module sampling/tracking/leak tests. P3 supplies real temporal/output results and serves reviewed artifacts; P2 displays them. The [artifact registry](../evaluation/artifacts/manifest.json) is not populated with synthetic runs as final measurements. |

## Evidence available now

| Check | Observed result | Boundary |
| --- | --- | --- |
| Backend regression on the current implementation | **130 passed**; one dependency deprecation warning, no failed tests. | Does not measure held-out accuracy or exported pixels. |
| Earlier 40-clip Studio batch | All **40/40** distinct generated clips uploaded, decoded and reached review. **440** completed CPU OCR/hybrid sample scans, **0** rules fallbacks, and all **40/40** test jobs deleted. The earlier 60-second pilot timeout on #43 was not counted as a pass in that pilot; the later complete batch is the result here. | Earlier runtime snapshot, not a rerun of all 40 with the newest box fix. No real-camera ground truth, numeric phone positives, or export test in this batch. |
| Latest real CPU frame probe | **7/7** marked recipient-address frame boxes fully contained by the actual initial review proposals; **7/7** had an overlapping uncertain address candidate, **0/7** had a confirmed ADDRESS match. **0** address candidates on the three checked absent-label frames; **0** confirmed PHONE across the ten checked frames. | Small generated diagnostic with seven positive geometry checks, not automatic classification recall, final accuracy, a false-positive rate, or temporal coverage. |
| Latest Studio upload/review on #38 | **12** completed RapidOCR/hybrid samples, zero fallback. The API's proposed review masks covered **100%** of the checked address region at 2.000 s and 5.700 s. Test job deleted. | Used an explicit test capture hint at 5.700 s. The regular upload grid is approximately one sample per second; without the hint it may skip that appearance. No actual exported output. |
| Earlier actual pixel check on two outputs | Manually masked synthetic #29 and #43: **302/302** frame pairs on each, exact presentation-time match and maximum RGB **0** in the declared reviewed rectangles. #29 had 174 sensitive frames checked, #43 had 302. | Separate locally rendered, human-planned examples, not production or automatic Studio export. Does not check unlabelled risks, other clips, or live masking. |

### What changed after the two missed boxes

On #38 at 2.000 s, slanted OCR lines overlapped when converted to axis-aligned
boxes, so the original grouping separated lines of the same address. At
5.700 s, OCR misread the address label and its punctuation; the original
grouping allowed that row to join nearby phone text. Commit `d6a790b` tightened
column handling and recovered structured slanted/misread address rows.
Commit `c443ff0` added bounded OCR recovery and a conservative actual runtime
review-box margin. Tests reject using the same shortcut on unrelated
public/mixed fields. Neither change used fixture coordinates in the runtime,
lowered the confirmation threshold, or modified Studio tracking or export.

### Review the upload chain separately

| Stage | What “pass” should mean |
| --- | --- |
| Upload and decode | Supported local input accepted, fully decoded with consistent dimensions/rotation and presentation timestamps. Malformed or out-of-policy inputs are explicitly rejected. |
| Automatic P1 detection | Correct category and source-pixel box on labelled frames. Uncertain results remain visible for review rather than being silently counted as correct. |
| Temporal mask coverage | Across sampled **and unsampled** frames, track movement, exit/re-entry, occlusion and gaps are handled. This needs P3 sampling/tracking evidence, not just a single-frame P1 box. |
| Protected export | Reviewed, approved masks are applied to the encoded file, and the re-decoded output is checked for readable leaks throughout labelled intervals; failed/ambiguous verification must not silently release an output. Current repo [routes](../backend/app/main.py) still return 409 for render/export. |

## The remaining real test: independent prerecorded uploads

1. Film plain parcels/documents with **fictitious**, test-only Malaysian phone
   numbers and address labels, in English and Malay. Include mobile, +60 and
   landline formats, multiline and small/slanted addresses, difficult lighting,
   motion, blur, occlusion and brief entries/exits. Add negative controls:
   parcels with no visible labels, order/tracking IDs, invoice/reference
   numbers, prices/dates and public place cues. Avoid actual mailing labels,
   real contacts, voices or faces without appropriate consent; record consent
   and intended use, and keep footage and labels private/outside Git.
2. Use independent recording sessions. Keep the existing **synthetic text
   train/validation/test** family split separate from **recorded validation**
   and **final held-out recorded test**. A crop, enhanced version or repeated
   take stays with its original session. Use recorded validation to choose
   OCR/preprocessing settings, thresholds and calibration. Freeze settings
   and hashes before opening final test. Do not train on, select from or
   tune on the held-out clips; uploading them runs inference, not training.
3. Label source-frame **timestamps, category, oriented pixel boxes and track
   IDs** for each visible sensitive instance. Mark explicit negative frames
   and include printed data present between scheduled scans. Independently
   double-label a subset, then resolve disagreements and version the labels.
   Use the [recording and frame schemas](../evaluation/labels/README.md) and the
   [recorded-evaluation runbook](P1_RECORDED_EVALUATION.md).
4. On the frozen holdout, match boxes one-to-one for the same category at
   **IoU ≥ 0.50**. Count unmatched predictions as FP and unmatched true
   instances as FN; a visible instance missed by OCR or an unscanned frame
   remains a miss, as does `UNCERTAIN` for automatic category recall. Report
   uncertain review coverage separately. Report **PHONE and ADDRESS**
   TP/FP/FN and denominators, precision (TP/(TP+FP)), recall (TP/(TP+FN)) and
   F1, with null/N/A for undefined metrics. Compare to the proposal
   **≥80% precision** and **≥85% recall** targets; these are not achieved
   figures and no finite test guarantees perfection on a new clip. Follow
   the [Design scoring and release requirements](../INTEGRATION_EVALUATION_TESTING.md)
   for slice breakdowns, timings, memory and sanitized failure analysis.
5. Separately test the real upload-to-export path when available. Re-decode
   the output and visually inspect *all* annotated sensitive intervals,
   including unsampled frames. Record mask coverage and readable leakage
   counts/denominators, not simply the absence of further OCR hits. This
   is the prerecorded export test, not the optional real-time mask feature.

## Reviewer handoff

- [ ] Verify branch/base and diff; no source media, raw OCR strings,
  credentials or private reports are needed to read the code.
- [ ] Run `.\scripts\check-p1.ps1` for P1; with the Design dependencies
  available, run `.\.venv311\Scripts\python.exe -B -m pytest backend/tests -q -p no:cacheprovider`.
- [ ] Re-run the synthetic sample with deliberately separate private
  output files and compare the evidence table. Never publish a synthetic run
  as the final recorded artifact.
- [ ] Verify the independent recorded sessions and sanitized annotations
  exist; freeze splits, run recorded validation and then the untouched
  holdout.
- [ ] Ask P3 for actual sampling/tracking plus verified exported media, and
  P2 for the real review/dashboard path. Do not sign off the whole app on
  the P1 regression suite alone.

On Windows, with local OCR/model caches and the
[Design](../backend/requirements-design.txt) and [AI](../backend/requirements-ai.txt)
dependencies installed, the two runnable synthetic diagnostics are:

~~~powershell
$p = '.\.venv311\Scripts\python.exe'
$fixtures = Join-Path $HOME 'Downloads\PrivacyShield_Young_Creator_40_Verified'
& $p -m evaluation.experiments.synthetic_video_smoke --input $fixtures --output "$env:TEMP\ps-upload-check.json" --progress "$env:TEMP\ps-upload-check.jsonl" --clip-id 38 --job-timeout 180
& $p -m evaluation.experiments.synthetic_visibility --input $fixtures --output "$env:TEMP\ps-frame-check.json"
~~~

Use new output filenames and keep them outside tracked paths. Replace
`--clip-id 38` with `--all` for the full current-snapshot synthetic upload
rerun. The source-frame probe deliberately assesses named frames separately
from the Studio grid. It does not test automatic verified export.
