# PrivacyShield P1 — Design Phase Addendum

**Status date: 20 December 2026**

This editable addendum records implementation progress after the original Design Report. It does not modify or replace the submitted PDF. P1 remains in development and has not passed final release acceptance.

## Integration now available

The user authorized integration of `origin/main` at commit `2bfd8ef`. Its P3 pipeline is present in the feature worktree and calls P1's shared frame scanner. The path supports adaptive upload sampling, tracked mask proposals, edited review, H.264 rendering, decoded-output OCR verification, explicit user confirmation, and a protected export endpoint. The source video remains unchanged. The merge has not been committed or pushed.

A fictional four-clip R452 integration run exercised upload through download. Scripted decisions exercised API behavior only and do not count as human review. All four renders reached the confirmation state after verification passed. Each verifier checked 15 frames and 10 intervals. Each output decoded to 30 frames and 3000ms. Export was blocked with HTTP 409 before confirmation and returned HTTP 200 after confirmation.

## Measured development results

Four generated English/Malay videos were evaluated on frames actually selected by adaptive sampling. Each mandatory language/field cell had 12 scanned frames, including six positives and six negatives. At one-to-one same-class IoU >=0.50, all four cells scored TP=6, FP=0, FN=0, precision=100%, recall=100%. A one-frame label re-entry at 1400ms was sampled and detected at zero delay. These clips are development data made for this implementation. They are not independent phone recordings or blind acceptance.

A paired run of current P1 and frozen v10 used the same four source videos and six timestamps. Current scored 6/0/0 in each cell. V10 scored English PHONE 0/0/6, English ADDRESS 0/0/6, Malay PHONE 0/0/6 and Malay ADDRESS 0/1/6. Current scanner latency was mean 3114.6ms, median 2009.7ms and p95 8038.5ms per scan. V10 measured 1408.6ms, 1030.1ms and 3858.2ms. These CPU measurements cover inference calls only. Current crop OCR recovery is slower and needs optimization without reducing detection or coverage.

Source-ink analysis measured 100% target-ink coverage on the generated visible frames, no masks on blank frames and a maximum frame-mask area of 7.37%. One Malay address mask overlapped 52 pixels of adjacent non-target ink. This is a remaining localization/overmask issue. Pixel coverage is reported separately from class precision and recall.

## Validation and outstanding work

The current integrated worktree passed 472 backend tests, the OpenAPI/contract export check, 33 frontend tests, and the TypeScript/Vite production build. The P3 suite includes AAC audio preservation and variable-frame-rate tests. The R452 clips had no audio.

The four required >90% targets are not yet verified on independently recorded videos. The existing synthetic sets are small and have already been used during development. Obtain fresh source-disjoint fictional phone-recorded footage before claiming recorded acceptance. Keep the formal blind test sealed until the runtime and protocol are frozen, then evaluate it once. Chinese and mixed-language support remain optional extensions. P1 is incomplete until recorded acceptance and remaining latency, overmask and privacy checks are resolved.

Exact evidence and repeat commands are documented in [the P1 comparison](P1_OPEN_COMPARISON.md), with technical workflow notes in [implementation](implementation.md). Local private artifacts are under `evaluation/private/p1-main-adaptive-padding-r452/`, `p1-render-export-r452/`, and `p1-r452-v10-video-paired/`.

## Updated mask and export checks

A focused mask-width adjustment reduced the previously measured adjacent-label overlap from 52 non-target pixels to zero on a fresh isolated run of the same R452 generated scenes. All four language/field groups remained at 6 TP, 0 FP and 0 FN from 12 sampled frames, with 100% target-ink coverage, no blank-frame masking, and maximum frame area 7.3336%. The full API render pipeline was rerun on this candidate. All four clips passed output verification and retained 30 decoded frames and 3000ms. Exports were blocked until explicit confirmation. Every exported frame was decoded for pixel audit, which found all target ink darkened, zero blank-frame mask pixels and no non-target ink pixels overlapped by the source mask rectangles. H.264 decoding produced 99.73%–100% black pixels within solid mask rectangles. These are generated development clips with scripted review, not recorded acceptance.

