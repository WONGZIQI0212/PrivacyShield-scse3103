# PrivacyShield P1 implementation and acceptance checklist

**Owner:** Bong Zi Shan (P1). **Scope:** M2 intelligence and M6 evaluation,
requirements R04–R11 and R23–R24. **Branch:** feature/p1-recorded-evaluation,
based on fetched main at 8c3a6cf before the synthetic-video change.
See [P1.md](../P1.md), [requirements](../REQUIREMENTS.md),
[contract v3](../CONTRACTS.md) and [the release gate](../INTEGRATION_EVALUATION_TESTING.md).

Implemented below means there is code and an exercised path. It does **not**
mean the mandatory acceptance criteria or the whole project's final release have
passed. Final recorded-video evidence is not supplied by AI-generated clips.

## Requirement-by-requirement review

| Requirement | What is implemented and where to check it | What is not yet accepted |
| --- | --- | --- |
| R04 — EasyOCR on CPU | [EasyOCR adapter](../backend/app/ai/ocr/easy.py), common [OCR boundary](../backend/app/ai/ocr/base.py), cached model checksum and version checks; [OCR tests](../backend/tests/ai/test_ocr.py). | Phone/address recognition, source-box recall, startup, p50/p95 and peak RSS on the **same independently recorded validation frames** as RapidOCR. |
| R05 — RapidOCR on CPU and selection | [RapidOCR adapter](../backend/app/ai/ocr/rapid.py) asserts the active detector/classifier/recognizer use ONNX CPU. The Studio Design path used it in local smoke; [paired benchmark](../evaluation/experiments/ocr_benchmark.py) measures both engines with matching frames. | The Studio default is a working local default, not the measured recorded-validation winner. Run the paired benchmark with the required warm repetitions, report denominators, then freeze selection. |
| R06 — Adaptive preprocessing and ROI | [Preprocessing and transforms](../backend/app/ai/preprocess.py); [shared frame scan](../backend/app/ai/fusion.py) caps variants, maps boxes to oriented source pixels, retries low-confidence regions, and deduplicates tokens. [Preprocessing and variant tests](../backend/tests/ai/test_scan_variants.py). | Recorded-validation original/adaptive recall, precision, failure and latency ablation. A single synthetic probe cannot justify threshold changes. |
| R07 — Malaysian rule knowledge base | [Versioned rule JSON](../backend/app/ai/rules/my_v1.json), [rule precedence](../backend/app/ai/rules/__init__.py) and [fixtures](../backend/tests/ai/test_rules.py): mobile, international, geographic numbers, address parts, English/Malay cues and negative IDs/prices/dates. | Validate against new recorded scenes, including matching format with competing context. These parcel videos contain literal XXX placeholders, not numeric-phone positives. |
| R08 — Spatial and semantic grouping | [Grouping](../backend/app/ai/spatial.py) associates source-space values with labels and joins address lines; [tests](../backend/tests/ai/test_spatial.py) exercise split/inline values and boundary conditions. A whole OCR line can still include the cue when OCR gives no word boxes. | Compare spatial vs. token-only on the same cached recorded OCR. Inspect crowded columns, skewed/partial paper and multilingual labels independently of synthetic examples. |
| R09 — Fictitious data and split hygiene | [Text generator](../evaluation/data/generate.py), [family-disjoint splits](../evaluation/data/split.py), [data sheet](../evaluation/data/DATA_SHEET.md), [recording freeze](../evaluation/labels/freeze.py), and separate [synthetic MP4 intake](../evaluation/data/synthetic_video.py). The text classifier does not train on parcel videos. | Two independently recorded, session-disjoint partitions with consent and manually checked category/time/source-box/track labels; include explicit negatives and resolve two-annotator disagreements on a subset. |
| R10 — Contextual Logistic Regression | Shared [features](../backend/app/ai/ml/features.py), [grouped training](../backend/app/ai/ml/train.py), trusted checksum-verified [inference](../backend/app/ai/ml/infer.py), [model card](../backend/app/ai/ml/model_card.md) and [calibration report](../evaluation/experiments/calibration.py). OCR confidence and geometry stay out of the seven model cue columns. | Calibration and feature drift on recorded validation, plus frozen holdout evidence. Do not treat decision confidences as calibrated probabilities or load arbitrary Joblib models. |
| R11 — Hybrid decision and safe degradation | P3 uses the sole [P1 adapter](../backend/app/ai/fusion.py). [Tests](../backend/tests/ai/test_fusion_confidence.py) exercise rule/model agreement, conflicts, UNCERTAIN, joblib fallback and failed OCR. Hybrid now requires a plausible format before confirming an ML-driven PHONE; uncertain proposals stay reviewable. | A proposed mask is not a rendered mask. Verify the actual app on numeric-phone and address recordings, with review and final output, once the downstream path exists. |
| R23 — Format vs. contextual-rules baseline | [Frozen OCR replay](../evaluation/experiments/replay_frames.py), [one-to-one box matching](../evaluation/experiments/metrics.py) and [artifact publishing](../evaluation/experiments/publish_frame_artifact.py) run both methods on the same tokens. Unscanned or uncertain positives are misses for automatic category recall. | Run the untouched **final held-out recorded test** after configuration freeze. Report observations and denominators against 80% precision/85% recall **targets**, not assumed achievements. |
| R24 — Evaluation laboratory | [OCR benchmark](../evaluation/experiments/ocr_benchmark.py), [ML/spatial/preprocessing replay](../evaluation/experiments/replay_frames.py), [diagnostic publishing](../evaluation/experiments/publish_diagnostics.py), [Studio API smoke](../evaluation/experiments/synthetic_video_smoke.py) and [off-grid frame probe](../evaluation/experiments/synthetic_visibility.py). | Recorded robustness, tracking, fixed/adaptive sampling and rendered-leak/verification. P3 must provide actual tracks, sampling and rendered verification outputs; P1 computes their evidence and P2 shows real published results. The [registry](../evaluation/artifacts/manifest.json) stays pending until reviewed evidence exists. |

