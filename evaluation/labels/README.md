# Recorded evaluation labels

Keep consented source clips in `evaluation/private/` outside Git. A label file
records `clip_id`, `session_id`, `partition`, `annotation_version`, `source_permission`,
and frames with `time_ms`, `width`, `height`, and `instances` containing only
`category`, `box`, and `track_id`. Record language and scene conditions per clip.
Two annotators must independently label a subset; reconcile disagreements and
record the adjudicated annotation version before final evaluation. All crops
and repeated takes inherit their original session partition.

Start with `recordings.template.json` and keep the filled file under
`evaluation/private/`. Before any model or OCR selection, freeze its session
split with:

```powershell
.\.venv311\Scripts\python -m evaluation.labels.freeze evaluation/private/recordings.json evaluation/private/recorded_split.json
```

The command refuses to overwrite a different frozen split. Then use
`frames.template.json` as the shape for adjudicated source-pixel annotations.
Include explicit negative frames with `instances: []`; every labelled frame,
including unscanned ones, remains in the recall denominator. Both templates
are fictitious format examples, not measured dataset entries.

P3/P1 then export one private JSON prediction bundle per method, shaped as
`{method, partition, ocr_cache_sha256, frozen_configuration_hash, scans}`.
Each scan has `clip_id`, `time_ms`, `status`, measured `processing_ms`, and
sanitized `detections` containing `category` and source-pixel `box`. Optional
measured `peak_memory_mb` belongs on the bundle. The format-only/rules pair
and the ML-only/hybrid pair must each use the **same cached OCR output hash**
and complete frozen configuration hash. A missing scan row is unscanned, not
an empty successful inference. No raw OCR text belongs in a prediction bundle.

After adjudicated labels and bundles exist, publish one immutable frame-metric
artifact with:

```powershell
.\.venv311\Scripts\python -m evaluation.experiments.publish_frame_artifact --recorded-manifest evaluation/private/recorded_split.json --labels evaluation/private/frames.json --synthetic-manifest evaluation/private/manifest.json --bundle evaluation/private/format_only.json --bundle evaluation/private/rules.json --output-dir evaluation/artifacts
```

This command does not invent missing timing or memory measurements; they stay
absent with limitations. It also does not replace OCR engine, tracking,
verification or human-readable leak evaluation.