A one-frame OCR instrumentation profile recorded five reads taking 7906ms total within 9017ms scan time. The extra ROI/crop recovery is the main observed CPU cost and must be measured on new independent examples before reducing it. Full backend tests passed 472/472 after the geometry change. The earlier frontend run remains 33/33 with a successful build.

### Latest tight-mask integration result

The previous 52-pixel adjacent-text overlap was localized to a small horizontal guard band in one high-confidence Malay ADDRESS mask. Narrowing that guard band while retaining larger low-confidence and uncertain padding reduced non-target ink under masks to zero on the fresh isolated R452 rerun. Detection remained TP=6/FP=0/FN=0 in every cell, N=12 scans per cell. Target ink coverage remained 100%, blank frames remained unmasked and maximum mask area was 7.3336%.

The updated candidate was run again through the actual render, independent verification, confirmation and export APIs. All four synthetic outputs verified and kept 30 frames/3000ms. Export was denied before confirmation and allowed after it. All 120 output frames were decoded for a separate pixel check. Target ink pixels were darkened in every tested visible frame, no blank frame had mask pixels, and source mask geometry overlapped no non-target ink. The four validations still used scripted review decisions and generated clips. They do not establish human review or real recorded acceptance.

A single-frame profile counted five OCR reads and 7906ms within a 9017ms scan. The current scanner is slower than the pinned v10 snapshot on paired R452 measurements. Preserve the verified accuracy safeguards while profiling and validating any less costly crop recovery on new source-disjoint development recordings.

The browser test harness still needs completion. Edge launch was blocked by the managed sandbox. Chrome loaded Studio and the expected early export gate worked, but the generated workflow exceeded 240 seconds. The Accept-button loop bug has been fixed, and frontend unit tests/build pass. API integration success does not substitute for this unfinished browser smoke.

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

## Measured P1 continuation, 20 December 2026

### Current candidate and safeguards

The local CPU candidate uses versioned Malaysian rules `my_v6`, fusion adapter `fusion_v10`, the existing `features_v1` path, and `lr_my_v1`. The preserved v10 snapshot remains the comparison baseline. OCR-collapsed field labels now feed rule/model context only when spatially associated. Address structure restores missing spaces around known unit locators without rewriting source OCR. A phone remains automatic only when its observed digits meet Malaysian shape rules and source geometry is independently verified. Unknown and conflicting cases remain available for review.

The staged synthetic generator is `synthetic_my_v2`. V2 excludes invalid `010` mobile prefixes and retains valid `011` formatting. Earlier v1 data and manifests were preserved. An R461 run that included an invalid `010` truth value is retained as a generator defect reproduction and excluded from acceptance metrics.

### Fresh synthetic results

R462 and R463 are separate source-disjoint batches of four fictional 12-second videos each. They include adjacent order/tracking/route/postcode negatives, layout and label variations, motion, re-entry and one-frame arrivals. One-to-one same-class IoU >= 0.50 scoring yields:

| Batch | English PHONE P/R | English ADDRESS P/R | Malay PHONE P/R | Malay ADDRESS P/R |
|---|---:|---:|---:|---:|
| R462 | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% |
| R463 | 100% / 100% | 100% / 95.8% | 100% / 100% | 100% / 100% |

R463 retains one raw English ADDRESS false negative at the scanned-frame level. The system does not count a neighbouring temporal mask as an automatic detection. Its separate decoded source-pixel audit covered 100% of target ink, masked zero non-target ink pixels and left blank frames unchanged in all four clips. Maximum area masked per frame ranged from 7.30% to 10.75%.

On the same R463 videos and adaptive timestamps, v10 recall was 45.8% English PHONE, 54.2% English ADDRESS, 63.3% Malay PHONE and 40.0% Malay ADDRESS. Candidate recall was 100%, 95.8%, 100% and 100%. Candidate precision was 100% in all cells. Paired CPU inference mean and p95 were 1936.9ms/4131.9ms for the candidate and 1938.2ms/4115.4ms for v10. This is not a real-time claim. Full counts, denominators, source hashes and commands are in `docs/P1_OPEN_COMPARISON.md`.

### Integration and remaining acceptance

The current API flow completed analysis, scripted review-state submission, rendering, verification and export on a fresh R463 video. Verification passed 49 frame checks and 38 interval checks. Export was correctly blocked with HTTP 409 before confirmation, then returned HTTP 200 after confirmation. The exported file decoded to 120 frames over 12 seconds. Scripted review exists only to exercise the contract and does not count as human review.

