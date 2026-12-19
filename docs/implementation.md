# PrivacyShield P1 implementation review

- **Owner:** Bong Zi Shan (P1)
- **Branch:** feature/p1-recorded-evaluation
- **Historical runtime checked:** c443ff0 (based on main at 8c3a6cf)
- **Current Design worktree:** base HEAD 9b9fcf0 plus unstaged P1 rule, spatial, fusion and evaluation changes. The baseline commit and original user files were preserved.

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
  separate checks. The completed paired upload comparison reached review
  for 40/40 generated clips on both the baseline and the locked P1 build.
  That establishes sampled route behavior, not field accuracy or safe export.
- **The two reported box gaps were fixed in the P1 runtime.** For #38 at
  2.000 s and 5.700 s, the preceding Studio API snapshot returned review masks covering
  the full marked address region when those frames were scanned. They still
  require review. The 5.700 s frame was explicitly added using a test capture
  hint; an ordinary upload does not normally scan it.
- **Verified automatic redacted export is not complete on this branch.** The
  project's actual `/render` and `/export` endpoints return HTTP 409 in the
  Design build. The two locally verified samples below were manually masked
  synthetic demos, not outputs from those endpoints.

中文重点：先用手机把假资料拍成普通视频，存好再上传和评估，不用实时遮挡。
“上传成功”“看到了字”“每一帧都有盖住”和“导出后检查过”要分别验证。

## Design regression scope and deployment boundary

The original 21 synthetic cards are a category-output regression, not a
video accuracy or box metric. The source script is re-run unchanged against
the pre-change checkout and worktree. Additional synthetic cards have
independent value boxes; only same-category matches at IoU at least 0.50
count as automatic hits. An uncertain positive counts as a miss for
automatic classification and may still be useful for review. A box can
cover all target ink but miss IoU because it is over-wide; neither test
proves that final video pixels are redacted.

Rule v2 uses whole Malaysian format checks, locality and nearby-field
evidence. The original trusted text model is not retrained to claim these
results. It uses the original frozen features_v1/my_v1 feature definitions
at training and inference. The Hybrid decision and source-pixel geometry
continue to use one Python adapter rather than a second classifier or API.
No geometry or thresholds are tuned to exact fixture values.

Official scope remains Malaysian phone and personal address with English
and Bahasa Melayu context. Optional Mandarin and Mandarin-English
field-cue development targets Malaysian formats only. China-format fields
are outside scope; Chinese OCR readability alone is not automatic detection.
The canonical EasyOCR configuration is Latin-only; positive Mandarin
results from RapidOCR do not establish EasyOCR support or general accuracy.

The Design PoC in this checkout is loopback/local CPU only, with no external
OCR vendor. A future hosted Studio would receive source files on the
project's server, so it would not be device-local. Before handling actual
personal footage, validate TLS, authorization and session isolation, per-job
storage/access, retention/deletion, resource limits, reviewed and verified
export, and a consented fictional-data deployment pilot. Deployment,
capacity and production privacy were not validated in this Design run.

## What changed in this P1 worktree

- Rule v2 validates complete Malaysian number shapes and paired
  parentheses, adds narrow field-bound shipping/identifier negatives,
  and retains conflicting cues as review. A clean isolated postcode is
  not a personal address. Explicit foreign jurisdiction blocks automatic
  address confirmation. The fitted model, parity path and weights stay unchanged.
- Address grouping ties the value to the correct nearby label or column;
  distant public text is not borrowed as a competing cue. Strong
  structured address evidence can confirm an aligned address only
  with model class agreement, adequate OCR and no contrary cues. A weak
  unlabelled street/house line is still distinct from a confirmed residence.
- A failed full-format reading under a real phone label can request a
  single bounded visual reread. A recovered complete value must align
  with the original ink and match closely. The original proposed region
  is retained; no digit is silently removed or fitted to an expected case.
  Partial, conflicting, uncertain and out-of-scope values remain distinct.
- Two previously reviewed fringe cases are intentionally not reclassified:
  unlabelled digits may still be an identifier, and an unlabelled street
  can still be public. The appropriate result is a review proposal, not
  a false confirmation.

### Original 21-card category regression (sealed before value-only geometry)

The exact same card script and cached RapidOCR 1.4.4 ran on HEAD 9b9fcf0
and the worktree under the same diagnostic resource profile. All 21
scans completed on both. The legacy result was also reproduced with the
unmodified provider settings. The count of cards meeting the prior
expectation improved from 14/21 to 19/21, **not a general accuracy measure**.

| Original card | Before | After | Reason / remaining limitation |
| --- | --- | --- | --- |
| Bracketed landline | UNCERTAIN | PHONE | Whole value with paired area-code parentheses, normal model gate. |
| Plain digit string | UNCERTAIN | UNCERTAIN | The plausible numeric format is not enough to infer a private field without a label. |
| English delivery address | UNCERTAIN | ADDRESS | Explicit local field, house locator and street structure agree with the model's top class. |
| Alphanumeric unit address | UNCERTAIN | ADDRESS | Unit and street structure attach to the explicit address field; its glyph coverage is a separate box check. |
| Unlabelled address | UNCERTAIN | UNCERTAIN | A house/road-shaped string alone does not resolve the personal/public ambiguity. |
| Tracking number | UNCERTAIN | No proposal | Bound tracking label outweighs phone-like digits; strong conflicting context still reviews. |
| Isolated postcode | UNCERTAIN | No proposal | No address evidence in this clear isolated case. |

The other 14 category rows were unchanged. The dual number card retained
both PHONE results after a tightly scoped independent repeat read, not
by dropping an extra character by hand. The initial broad PHONE-threshold
regression was caught and reverted; standard PHONE model support stays
at the existing gate. Backend: 130 baseline passed; 248 passed with
the sealed phone/rule/spatial work; 255 passed in the final integrated
value-localization run (no failed or skipped tests; one dependency deprecation warning). The final result remains a Design PoC.
Both cached CPU backends passed the same four-scene format-only versus
contextual-rule comparison; those runs share OCR tokens within scenes.

### Independently labelled synthetic evidence

These are small diagnostics, not a release artifact, held-out footage,
or rendered-mask verification. The tested development card sets were
frozen and paired by geometry, font and OCR engine. As released,
software changes may require another independently labelled review.

