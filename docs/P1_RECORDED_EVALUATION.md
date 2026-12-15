# P1: what runs now and what needs recordings

See the [P1 implementation and acceptance checklist](implementation.md) for each requirement, the measured synthetic-video smoke, and the remaining real recordings.

P1 owns M2 (OCR, rules, preprocessing, spatial grouping and classifier fusion)
and the measurements and handoff for M6. The branch includes the evaluation
tools, not performed recorded evaluations. Do not change the checked-in pending
experiment registry based on a simulated run.

## Run now on Windows

From the repository root with Python 3.11 and the pinned AI requirements:

```powershell
.\scripts\check-p1.ps1
.\scripts\check-p1.ps1 -OcrSmoke -DesignDemo
```

The first command performs the P1 regression suite with no videos or OCR model
downloads. For the optional real-engine checks, use the existing local models or
cache them once with `.\scripts\cache-ai-models.ps1`. The smoke script tests both
CPU engines and hybrid inference on one generated image. The Design comparison
uses four generated scenes. Neither run measures recorded accuracy or live
throughput.

The classifier is trained on fictitious **text**, not on video. The frozen
classifier and its model manifest stay outside Git. To build it locally:

```powershell
$p = '.\.venv311\Scripts\python.exe'
& $p -m evaluation.run_all
```

This creates the synthetic dataset and model without overwriting an existing
evaluation registry. After choosing the model on synthetic training/validation,
the offline text-only report can be produced with:

```powershell
& $p -m evaluation.experiments.synthetic_report --dataset evaluation/private/synthetic_my_v1.jsonl --model-dir models/ml
```

The test partition is reserved for reporting, not tuning. OCR quality, motion,
lighting, camera performance and localization are outside that text-only score.

## When consented recordings are available

1. Record real scenes using only fictitious labels. Keep any generated clip
   (including cartoon/animated boxes) separate as a smoke fixture. Put the clips,
   permissions, oriented PNG/JPEG frames and annotation files in ignored
   `evaluation/private/`. Freeze by recording session, so crops/repeated takes
   never cross partitions. See [recording and label format](../evaluation/labels/README.md).
2. With recorded **validation** only, run the
   [paired OCR benchmark](../evaluation/experiments/OCR_BENCHMARK.md), using
   `--recorded-manifest` and `--isolated-memory`. Report the same-frame
   denominators, startup, warm p50/p95, actual per-engine peak process memory,
   box/character metrics and rules recall. Do not declare the winner from
   generated images alone.
3. Replay the validated set according to the
   [replay guide](../evaluation/experiments/REPLAY.md), using `--ablations` and
   `--calibration-scores`. The four methods share OCR in memory; saved bundles
   contain categories and boxes, not raw text. The original/adaptive comparison
   isolates preprocessing; the original/spatial-vs-token comparison holds OCR
   fixed. The calibration CLI consumes `calibration_scores.json` and reports
   reliability, Brier and log loss without fitting to the test set. Unmatched
   OCR and ambiguous annotation cases follow the documented candidate policy;
   missed scans still count in detection-recall denominators.
4. Pick settings on validation, record the selection, then freeze the replay
   configuration (model, engine and implementation hash). Only then run the
   preassigned final test split with the matching confirmation hash and without
   validation-only flags. Do not tune from that run.
5. Build the baseline and hybrid frame results with
   `evaluation.experiments.publish_frame_artifact`, supplying the corresponding
   pair of bundles, or build OCR, preprocessing, spatial and robustness
   diagnostics with `evaluation.experiments.publish_diagnostics`.
   Keep immutable JSON plus SHA-256 receipts private until reviewed.
   Verify the results actually came from the stated evaluation partition.
   The current targets are ≥80% precision and ≥85% recall, not claimed scores.

## Remaining inputs and owners

- **P1 + team:** Consented staged sessions, adjudicated labels, validation
  evidence, a frozen configuration and untouched final-test sessions. Report
  exclusions, examples of failure and undefined metrics as N/A.
- **P3:** Real tracking and adaptive sampling outputs, rendered masks plus
  verification and readable-leak review, and the backend route that validates
  and serves approved artifacts. P1 owns evaluation of those outputs, not the
  tracking, rendering, export or API implementation.
- **P2:** Display only approved artifacts, showing pending/failed where
  appropriate. No model weights, private footage or raw OCR data go in Git.