An independent decoded-export audit found 100% PHONE/ADDRESS target ink under active masks, all 471,239 covered target pixels decoded at grayscale <=32, zero target pixels outside masks, zero adjacent non-target ink inside masks and zero blank-frame mask area. The audit is `evaluation/private/p1-integration-r463/run-002/decoded-pixel-audit.json`.

These results support two-batch synthetic development performance only. They do not replace fictional phone-recorded acceptance. New physical recordings are still unavailable, the formal blind reserve remains sealed, and native browser Studio E2E has not been completed after its previous timeout. Windows profiling measured around 380MB peak working set and 1.14GB private commit. The tested 2x1 ONNX thread cap did not provide a repeatable speed or memory improvement and was reverted. CPU/memory optimization, final browser acceptance, and a frozen-protocol blind run remain outstanding. The P1 task must remain marked incomplete until those requirements are resolved.
# R464 current-runtime verification addendum

### R465 browser compatibility observation

The local Windows Studio interface connected successfully in Chrome and processed a fictional H.264 copy through the review-page handoff. The source video rendered in the review preview, with candidate masks and timestamps available. The original synthetic MPEG-4 Part 2 file was accepted and analyzed by the backend but could not be played by the tested Chrome build. This identifies a codec mismatch between backend acceptance and browser review. No browser review, confirmation or export was claimed. Physical recorded acceptance, performance work and sealed blind acceptance remain outstanding.

The implementation now has two independent source-disjoint synthetic video batches scored with current rules `my_v7` and `fusion_v10`. Each mandatory English/Malay PHONE/ADDRESS cell exceeds 90% precision and recall on both batches using one-to-one same-class IoU >=0.50. R462-v7 scores 100% precision and recall in all four cells. R463-v7 scores 100% precision in all four cells and recall of 100%, 95.8%, 100%, and 100%, respectively. The single raw English ADDRESS false negative remains counted. It is not credited through temporal masking.

The two batches cover one-frame events at 4500 and 4800ms within the same second, exit and re-entry, tracking/postcode/routing negatives and varied English/Malay layouts. The adaptive scheduler selected both short events while respecting its two supplemental scans per rolling second. Source-frame pixel audits found 100% target-ink coverage, zero adjacent non-target ink overlap, and zero blank-frame masks.

The current P3 API export gate was checked again. Export returned HTTP 409 before confirmation and HTTP 200 after confirmation. The isolated export decoded to its expected 120 frames and 12-second duration, with every target glyph under an active solid mask and no adjacent non-target glyphs masked. This workflow test used scripted decisions. It does not represent human review or a physical recording.

Synthetic development acceptance is not final P1 acceptance. Fresh English and Malay fictional phone recordings, browser Studio end-to-end completion, final protocol freeze, and blind acceptance remain outstanding. Current local OCR costs about 1–2 seconds per paired scan, and measured Windows private memory is about 1.71GB. These resource costs remain for the team to assess.

Browser acceptance was attempted again. Edge exited while launching under the automated smoke runner, and the signed-in Chrome browser could not connect to the local server ports. These are environment failures before Studio interaction, so the browser workflow is still unverified.

## R466 final integration status

The candidate was frozen at `my_v7` / `fusion_v10`. The local Chrome Studio loaded the fictional H.264 fixture and displayed the review page, source masks and timeline. Scripted test decisions covered 26 detection candidates. Ten tracking-gap review intervals remained open, so the UI completion safeguard was left intact and browser render/export was not attempted. This is integration exercise evidence, not human review. The isolated API render/export and decoded pixel audit remain distinct evidence.

Final checks passed: 494 backend tests with one existing Starlette/httpx deprecation warning, 33 frontend tests, contract snapshot validation and the production build. Direct scanner latency remains 1042ms mean, 1154ms p50 and 2188ms p95 over 158 samples. A four-frame profile reached approximately 965MB working set and 1.71GB private bytes. Formal blind evaluation and physical fictional recorded-video acceptance remain pending. No old real footage or personal data was accessed. P1 engineering changes are frozen and regression-verified, while full acceptance remains incomplete.