| Run | Matching unit | Before | After / observed limit |
| --- | --- | --- | --- |
| Full expanded Malaysian core, RapidOCR Hybrid immutable source pair | 36 cards, 25 positive value instances, category and IoU ≥ 0.50 | 13 TP / 4 FP / 12 FN; precision 76.47%, recall 52%, F1 0.619; 15 uncertain | 15 TP / 7 FP / 10 FN; precision 68.18%, recall 60%, F1 0.638; 4 uncertain. Both proposed targets remain unmet. |
| Targeted Malaysian slice, RapidOCR Hybrid | 9 cards with 7 positive value boxes, category and IoU ≥ 0.50 | 0 TP / 0 FP / 7 FN; 9 uncertain | 1 TP / 4 FP / 6 FN; 2 uncertain. Four hard boxes include too much of the line. Value-region coverage minimum 96.11% in both, not output redaction. |
| Optional Mandarin / Mandarin-English development snapshot | 6 cards, 5 Malaysian target values and 2 explicit China-format controls | 0 TP / 0 FP / 5 FN; 5 uncertain | 0 TP / 1 FP / 5 FN; 5 uncertain. Four appropriate UNCERTAIN proposals and one over-wide confirmed address cover ≥99.38% of each Malaysian value region. China controls are not hard positives; the +86 sample still raises review. |
| Three newly encoded carrier/cadence clips, pre-phone-retry snapshot | local Rapid-only CPU diagnostic profile | No paired earlier carrier measurement | 3/3 reached review and deleted, 9 completed samples, no fallback. The 400–667 ms envelope flash was outside the upload grid; a direct visible-frame scan yielded UNCERTAIN. A shade-invoice box missed strict geometry. |

Independent value-only rereading was added after the initial card results.
The corresponding real 9-card and 6-card reruns had **unchanged strict
counts**: 1/4/6 and 0/1/5 respectively (TP/FP/FN). Two separate real-engine
examples produced an inconclusive reread (different or contradictory OCR),
and the original boxes were retained. This is an implemented conservative
fallback and a measured geometry limitation, not a claimed fix for all
oversize boxes.

The exact final source lock also ran the independent 10 marked synthetic
address points: strict automatic IoU 0/7 before, 4/7 after; full proposed
region coverage 7/7 both; 0/3 absence controls proposed an address. These
are point measurements, not video-temporal safety.

### Completed 40-clip paired Studio upload

The pair uses the same 40 ordered clip IDs and SHA-256 digests, RapidOCR
1.4.4 with only the Rapid OCR engine injected, Hybrid inference with the
same classifier and weights, fixed one-second sampling, the same 180 s
timeout, and the same local resource cap (intra 2/inter 1, OpenCV and
OMP/MKL/OpenBLAS 1). Only the pinned P1 source changes. The complete
JSON and flushed JSONL agree for all rows. Actual decode ran through PyAV;
EasyOCR and the FFmpeg CLI are not part of this run. Earlier separate
four-scene checks tested both OCR engines.

| Observed measure | Baseline | Locked P1 build |
| --- | ---: | ---: |
| Reached review / jobs removed | 40/40 / 40/40 | 40/40 / 40/40 |
| Completed scans: had candidates / empty | 440: 277 / 163 | 440: 277 / 163 |
| Low quality, skipped, failed or rules fallbacks | 0 each | 0 each |
| Confirmed ADDRESS proposals | 0 | 128 |
| Confirmed PHONE proposals | 0 | 0 |
| UNCERTAIN proposals | 1,295 | 1,165 |
| Clips with any ADDRESS proposal | 0/40 | 32/40 |
| All preview proposals | 1,295 | 1,293 |

The 128 are proposals on sampled frames, not separate unique addresses or
verified correct results. Zero phone proposals do not measure phone recall:
generated labels used text placeholders rather than numbered positives.
Zero worker-reported unscanned intervals does not mean the unsampled frames
were read. Three earlier default-resource attempts timed out and were
removed; 37 were unobserved on that earlier interrupted attempt. That is
separate from this completed capped pair. The observed sums of per-job wall times were 23:49.604 and 19:13.407.
Background load was not measured, so these numbers do not establish a speedup.

The expanded 36-card strict pair uses the same image annotations and
includes neither of the two separated Chinese-boundary cases. The
changed strict cases include new phone and condominium hits, four
over-wide confirmed address boxes (strict FP + FN), and one suppressed
hard false positive in paired columns. Precision fell by 8.29 percentage
points while recall rose by 8 points. The proposal's ≥80% precision and
≥85% recall targets are not demonstrated by this development set; formal
recorded acceptance still needs independent staged fake-label recordings,
labels and real exported-media verification. Synthetic follow-through
does not test deployment.

The local Design ZIP contains Paired_Full_Video_Summary.json,
Paired_Full_Video_40.csv and Paired_Full_Static_Summary.json, with
sanitized source/input checksums and actual paired results.

See the [sanitized Design evidence](../evaluation/diagnostics/p1_design_2026-12-16-regression.json)
for the 21 before/after rows, integer counts and runtime fingerprint.

## V9 follow-up: value geometry and optional Mandarin

The P1 follow-up keeps the existing classifier and API. It separates a
field's verified value box from the wider region needed for human review:

- Independently separated OCR value tokens are kept without the earlier
  extra address-review padding on confirmed detections. When the OCR line
  combines a label and its value, a bounded crop has to reread the complete
  normalized value, geometrically agree, and preserve separately observed
  continuation words. A crop-border box is accepted only when actual
  source pixels on both sides demonstrate a quiet gap. Low confidence,
  conflicting reads and thin/stained edge ambiguity keep review geometry.
- Known same-role Chinese/English compound labels may cross the script
  boundary without a space. Automatic confirmation needs a readable bound
  value, valid Malaysian phone format or corroborated Malaysian address,
  and verified geometry. Foreign numbers, unrelated tracking references
  and conflicting roles are not automatic Malaysian positives. This is a
  scoped RapidOCR-supported optional extension, not evidence that the
  original EN/MS logistic model learned Chinese.
- A first row that has both the label and value can attach a genuinely
  aligned lower address line. Neighboring fields remain separate.
  For genuinely multiline confirmed values, the bounded mask guard keeps
  the originally observed far edge rather than letting a slightly narrower
  reread shave it off. It does not restore the removed left-hand label.
  Overlapping or unverified rows remain in review.

The final v9 backend suite passed 292 tests with no failures or skips
(one dependency deprecation warning). A v8 intermediate narrowed one
synthetic address beyond its previously reviewed region; it was not
accepted as a non-regressing build.

