# Dual CPU OCR validation benchmark

Use adjudicated, already oriented frames from **recorded validation only**, not
the final held-out test. The canonical frozen recording manifest is required;
clip ID, timestamp, dimensions and duplicate frame identity are checked before
any measured OCR runs. Store the manifest and extracted images under the
ignored evaluation/private directory, with image paths relative to the manifest.
Do not include real personal details. Annotate all expected OCR segments and
sensitive-value boxes; use explicit empty lists for genuinely empty labels.
Choose a consistent token granularity; individual engine box strategies differ.

Minimal manifest shape (invented coordinates for illustration):

    {"partition":"recorded_validation","frames":[{"image":"sample.png","clip_id":"staged_validation_clip","time_ms":0,
    "ocr_labels":[{"text":"Tel: 012-345 6789","box":{"x":20,"y":30,"width":160,"height":26}}],
    "instances":[{"category":"PHONE","box":{"x":20,"y":30,"width":160,"height":26}}]}]}

Use synthetic_smoke as the partition for generated fixtures. It cannot select
a default OCR engine. Run this PowerShell command (keep output private until
reviewed):

    .\.venv311\Scripts\python.exe -m evaluation.experiments.ocr_benchmark --manifest evaluation/private/ocr-validation.json --recorded-manifest evaluation/private/recorded-split.json --models models --output evaluation/private/ocr-validation-run1.json

Each engine is warmed once and read three times per frame by default. Accuracy
counts only one read per frame. Recognition compares normalized text on
one-to-one IoU-matched regions; missed segments count as deleted characters.
The report contains no raw text or input filenames. If labelled sensitive
instances exist, the same downstream rules score each engine's detections.
The recommendation prioritizes reaching the rules recall target (85% by
default), then lower warm p95, then model bytes. A recommendation below the
target is explicitly marked as such. The shared-process peak is not attributed
to either engine. For per-engine peak RSS, add --isolated-memory to the command.
This runs each engine separately in a fresh Python subprocess, with the same
frames and warm-read count, after the paired measurement.
The per-engine peak_memory_mb value is in MiB and includes the interpreter and
decoded frames; it is null if not requested or if the OS cannot report RSS. A
failed worker aborts publication instead of substituting the shared value.

The report exposes the canonical recorded split hash (null for synthetic) and a
configuration SHA-256 covering protocol settings and model manifest fingerprints.
It does not set or alter the application's configured OCR engine.