## Synthetic parcel fixtures: how to rerun

Keep the extracted 40-video folder **outside Git**. The CSV and label metadata
are checked against the actual MP4 hashes before the CLI uses them. There are
29 label variants; the shared example is reused for some clips. The reviewed
set includes 22 full off-frame exits and returns. This is scene coverage, not a
claim that all 22 have subsecond readable exposures. The input videos were
generated, not independently camera-recorded for final acceptance.

Set up Python 3.11 with the [Design dependencies](../backend/requirements-design.txt)
for PyAV and the Studio API, plus the [AI dependencies](../backend/requirements-ai.txt)
for both OCR engines. Use the existing verified local OCR/model cache or follow
[the cache/model runbook](P1_RECORDED_EVALUATION.md). The runtime does not request a
cloud video, OCR or training service.

From the repo root in PowerShell, point $p to your prepared interpreter. Use
new output filenames; the CLIs will not overwrite a report or publish it inside
the repository's tracked artifact directory.

~~~powershell
$p = '.\.venv311\Scripts\python.exe'
$fixtures = Join-Path $HOME 'Downloads\PrivacyShield_Young_Creator_40_Verified'
& $p -B -m pytest backend/tests/ai -q -p no:cacheprovider
& $p -m evaluation.experiments.synthetic_video_smoke --input $fixtures --output "$env:TEMP\ps-parcel-smoke.json" --progress "$env:TEMP\ps-parcel-smoke.jsonl" --clip-id 29 --clip-id 38 --clip-id 43 --job-timeout 120
& $p -m evaluation.experiments.synthetic_visibility --input $fixtures --output "$env:TEMP\ps-parcel-visibility.json"
~~~

Replace the three clip options with --all for the full serial upload run.
The progress JSONL flushes each result, including a timeout or failure.
Run the CPU diagnostics sequentially on the laptop to avoid contention.