The frozen 42-image independent synthetic pair (36 Malaysian positive
values, six scope/negative controls) all completed with no fallback.
Same-category IoU ≥ 0.50 matches were 4/36 on the previous build and 10/36
on the current build. TP/FP/FN changed from 4/7/32 to 10/9/26, precision
from 36.36% to 52.63%, and recall from 11.11% to 27.78%. Despite the higher
precision ratio, absolute strict false positives increased. Chinese-only
matches improved from 0/9 to 5/9; mixed Chinese/English remained 1/9.
A suitable proposal (including review) covered at least 95% of the
annotated value area for 24/36, up from 19/36. Both official development
targets remain unproved; these are not independent recordings or burned-in
mask output assessments.

On the 7 selected address-positive synthetic frames, v9 restored 7/7
full initial review-proposal coverage after the intermediate v8 6/7.
The one shrunken region moved from 92.34% back to 100%. All three absence
controls had no address proposal. Automatic strict address matches were
1/7, down from 4/7 in the earlier snapshot; six remain reviewable rather
than claiming verified localization when the OCR rows conflict.

The preceding 40-video pair below verifies its earlier locked build's
upload-to-review behavior. It is not a v8 rerun, box-accuracy evidence,
an every-frame check, verified export, or production acceptance.

### V10 follow-up: bilingual field variation and independent reread

RapidOCR's cached CPU recognizer can read Chinese field text. Local
EasyOCR is English-only with the available weights; this work did not
download models or change the trained EN/MS classifier. Mixed labels failed
in practice due to aliases, conflated label/value boxes and split OCR
tokens, not simply because characters were Chinese.

V10 recognizes more explicit contact/mailing roles, including same-role
English/Han aliases separated by a visible marker or joined by OCR.
A contact channel without a whole valid Malaysian telephone is not a
phone positive. A mailing label without Malaysian scope is not automatic
proof of a Malaysian address. Recognized printed shipping/reference fields
are separate from nearby sensitive values.

A second bounded crop can be attempted only for an already selected
merged field. An earlier clean strip or the full original padded first
line can be used; the second path accepts only independently separate
tokens that reread the whole exact value. Repeated hyphens are reconciled
only once and only for high-confidence overlapping phone tokens that
collectively match the original value exactly. No digit is inserted,
removed, transposed or inferred. Missing or contradictory recognition
remains reviewable.

On a known development example, mixed telephone value IoU increased
from 0.482 to 0.519. A separate unit-address value narrowed with IoU
0.624 to 0.686; mixed and low-contrast address examples without an
independent exact read still retained their original proposal. These
examples were not counted as a third blinded generalization result.
The final v10 backend suite passed 316 tests without failures or skips;
the same dependency deprecation warning remained.

On the six original optional Chinese/mixed synthetic cards, v10 produced
4 TP, 0 FP and 1 FN among five Malaysian values (v9: 3/0/2; v6: 0/1/5).
All six scans completed without a fallback. The new strict hit was the
mixed-script telephone; the mixed-script address remained a wide
UNCERTAIN review proposal. The China-format controls were not hard
positives; the +86 example was still queued for review.
A repetition of all ten pinned synthetic video frame probes returned
the same v9 safeguards: 7/7 full review-proposal coverage and 0/3 address
proposals on absence controls. The number of automatic strict address
matches remained 1/7 (the earlier snapshot had 4/7); the remaining six
were routed to review. These are sampled proposals, not masked pixels.

The fixed 36 English/Malay cases (including negatives) reached
**18 TP / 3 FP / 7 FN** (85.71% precision, 72.00% recall), from
15 / 7 / 10 (68.18%, 60.00%) in the preceding v6 evidence. All 36
completed without fallback. This is repeatable synthetic development
evidence, not a real-footage score or a guarantee that all boxes fit.

A fresh 34-card synthetic style holdout was frozen before opening the
v10 results and run unchanged on v9 and v10. Both had **7 TP / 4 FP /
21 FN** (63.64% precision, 25.00% recall), including 2/4 pure Chinese and
3/16 mixed-language strict matches. There were 20 review proposals,
17 overlapping labelled positive values. At least 95% of the value was
covered in 22/28 when review proposals were included, compared with
11/28 using only confirmed boxes. All six control cards avoided hard
positives; three still triggered a review proposal. All 34 completed
without fallback on both pins. The v10 change therefore addressed
specific known merged-field cases but did not establish a general gain
on independent layouts. The official 80% precision / 85% recall
recorded acceptance targets are not established; **do not remove
review or release videos based on this evidence**.

An aggregate read of the styled holdout showed that the mixed result was
not simply an OCR language failure. Of eight mixed address fields, one
was a strict hit; six of seven misses still had an overlapping uncertain
proposal (two at IoU at least 0.50), and one produced no candidate. Of
eight mixed phone fields, two were strict hits; four misses returned an
overlapping uncertain proposal and two had the right class but the boxes
were too wide. Raw OCR tokens overlapped each of these 13 missed values;
that does not mean all of their words, digits or boundaries were read
correctly.

