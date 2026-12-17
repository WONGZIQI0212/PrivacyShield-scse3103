# P3 accuracy comparison · 17 December 2026

**Result on generated video.** The updated adaptive mode fully covered all 68 labelled sensitive frames with zero false positives in this small test. The old adaptive mode covered 63. The model and the clips stayed the same across runs. This measures the combined P3 and OCR/grouping updates on development inputs. It cannot establish accuracy on recorded footage or the impact of each individual change.

## Before and after

The previous browser default was fixed at one scan per second. The new browser default is adaptive. Compare rows with the same mode to isolate code changes from the default change.

| Version | Mode | TP / FP / FN | Precision | Recall | F1 | Fully covered frames | Entire appearances covered | Non-sensitive frames with masks | Time |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Before | Fixed 1 Hz | 43 / 17 / 25 | 71.7% | 63.2% | 67.2% | 42/68 | 2/8 | 8/52 | 67.72 s |
| After | Fixed 1 Hz | 54 / 0 / 14 | 100% | 79.4% | 88.5% | 54/68 | 5/8 | 0/52 | 86.57 s |
| Before | Adaptive | 65 / 46 / 3 | 58.6% | 95.6% | 72.6% | 63/68 | 5/8 | 20/52 | 105.87 s |
| After | Adaptive | 68 / 0 / 0 | 100% | 100% | 100% | 68/68 | 8/8 | 0/52 | 118.56 s |

### Where protection changed

| Fully covered frames | Fixed before | Fixed after | Adaptive before | Adaptive after |
|---|---:|---:|---:|---:|
| Stationary cards | 20/20 | 20/20 | 20/20 | 20/20 |
| Brief text between whole seconds | 0/14 | 0/14 | 12/14 | 14/14 |
| Movement, disappearance and return | 22/34 | 34/34 | 31/34 | 34/34 |
| Phone across all clips | 22/39 | 30/39 | 35/39 | 39/39 |
| Address across all clips | 20/29 | 24/29 | 28/29 | 29/29 |

**Verification caught a miss.** Fixed analysis missed every brief appearance in both versions. The old verifier passed that output. The new one returned five findings and required review. Multiple findings may refer to the same appearance. Automatic verification still passed the old adaptive outputs despite incomplete pixel coverage. A passing scan cannot replace visual inspection.

**Processing cost.** Adaptive analysis used 27 scheduled P1 calls in each run. Verification increased from 53 to 60 checked frames. The updated adaptive pipeline took 12.69 seconds longer across 12 seconds of video. These are single wall-clock runs, including analysis, processing and verification. Model loading, fixture generation and scoring are excluded. P1 can internally perform more than one OCR operation per call. CPU load and caching vary.

## How to read the results

- Three deterministic 640 × 240 H.264 clips at 10 fps, four seconds each. Eight sensitive appearances and 52 negative frames include blank backgrounds, a reference number and a price. One labelled value at most is present in each frame. The same telephone and address formats repeat. No private samples were used.
- The harness invokes the actual P3 worker functions with RapidOCR and P1 hybrid inference. It renders untouched mask proposals in temporary storage, without a user correction or public export. The classifier hash, model manifest hash, benchmark script hash and encoded input hashes match across runs.
- A true positive is one proposed mask of the correct category covering at least half of the labelled value's core glyph pixels on that frame. At most one prediction matches. Extra, misplaced, uncertain and wrong-category masks count as false positives. A missing match counts as a false negative. Precision is TP / (TP + FP). Recall is TP / (TP + FN). F1 is their harmonic mean.
- Full coverage requires every core glyph pixel of the sensitive value to be inside the mask union and below intensity 10 in the decoded grayscale output. The label cue is excluded. This solid-mask test is stricter than the detection criterion. It does not test blur, pixelation, legibility to a human or audio. An appearance only counts as fully covered when every frame passes.
- These are frame-level mask metrics. P1's separate box-IoU evaluation, classification scores and the project's held-out release targets require their own evaluation protocol. The 120 adjacent frames are correlated. Further validation needs consented recordings with varied lighting, compression, rotation, fonts, movement, languages, backgrounds and simultaneous labels.

## What changed

1. Adaptive mode detects local clusters of newly visible edges, including those inside the usual retry window. Full-frame checks continue.
2. Optical flow now also traces a first detection backward through up to one second of recent grayscale frames within a 32 MiB limit, and keeps tracking low-confidence detections without forcing an immediate gap. Scene cuts, poor similarity or unreliable movement stop the trace, and uncertain tracks can upgrade cleanly when a later scan resolves.
3. Track confidence combines up to four recent associated P1 readings with more weight on recent observations. Individual detection scores and uncertain categories are preserved.
4. Padding scales with geometry, uncertainty and tracked displacement, clipped to the frame, while targeted retries expand the crop asymmetrically to keep nearby label cues and use ROI upscaling / unsharp refinement to replace weak overlapping OCR reads.
5. Token normalization repairs consecutive `o` characters adjacent to digits, spatial grouping handles colonless labels and wider address prefixes, and the verifier checks the final frame, intermediate times and review intervals directly on rendered frames.

## Repeat the measurement

Run in the prepared repository. The script refuses to overwrite an existing result. A fresh evaluation uses the current code. The two captured outputs include the source hashes from each run.

```powershell
.venv/Scripts/python.exe -B scripts/benchmark_p3.py evaluation/private-rerun.json
.venv/Scripts/python.exe -B scripts/compare_p3.py docs/p3-before.json docs/p3-after.json
```

[Before results](p3-before.json) · [After results](p3-after.json) · [Fixture and scoring code](../scripts/benchmark_p3.py) · [Testing guide](P3_VIDEO_PIPELINE.md)

No model fitting was performed. If a clearly visible label is still misread in a fully scanned, sharp frame, collect the failure for P1's OCR and classification evaluation. If the detection is correct but the mask starts late, drifts or ends early, investigate P3 tracking and scheduling first.
