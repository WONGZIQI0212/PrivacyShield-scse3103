# Paired validation frame replay

Export already-oriented frame images at adjudicated label timestamps. Place the PNG/JPEG files and a private JSON image index beside them, for example a list of objects with `clip_id`, integer `time_ms`, and a relative `path`. Do not include OCR text or real PII in these records. Unindexed frames remain misses when evaluated; an indexed but unusable image is an input error.

```powershell
.\.venv311\Scripts\python.exe -m evaluation.experiments.replay_frames --manifest evaluation/private/recorded_split.json --labels evaluation/private/frames.json --images evaluation/private/images.json --engine rapidocr --ablations --output-dir evaluation/private/replay-validation
```

Four private JSON bundles are directly compatible with the frame artifact publisher (pair format-only/rules and ML-only/hybrid). The cache is in-memory, scoped per source frame, and only its hash is written. Explicit OCR failures remain failed scans. A classifier fallback cannot stand in for a measured model result. Do not use replay execution times to compare model latency: OCR is shared. Use the separate OCR benchmark.

With `--ablations` on validation, compare original+spatial against adaptive+spatial for preprocessing, and original+token against original+spatial for spatial grouping. The last pair shares original OCR input. Results are private frame-level metrics, not track or rendered-video results. Keep the configuration hash from validation after choosing the final settings; final replay requires it via `--confirm-final-configuration`. Omit `--ablations` on final test. Never use the final frames for selection or debugging.

Add `--calibration-scores` on the validation command to write private candidate
probabilities for `evaluation.experiments.calibration --scores ... --recorded-manifest ...`.
The target comes from a single same-frame labelled box at IoU >= 0.5, or
NON_SENSITIVE when there is no overlap. Multi-match and partial-only overlaps
are excluded. Missed OCR is not a classifier sample; it remains a miss in the
frame-level detection metrics. No score export is available on the final split.