A later verified blank-strip retry with narrow normalization of the
common house marker was tried **outside the working runtime**. It was
not retained: on 16 additional reserved synthetic cards, the v10 and
experimental pins both produced 1 TP / 0 FP / 12 FN for 13 scoped
addresses, with 3/13 above 95% value coverage using confirmed or review
boxes. Both processed all cases without fallback; three controls had
no confirmed false positive, one still triggered review. An
improvement on a known development example did not generalize to that
reserved layout test. No results from these four datasets are pooled.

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
| R07 | [Malaysian runtime rules](../backend/app/ai/rules/my_v7.json) (my_v1 remains frozen for model features; current runtime rules are my_v7) and [precedence](../backend/app/ai/rules/__init__.py), including English/Malay cues, phone/address components and order/invoice/reference/price/date/public-location cues. | Inspect [rule tests](../backend/tests/ai/test_rules.py). Check valid test-only numeric phone formats and similar-looking negatives on recorded scenes. XXX placeholders are not numeric positives. |
| R08 | [Source-pixel spatial grouping](../backend/app/ai/spatial.py) joins aligned multiline address evidence, accounts for slanted/overlapping OCR lines and constrained OCR label errors, and keeps unrelated shipping columns out of address runs. | Review [geometry tests](../backend/tests/ai/test_spatial.py). A line-level OCR box may still include the label cue. The recorded spatial-vs-token ablation and robustness comparison are open. |
| R09 | [Fictitious text generator](../evaluation/data/generate.py), [family-disjoint splits](../evaluation/data/split.py), [data sheet](../evaluation/data/DATA_SHEET.md), [recorded-session freeze](../evaluation/labels/freeze.py) and separate [synthetic video intake](../evaluation/data/synthetic_video.py). | Check reproducibility and partition membership. Recorded validation and untouched recorded test with consent and reconciled labels are still missing. Generated clips do not fill either partition. |
| R10 | [Shared text features](../backend/app/ai/ml/features.py), [grouped Logistic Regression training](../backend/app/ai/ml/train.py), [trusted checksummed inference](../backend/app/ai/ml/infer.py), [model card](../backend/app/ai/ml/model_card.md) and [calibration tool](../evaluation/experiments/calibration.py). | Verify feature parity and model integrity; OCR confidence and geometry are not classifier training columns. Calibration and feature drift need recorded validation. Scores are not established as calibrated probabilities. |
| R11 | The [hybrid adapter](../backend/app/ai/fusion.py) combines OCR confidence, rules, model and spatial evidence; [tests](../backend/tests/ai/test_fusion_confidence.py) cover conflicts, `UNCERTAIN`, fallback, OCR failure and bounded review geometry. An ML-suggested PHONE still needs a plausible number format for confirmation. Structured uncertain address proposals receive a bounded margin without being confirmed. | Inspect actual review boxes and separately count confirmed vs. uncertain. Never interpret a fallback/failed/empty scan or review proposal as proof that privacy risk is absent. Test numeric phone and address recordings against the actual app. |
| R23 | [Frozen replay](../evaluation/experiments/replay_frames.py), [box metrics](../evaluation/experiments/metrics.py) and [publisher](../evaluation/experiments/publish_frame_artifact.py); format-only and contextual rules are compared on identical cached OCR. | Run the final held-out recorded test once after freezing configuration. Report counts and observed scores against the proposal targets, not a synthetic score presented as final. |
| R24 | [Engine benchmark](../evaluation/experiments/ocr_benchmark.py), [replay and ablations](../evaluation/experiments/REPLAY.md), [diagnostic publisher](../evaluation/experiments/publish_diagnostics.py), [real Studio API smoke](../evaluation/experiments/synthetic_video_smoke.py), [frame probe](../evaluation/experiments/synthetic_visibility.py) and [pixel checker](../evaluation/experiments/verified_fixture_output.py). | Finish real recorded robustness, CPU/calibration and cross-module sampling/tracking/leak tests. P3 supplies real temporal/output results and serves reviewed artifacts; P2 displays them. The [artifact registry](../evaluation/artifacts/manifest.json) is not populated with synthetic runs as final measurements. |

## Evidence available now

| Check | Observed result | Boundary |
| --- | --- | --- |
| Historical backend regression on the preceding Design worktree | **255 passed** versus 130 at baseline; one dependency deprecation warning, no failed or skipped tests. | Does not measure held-out accuracy or exported pixels. |
| Completed matched 40-clip Studio uploads | **40/40** reached review and were removed on both source pins; **440** completed Hybrid CPU samples each; no failure or fallback. **128** ADDRESS proposals after vs **0** before. | Same inputs and binding, synthetic pipeline evidence. Addresses are sampled proposals, not precision, unique people or rendered checks. |
| Latest locked CPU frame probe | Address matches **0/7 → 4/7**, with **7/7** marked address regions fully covered by initial review proposals in both; **0/3** address proposals on absence controls. | Selected synthetic frame points, not temporally complete analysis or export verification. |
| Earlier Studio upload/review on #38 with explicit capture hint | **12** completed RapidOCR/hybrid samples, zero fallback. The API's proposed review masks covered **100%** of the checked address region at 2.000 s and 5.700 s. Test job deleted. | Used an explicit test capture hint at 5.700 s. The regular upload grid is approximately one sample per second; without the hint it may skip that appearance. No actual exported output. |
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
## Windows continuation: v12a result (not promoted)

The isolated v12a candidate added original-ink segmentation and complete local OCR rereading
as an optional fallback for merged fields. It requires original-row alignment and rejects a
nearby duplicate before choosing a crop. It did not replace the working v10 runtime.

On 12 controlled development cards (10 values), strict TP/FP/FN improved from 2/2/8 to
5/1/5. The candidate passed 324 backend tests, preserved complete review proposals and
suggestions on all 7 checked synthetic address frames, and generated no address proposal on
3 absence frames. The locked 36-card core (18/3/7) and the six-card optional test (4/0/1)
both matched v10. None of these checks verified exported pixels.

On the independently frozen 56-card paired synthetic set (96 values, 8 negative-only cards),
both runs completed without fallback and remained at 19 TP, 2 FP and 77 FN: 90.48% precision
but 19.79% recall. Strict automatic hits: English 3/24, Malay 5/24, Chinese 10/24, mixed
1/24; neither revision passed the requested per-language precision and recall thresholds.
There were 31 no-proposal misses with a matching normalized original OCR read, 3 with
nonexact original OCR and no proposal, 37 high-coverage review-only misses, 4 partial
review-only misses, and 2 overly wide hard detections. Raw tokens overlapped all 77
missed fields. This evidence points to upstream label/value association (not simply OCR
reading capacity) for many misses, but does not identify a specific cause for each.
Retain review and do not release on this test evidence.

## Windows continuation: pre-grouping v13 (not promoted)

The isolated v13 tried pixel-derived deskewing and separate OCR of physical cue/value
cells before general grouping. New fields could enter review only; none changed
existing hard classifications. No runtime code from v13 was copied into the worktree.

The same 34 frozen synthetic stills (56 values, 6 all-negative cards) completed
without fallback on both pins. Strict matching remained 14 TP / 0 FP / 42 FN:
100% precision over 14 predictions, 25% recall. Phone 9/28 and address 5/28 remained.
Appropriate >=95% value coverage with review increased from 25/56 to 27/56;
the two improvements were English and Malay phone fields. Address and mixed-language
counts did not improve. Coverage increased on four values and decreased on none.
New review proposals were 5, all overlapping positive regions; negative-only card flags
did not change. v13 preserved 7/7 selected synthetic address review boxes and 0/3
address-negative flags, and passed 336 backend checks.