The actual Studio upload path creates a local HTTPS-session test client around
the real application (not a fake OCR engine), calls the same upload and job
API as the UI, polls review status and deletes each test job in isolated
temporary storage. The probe inspects named source frame indices/PTS with
locally cached OCR to diagnose brief appearances outside the fixed one-second
upload grid. The two measurements answer different questions. Neither is
live masking, end-to-end redaction verification, or mask time-to-first;
no raw OCR, private text or video is written into the reports.

## Measured result and gaps

- **Regressions:** 111 P1 tests and 122 backend tests passed on the local
  Windows Python 3.11 runtime; the backend run reported one dependency
  deprecation warning, not a failed test.
- **Fixture intake:** 40 distinct output hashes and 29 fictional label variants
  verified. Declared source hashes were checked for consistency/uniqueness,
  not against raw source bytes that are not included in the batch.
- **Initial real Studio pilot:** #29 and #38 both completed the actual
  RapidOCR/hybrid analysis and reached review; each completed 11 sampled
  inferences without fallback. #43 timed out at the original 60-second
  deadline and was cancelled/cleaned, not counted as passed. The broader pass
  uses a 180-second per-job deadline and keeps results in the ignored
  evaluation/private folder; full-suite totals are not assumed in this document.
- **Actual after-fix frame probe:** 7 manually checked recipient-address
  frames, 3 out frames. There were **0/7 confirmed ADDRESS matches** at
  IoU 0.50 and **6/7 overlapping UNCERTAIN address proposals**. None of the
  3 out frames produced an ADDRESS candidate. **0/10 frames** contained
  a confirmed PHONE after requiring a plausible phone format; literal XXX is
  not a real phone positive. Some detections can still be uncertain and
  require review.
- **Fast exposure:** checked #29 frames at 2.167 and 2.300 seconds were
  genuinely off the ordinary 0 s/1 s/2 s fixed upload grid. This is direct
  evidence of a sampling gap, not a guarantee about whether a separate scan
  nearby or actual redaction will cover the interval.
- **Readiness:** PyAV decoded the clips locally; the provider reported no
  standalone ffmpeg/ffprobe CLI in this environment. No tracking or actual
  masking/export was claimed. No official recorded metrics were published.


## Reviewed output pixels (new follow-up)

P1's Studio inference, a **review proposal**, and a **burned-in export** are
different things. Studio code in this branch still explicitly returns 409 from
render and export. The team-owner handoff for the production workflow is
[P3 R19–R22](P3_CHECKLIST.md). No new production route, renderer, tracker or
bypass was added by P1.

As a local check, two **synthetic** derivatives were made with explicitly
reviewed, conservative solid rectangles. The hand-authored rectangles are
distinct from the artwork source footprint used to check the output. Both the
existing label placement and the rendered output were visually sampled. The
new [fixture output verifier](../evaluation/experiments/verified_fixture_output.py)
then re-decoded the real H.264 files, checking every reviewed pixel,
each frame's order/dimensions/PTS, exact hashes, and absence of extra streams.
It rejects missing reviews, RGB leaks, a substituted source and using the
original file as its own output.

| Synthetic output | Decoded source/output | Frames with reviewed label coverage | Reviewed pixels | Worst RGB in reviewed regions |
| --- | --- | --- | --- | --- |
| #29 fast crossing, exit and return | 302 / 302, 0 ms PTS difference | 174 / 302 | 26,621,622 | 0 |
| #43 face and beanie unboxing | 302 / 302, 0 ms PTS difference | 302 / 302 | 28,000,668 | 0 |

The examples pass only for the specified label areas. A black region in an
example is not evidence of automatic detection, real-time coverage, soundtrack
sanitization, or complete protection of an arbitrary input. The other frames in
#29 had no marked synthetic print; it is not claimed that unseen risks are clear.
No source clip or example video was committed to Git. Black is the color
chosen for this check, not a design requirement for the released export.
[Requirements](../REQUIREMENTS.md) and [P3](../P3.md) make fully solid fill
the default and allow less robust blur/pixelation. The optional live-overlay
example is not a specification for the saved output. A different opaque fill
can be evaluated separately; the current fixture checker tests black only.