A separate exact Malay/Han role-grammar probe passed seven unit cases but did not
improve strict detection or area on the 12 development examples. Mixed wrapped
values still lacked intact grouping, and one correctly bound Chinese value still
failed scoped evidence. Neither probe was promoted. These synthetic observations
are not held-out recorded acceptance (Design >=80% precision and >=85% recall
separately for phone/address), do not meet the newer >90% per-language target,
and do not establish that exported video pixels are masked.

For the next evidence set, use fictional printed content only. Two independent
annotators, blind to detector outputs, should outline each cue, each line of the
complete sensitive value, its whole-value region, and adjacent dividers or non-target
fields, with source timestamps for recorded appearances. Reconcile before scoring.
Split development/calibration/final tests by layout-template family and recording
session; all geometric variants of an instance stay together. Negative controls
should include blank personal fields adjacent to plausible-format tracking digits,
public help-line blocks, invoice/postcode fields, neighboring cells, and non-Malaysian
formats. Include actual motion/occlusion and label the complete values instead of
using model-produced boxes as ground truth. Do not collect real mailing labels.

## 17 December 2026 · Windows open development

The active checkout remains the existing v10 work at 9b9fcf0. No replacement was selected.
See [paired counts and miss triage](P1_OPEN_COMPARISON.md). EN, MS, ZH and MIXED
denote English, Malay, Chinese and Chinese–English. Each cell must independently
exceed 90% precision and recall. Undefined precision cannot pass.

### What changed

* PHONE R1 requires an independent full number and an unambiguous private field.
  R2 adds whole bilingual caption parsing and possessives in an isolated adapter.
  A role alone cannot promote a number. Contradictory owners veto a translation.
  The seven mixed scenes are a development subset. Two false positives remain.
* ADDRESS R18 keeps prior unreviewed boxes available for review. Its 13 strict
  matches on 36 targets each contained at least 95% of the truth envelope.
  Counting typed and review boxes together raised that containment count to 20.
  Sixteen targets still lacked that coverage. Malay automatic recall regressed
  from 8/9 to 6/9. R19 separately tests Chinese house-number suffixes and
  bilingual road lines inside the same ownership and source verification path.
  Civic syntax alone establishes neither nationality nor a private owner.
* The paired scripts reject failed hybrid scans and fallback. All completed
  still runs passed these checks. No failed scene was excluded to compute rates.
  CPU workloads overlapped. Timing is unsuitable for throughput qualification.

### Local reproduction

Use the existing ignored experiment directories, pinned local models and
.venv311. From the repository root, regenerate the sanitized table from the
completed receipts with the following PowerShell commands.

```powershell
$env:PYTHONPATH = "$PWD"
$py = '.venv311/Scripts/python.exe'
& $py -m evaluation.experiments.p1_open_comparison
$z = "$PWD/evaluation/private"
$a = "$z/p1-direct-address-20261216"
$p = "$z/p1-phone-authority-dev"
$env:OMP_NUM_THREADS = $env:MKL_NUM_THREADS = '1'
$env:PYTHONPATH = "$p;$a/api-dev-deps;$a;$z/p1-open32-inline-phone-dev;$z/p1-direct-phone-panel-20261216;$z/p1-v23-endpoint-phone-dev;$z/p1-phone-contact-graph-dev;$PWD"
& $py -m pytest backend/tests "$p/test_phone_field_claim_r2.py" -q
```

For fresh inference use an isolated copy with new output paths. Original receipts
are protected against replacement. The phone scripts are score_phone_field_authority_r1.py
and score_mixed_r2.py with --pack independent. Address scripts are score_open36.py,
score_r18_full20.py and score_r19_focus.py. The latter two use the no-postcode
pack and the Chinese/mixed subset respectively. The experiment dependencies and
receipts are local only. A clean Git clone cannot reproduce these runs alone.

### Studio and P3 handoff

studio_r18_default.py and studio_r18_motion.py generate the same 65-frame,
30 fps H.264 clip and use the local FastAPI TestClient upload, analysis,
review and deletion routes. The test wraps scan_frame in process with R18.
It checks source detections before tracking. No browser or live service was changed.

| Mode | Sampled frames | Hits | No sample | Sampled miss | Incorrect box |
|---|---|---:|---:|---:|---:|
| Ordinary | 0, 30, 60 | 0 | 2 | 0 | 0 |
| Offline hints | 0, 10, 25, 30, 45, 58, 60 | 2 | 0 | 0 | 0 |

The two ADDRESS appearances occupy [333,400) and [1333,1733) ms. Both jobs
reached review_required, passed bounds and private-key checks and deleted
staged media. There was no PHONE target in this clip. P3 can evaluate merging
bounded shot midpoint proposals with ordinary scheduled samples via existing
capture_events, using decoded timestamps, UNCERTAIN and null proposed category.
The offline detector also proposed two blank shots. Small changes and gradual
motion may escape the luma threshold. A production budget and real recordings
are still required. Source hits provide no evidence of exported masking.

The independent V5 results remain historical. The 24-clip reserve remains sealed.
No new final holdout was scored. Before a release attempt freeze unseen layout
families and recording sessions, then evaluate one combined candidate on all
eight cells. R04–R11 and R23–R24 remain open.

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


## 19 December 2026 P1 implementation continuation

The current P1 source path includes additional bounded field association and source-value localization. In `backend/app/ai/spatial.py` and `backend/app/ai/rules/__init__.py`, common English and Malay field-label spellings with and without spaces are associated only with explicit field context; tracking, waybill, postcode and routing labels remain negative boundaries. Inline colon-delimited candidates are split only after a recognized label and a complete phone shape or credible address structure. In `backend/app/ai/fusion.py` and `backend/app/ai/value_localize.py`, source crop geometry is confirmed with local CPU OCR. Phone text is never corrected. Compact addresses can tolerate only narrow crop-read errors while preserving exact ordered digits, complete structure, and a localized crop box. Unresolved or conflicting cases remain review-only.

On current code, three independent generated development batches produced 100% precision and recall in every English/Malay PHONE/ADDRESS cell at one-to-one same-class IoU >=0.50. Counts were R447 2/2, R448 2/2 and R449 6/6 per cell. This is 10 fictional still-image targets per cell in total. R449 separately measured 99.92%/100%/99.65%/100% target ink coverage for EN PHONE/EN ADDRESS/MS PHONE/MS ADDRESS and zero non-target ink pixels covered. One duplicate review proposal remained. Refer to [the R447–R449 comparison](P1_OPEN_COMPARISON.md) and the private truth/prediction/summary receipts for exact per-image evidence.