The output/review JSONs and fixtures stay in separate Downloads folders. Verify
the rapid example from the repo root with the Design Python environment:

~~~powershell
$p = '.\.venv311\Scripts\python.exe'
$fixtures = Join-Path $HOME 'Downloads\PrivacyShield_Young_Creator_40_Verified'
$demos = Join-Path $HOME 'Downloads\PrivacyShield_Reviewed_Synthetic_Redaction_Demo'
& $p -m evaluation.experiments.verified_fixture_output --source "$fixtures\PrivacyShield_29_Ochre_Stripe_Right_Return_MY_Label.mp4" --redacted "$demos\PrivacyShield_29_Reviewed_Synthetic_Solid_Mask.mp4" --review "$demos\Synthetic_Review_Geometry_29.json"
~~~

The updated M2 grouping recovers clearly labelled structured address values
when OCR omits the colon; it keeps aligned address continuation to the
postcode, deduplicates same-location repeated OCR, and does not promote a
weak/public unlabelled location. It does **not** lower the classification
threshold to make the generated examples pass.

After the change, the same local CPU probe still had **0/7 automatic ADDRESS
matches**, **6/7 matching UNCERTAIN review proposals**, and **0 confirmed
PHONE on the 10 synthetic frames**. The union of eligible proposal rectangles
covered **63–98%** of the marked recipient area on these seven frames, **0/7
covered 100%**. This is proposed source-frame geometry, not a finding that
actual text leaked from either of the two manually reviewed outputs above.
It is the reason to keep mandatory review and avoid advertising an automatic
or universal privacy guarantee.

An opt-in M6 review hint now proposes a bounded rectangle (4–18 pixels on each
axis, clipped to source dimensions) only if a confirmed address or
ADDRESS-proposed UNCERTAIN already has an address cue, address components,
and spatial/multiline support without an explicit negative cue. It changes
neither the detection class nor the production Studio mask. On the same
synthetic sample, coverage at the seven labelled frames moved from **0/7 full
to 5/7 full** if the suggested edits were used. #38 at 2.000 s still reached
only **95.9%** and at 5.700 s it stayed **63.1%** without an eligible suggestion.
There were **no expansion suggestions in the three out/label-absent frames**.
These are seven geometric checks, not a false-positive rate or a policy to
auto-approve; a reviewer must adjust remaining gaps and a renderer must still
verify output on every covered frame.


A separate rerun of **#29 through the current real Studio upload API**
completed 11/11 CPU RapidOCR/hybrid samples, with no fallback or failed
samples, and reached review; the local job was deleted afterward. It
returned **28 UNCERTAIN review candidates, 0 confirmed PHONE and 0 confirmed
ADDRESS**, not a protected output. Some candidate regions are unnecessarily
large or duplicate. This is a genuine incomplete automation result, not an
accuracy or latency pass. The 40-clip progress file was started on the earlier
P1 snapshot and should not be used as test evidence for this newer grouping.


### Before calling P1 done

- [ ] Collect **consented camera recordings of staged, fictional labels**, with
  unmasked numeric test-only mobile, international/landline number cases plus
  multiline address controls, negative scenes and brief exposures. Never use
  real contact details. Freeze independent sessions and annotate category,
  oriented source-pixel boxes, timing and tracks.
- [ ] Run paired CPU OCR, adaptive preprocessing and spatial ablations,
  classifier calibration/drift and method comparisons on recorded validation.
  Choose/freeze settings and their hashes before opening the final test.
- [ ] Run the untouched recorded test once; report actual denominators,
  class/language/slice failure analysis, CPU p50/p95 and peak memory.
- [ ] Coordinate P3 evidence for tracking, adaptive sampling and post-render
  verification/manual leak checks; coordinate P2 dashboard display of the
  reviewed immutable artifacts. Do not mark R23/R24 or final release ready
  from the synthetic smoke.

P1 does not own new upload routes, the UI, track/mask rendering or export. An
address that stays UNCERTAIN requires review; an unscanned early appearance is
not evidence that it is safe. Report both when demoing.