CPU latency in the final current-code replays ranged 1.87–6.41 seconds per still across R447, R448 and R449. The implementation is not real-time. Expensive crop rereads and CPU OCR are current bottlenecks. No per-frame video sampling or tracking code was changed. The actual Design analyzer calls `backend.app.ai.scan_frame`, so P1 fusion changes are on that inference call path, but exports and full recorded-video acceptance are not verified.

The final full backend suite passed 446 tests with one non-failing Starlette/httpx deprecation warning. The current full-code R447/R448/R449 replays each passed all four English/Malay PHONE/ADDRESS cells. Contract snapshot export and the actual local TestClient upload/review/WebSocket smoke passed. The frontend suite passed 33 tests and the TypeScript/Vite production build succeeded. Dependencies were installed locally from the existing Python requirements and npm package lock only. The smoke confirmed `/export` still returns HTTP 409 in the Design implementation, and a conflicting split-digit address remains review-only. These limits mean end-to-end verified masked export and formal acceptance are still incomplete.

### 19 December 2026 — supplemental sampling and unfamiliar layouts

The actual P3 decode loop now calls a bounded motion sampler on each already-decoded frame. The sampler downsizes frames, measures changed-pixel components, rejects broad exposure changes, and rate-limits additional OCR samples. It retains fixed one-second samples and explicit recording-event hints. It does not infer sensitive content or create masks. `evaluation/private/p1-dev-r450-brief-upload-video/run-003/summary.json` shows the 50-frame fictional clip received seven scans instead of five. Both one-frame off-grid phone appearances were detected at zero delay. A context-free number remained review-only. This is a narrow development observation. Production-scale latency, camera-motion false-trigger rate and decoded export have not been measured. Native render/export remains HTTP 409.

The R451 8-image synthetic batch isolated compact field labels, compact letter/postcode tokenization, continuation rows, and duplicate OCR-variant localization scheduling. Current code handles these via spatial field association, textual structure normalization used only for classification, and retrying equivalent same-line candidates before assigning the next class geometry slot. Source OCR strings and phone digits are not changed. The latest R451 same-class IoU >=.50 results are 4/4 TP, 0 FP, 0 FN in each of English PHONE, English ADDRESS, Malay PHONE and Malay ADDRESS. One duplicate review-only ADDRESS proposal remains. Automatic ink coverage was 99.90%, 100%, 99.82%, and 100%, with zero non-target ink covered in those four cells. This is N=4 per cell and remains synthetic development evidence. Earlier R447–R449 replays have not yet been rerun after these latest changes, so the prior combined metrics do not describe one frozen current revision.

Latest focused tests pass, 267 P1 regression tests and 3 motion-sampler tests. The complete backend, contract, frontend and application integration suites remain to be rerun after these changes. There is no decoded-output evidence and no basis to unseal the formal blind test. Continue from `evaluation/private/P1_FINAL_CHECKPOINT.md`.


### R452 and current candidate validation

Current-source R447/R448/R449/R451 synthetic still replays are 14 TP, 0 FP, 0 FN per English/Malay PHONE/ADDRESS cell combined (N=14 each), with all individual batches at 100% P/R. R452 run-006 evaluated four generated source-disjoint 3-second videos through actual local upload and the motion-supplemented analyzer. On actually sampled frames, each of the four groups had 6 TP, 0 FP, 0 FN from 12 scanned samples (6 positive and 6 negative), 100% P/R, and same-class IoU >=0.50. Sampling timestamps were 0/1000/1200/1400/1500/2000ms. The timeline audit found 13/13 target-visible frames covered by proposals, including brief re-entry. Source-pixel audit measured 100% target ink, zero non-target ink and zero blank-frame masked pixels, with 6.65% maximum frame area fraction. These are synthetic development results, not held-out recorded acceptance.

Latest verification passed 457 backend tests, the contract snapshot check, 33 frontend tests and the production build. The actual integration remains incomplete: current `POST /render` and `GET /export` are hardcoded to 409 and Verification is permanently `not_run`. No render was produced, no output frames decoded, and no post-render OCR verification occurred. Keep the export fail-closed. R19/R20 implementation, Studio review-to-export lifecycle, audio/timing preservation, decoded residual/collateral checks and native export acceptance remain open. No v10 same-input comparison or real fictional phone-recorded held-out result was obtained. Formal blind remains sealed.


Same-input paired candidate comparison against the pinned v10 snapshot was completed on R451's four already-used development images per language. The 21 frozen source hashes all matched `pin.json`. At IoU >=.50, v10 scored EN PHONE 0/0/4, EN ADDRESS 0/0/4, MS PHONE 1/1/3 and MS ADDRESS 0/0/4 (TP/FP/FN). Current code scored 4/0/0 for every group. Target ink coverage improved from 0/0/49.39/0% to 99.90/100/99.82/100%, and automatic non-target ink fell from 344 pixels in v10's Malay phone box to zero in current. This comparison is on previously used development data, not blind or independent acceptance. Inputs and both isolated outputs are under `evaluation/private/p1-v10-current-r451-paired-dev/`.

### 20 December 2026 integration continuation

The user's explicit authorization integrated `origin/main` (`2bfd8ef`) into the feature worktree. Its P3 upload/review/render/verify/confirm/export implementation is now on the active application path. The merge remains uncommitted. P1 still supplies the sole `scan_frame` adapter used by video analysis and independent output verification. Studio requests adaptive sampling while backend API default remains fixed sampling.

A fresh generated R452 adaptive run scored each required English/Malay PHONE/ADDRESS cell at TP=6, FP=0, FN=0 from 12 sampled frames, with 6 positive and 6 negative samples per cell. Same-class one-to-one IoU was >=0.50. The one-frame 1400ms re-entry was sampled and detected. A paired direct scan of the identical source timestamps found current at 6/0/0 in every cell. The pinned v10 snapshot scored English PHONE 0/0/6, English ADDRESS 0/0/6, Malay PHONE 0/0/6, and Malay ADDRESS 0/1/6. This is generated development data and cannot satisfy independent recorded acceptance.

Current direct CPU scan latency measured 3114.6ms mean, 2009.7ms median and 8038.5ms p95. Paired v10 measured 1408.6ms mean, 1030.1ms median and 3858.2ms p95. These figures cover scanner calls only. Current crop-recovery/local OCR remains a measured performance bottleneck; optimize only after preserving matched detection and target-ink coverage.

A four-video API integration run used scripted review decisions solely to exercise the workflow. All four reached `ready_for_confirmation`, passed decoded-output OCR verification (15 checked frames and 10 intervals each), preserved 30 frames and 3000ms duration, blocked export before confirmation (409) and allowed it after explicit confirmation (200). This does not represent human review or real recorded acceptance. Output receipts are under `evaluation/private/p1-render-export-r452/`. Source-frame pixel audit measured 100% target-ink coverage, no mask pixels in blank frames, maximum per-frame area 7.37%, and 52 non-target ink pixels overlapped in one Malay address case. Reduce collateral while protecting every target.

Latest validation after the merge and padding adjustment passed 472 backend tests, contract export check, 33 frontend tests and the production build. `git diff --check` passed. P3's provider tests include AAC audio and VFR coverage, while R452 clips have no audio. See the current comparison and exact commands in `P1_OPEN_COMPARISON.md`.

P1 remains incomplete. We need fresh source-disjoint fictional phone-recorded footage to establish independent video performance. The current high synthetic development score does not verify >90% precision and recall on held-out recordings. Formal blind remains sealed until runtime and protocol freeze. CPU latency is materially higher than v10. No commit or push has occurred.

### Mask guard band and decoded export follow-up — 20 December

The latest high-confidence mask boxes use a narrower horizontal padding rule in `backend/app/video/tracking.py`. The trigger was 52 non-target ink pixels under the Malay apartment-address mask in the first R452 integrated run. Low-confidence and uncertain masks still have wider protection margins. A fresh isolated R452 rerun preserved all four 6/0/0 detection cells at N=12 scans per cell, with 100% target-ink coverage, zero non-target ink overlap and zero blank-frame masks. Maximum mask area was 7.3336%. It is still synthetic development evidence.

The render/verification/export test was repeated on the tightened source. Four exports passed verification and preserved 30 decoded frames and 3000ms. The API correctly blocked download before confirmation and allowed it after confirmation. The independent decoded pixel audit found 100% target ink pixels darkened and zero blank-frame mask pixels in all four exports. It also found a minimum 99.73% black-pixel rate within a solid mask rectangle, reflecting minor H.264 edge compression. This is not a phone-recorded or human-reviewed acceptance result.

CPU profile on one fictional EN frame used five OCR reads totaling 7906ms within a 9017ms scan. Two full-frame reads took 1849ms and 1386ms; three targeted crops took 2261ms, 852ms and 1558ms. The larger paired current-run latency sample measured 3115ms mean and 8039ms p95, versus v10 at 1409ms mean and 3858ms p95. Crop retries are valuable for accuracy but materially expensive. Avoid dropping them until fresh, source-disjoint validation can test a cheaper policy. The profile JSON is at `evaluation/private/p1-main-adaptive-padding-r452-tight/profile-one-frame.json`.

Backend tests after the geometry adjustment passed 472/472, contract check passed, and `git diff --check` passed. Frontend has not changed since its latest 33/33 test/build pass.

The browser smoke was attempted after API validation. Edge could not start inside the managed sandbox. Chrome reached Studio and the initial unconfirmed export correctly returned 409, then the test timed out at 240 seconds. The test script's stale Accept-button indexing was corrected. The browser path remains unverified; frontend contract tests pass.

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

## P1 development continuation, 20 December 2026

- Current candidate IDs are `my_v6`, `fusion_v10`, `features_v1`, and `lr_my_v1`. Frozen v10 snapshot remains `my_v2`/`fusion_v9` for paired comparison.
- Root-cause changes include supplying an explicitly spatially associated `field_label` to the rule/model inference context, recognizing OCR-collapsed Malay delivery phone labels and English delivery contact-number labels, restoring a missing visual word boundary in unit-number address structure, and avoiding an empty-next-row index error during address-line association. Exact phone digits remain required. Invalid synthetic `010` values are excluded in `synthetic_my_v2`; v1 generated artifacts remain unchanged.
- Adaptive upload keeps the baseline one-second scan clock independent from supplemental samples, with a maximum of two supplemental samples in any rolling second. Development events at 4500/4800ms are separate one-frame arrivals and were both sampled/detected at zero delay in R462 and R463.
- On fresh synthetic R462 and R463 batches, each mandatory English/Malay PHONE/ADDRESS cell independently exceeded 90% precision and recall. R463 was paired against the preserved v10 snapshot on exact sample timestamps. See [P1 open comparison](P1_OPEN_COMPARISON.md) for counts, denominators, source hashes and latency.
- R463 full decoded source-pixel audit found 100% target-ink coverage and zero non-target ink pixels masked across all four source-disjoint clips. A single R463 English ADDRESS raw sample FN remains counted even though adjacent masks maintain temporal pixel coverage.
- The actual R463 P3 MP4 export was independently decoded against source truth masks and accepted keyframes. Target ink coverage was 100%, zero target pixels were outside the masks, all 471,239 covered target pixels decoded at grayscale <=32, and adjacent non-target overlap and blank-frame mask area were both zero. Receipt: `evaluation/private/p1-integration-r463/run-002/decoded-pixel-audit.json`.
- Latest isolated API detection-to-review-to-render-to-export exercise completed on R463 Malay compact. Verification passed, pre-confirmation export returned 409, post-confirmation export returned 200, and the output decoded to all 120 frames and 12 seconds. The scripted test decisions are not evidence of human review. Receipt is `evaluation/private/p1-integration-r463/pipeline.json`.
- Paired local CPU measurements were current candidate mean 1936.9ms / p95 4131.9ms and v10 mean 1938.2ms / p95 4115.4ms. This sampled-frame inference measurement does not establish real-time throughput. Four-frame Windows memory profile measured ~380MB peak working set and ~1.14GB private commit. A 2x1 ONNX thread-limit trial did not repeatably improve latency or memory and was reverted. CPU/memory optimization remains open.
- Physical recorded-video acceptance is pending because new fictional phone recordings were unavailable. Formal blind data remains sealed. Native browser Studio E2E is incomplete after a prior timeout. Do not mark P1 complete or freeze the runtime yet.
- Latest full backend suite previously passed 490 tests with one third-party Starlette/httpx deprecation warning. Re-run after the latest test and implementation edits. Contract check, frontend tests and frontend build also require a final rerun before completion.

## R465 local Studio browser check

On the user's Windows Chrome and running local Studio (`http://127.0.0.1:5173`), the initial R463 synthetic MP4 reached Review but could not be previewed because its MP4 video codec is MPEG-4 Part 2 (`mpeg4`), which the tested Chrome build does not decode. A separate H.264/YUV420P copy of that same fictional source was then uploaded through the UI. It played in the upload preview, completed analysis and reached `review_required` with source video, detections and timeline visible. The source/evaluation original was preserved.

This confirms the localhost application path and UI upload-to-review handoff for H.264. It does not verify reviewer decisions, browser render or browser export. Neither job was reviewed or exported in the UI. The backend's accepted `mpeg4` input and the browser's playback support do not currently align. Browser-compatible proxying or clearer codec validation remains unresolved. The earlier local Chrome timeout in the R464 checkpoint is superseded by this successful same-host connection. Details and the test job ID are in `evaluation/private/P1_FINAL_CHECKPOINT.md` under R465. P1 remains incomplete while fictional phone-recorded acceptance, performance optimization and full final acceptance remain open.
# 2026-12-20 current candidate R464 verification

The current runtime is `my_v7` / `fusion_v10` with `features_v1` and `lr_my_v1`. Rule version v7 excludes the invalid Malaysian `010` mobile prefix while retaining supported number shapes. Generator version `synthetic_my_v2` was already corrected. Earlier R462/R463 scores were generated before the runtime correction, so both existing source-disjoint clips were rerun and relabeled as v7 results. No old v1 truth or manifest was overwritten.

R462-v7 and R463-v7 are independent fictional 12-second video batches. One-to-one same-class IoU >=0.50 sampled-frame metrics are:

| Batch | Cell | TP | FP | FN | Positive | Negative | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| R462-v7 | English PHONE | 23 | 0 | 0 | 23 | 20 | 100% | 100% |
| R462-v7 | English ADDRESS | 23 | 0 | 0 | 23 | 20 | 100% | 100% |
| R462-v7 | Malay PHONE | 29 | 0 | 0 | 29 | 20 | 100% | 100% |
| R462-v7 | Malay ADDRESS | 29 | 0 | 0 | 29 | 20 | 100% | 100% |
| R463-v7 | English PHONE | 24 | 0 | 0 | 24 | 20 | 100% | 100% |
| R463-v7 | English ADDRESS | 23 | 0 | 1 | 24 | 20 | 100% | 95.8% |
| R463-v7 | Malay PHONE | 30 | 0 | 0 | 30 | 20 | 100% | 100% |
| R463-v7 | Malay ADDRESS | 30 | 0 | 0 | 30 | 20 | 100% | 100% |

Source-frame audits for both runs show 100% PHONE and ADDRESS target glyph coverage, zero non-target ink pixels inside mask regions, and zero mask pixels on blank frames. Maximum frame area fraction was 10.18% in R462 and 10.75% in R463. Two one-frame events at 4500 and 4800ms, both within one second, were each sampled and detected at 0ms first-hit delay. All recorded short and long event rows were detected. The two-extra-samples-per-rolling-second limit held while the independent regular baseline was retained.

On identical R463 source hashes and sample timestamps, pinned v10 scored EN PHONE 11/0/13, EN ADDRESS 13/0/11, MS PHONE 19/0/11 and MS ADDRESS 12/5/18. Current v7 scored 24/0/0, 23/0/1, 30/0/0 and 30/0/0. Current direct paired inference measured 1042ms mean, 1154ms median and 2188ms p95 across 158 scans with no failed scan. Earlier four-frame Windows profile reached 965MB peak working set and 1.71GB private bytes. The latency is high and memory is substantial. A thread-cap trial did not show reliable improvement and was reverted.

The current-version P3 API flow on R463 `ms_compact` reached `ready_for_confirmation`, passed 49 frame and 38 interval checks, returned HTTP 409 before confirmation and HTTP 200 after confirmation. The decoded export contained 120 frames over 12 seconds. Its pixel audit recorded 100% target glyph coverage, 471,239 covered target pixels at grayscale <=32, zero target pixels outside active masks, zero adjacent non-target ink masked, and zero blank-frame mask area. Test decisions were scripted, so this is API integration evidence and not human review.

Native browser Studio acceptance remains blocked. The automated browser smoke reached Edge launch but Edge exited immediately with a Crashpad `TransactNamedPipe` error. A desktop Chrome attempt could not connect to the local Vite/API ports and returned `ERR_CONNECTION_TIMED_OUT`. Neither attempt reached the Studio workflow. Do not count them as browser acceptance.

Backend regression passed 494 tests, the contract snapshot check passed, and `git diff --check` passed. Frontend tests passed 33/33 and the production build succeeded. R462/R463 synthetic development results exceed the four numeric gates on two batches, but full P1 remains incomplete. Independent realistic phone-recorded footage with fictional values is unavailable, so recorded acceptance is pending. Native browser Studio end-to-end acceptance also remains incomplete. The formal blind set has not been opened. Performance optimization did not achieve a demonstrated improvement.
# R466 final frozen-candidate status

The R466 final regression run passed 494 backend tests (one existing Starlette/httpx deprecation warning), 33 frontend tests, the shared contract snapshot check, and the TypeScript/Vite production build. The frozen `my_v7` / `fusion_v10` candidate retains the R462/R463 synthetic English and Malay development results. These are not recorded-video or formal blind acceptance.

The local browser Studio opened the fictional H.264 test clip and rendered the source preview, detection review list, masks and timeline. Scripted review decisions for 26 detections exercised UI integration only. Ten tracking-gap review intervals remained open. The review-complete safeguard therefore remained disabled, and no browser Studio render/export was claimed. The prior isolated API path did render and export after confirmation and passed decoded-frame pixel auditing. Keep that evidence separate from native browser acceptance.

Formal blind acceptance is pending until a suitable sealed reserve can be used under a frozen protocol. Physical recorded-video acceptance is pending user-provided fictional recordings. No old real footage or personal data was accessed. The latest recorded scanner measurement remains mean/p50/p95 1042/1154/2188ms across 158 samples. The four-frame process profile reached approximately 965MB working set and 1.71GB private bytes. The thread-count trial did not improve these measures and was reverted. No additional optimization was performed after candidate freeze.

\n