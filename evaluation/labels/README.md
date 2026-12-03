# Recorded evaluation labels

Keep consented source clips in `evaluation/private/` outside Git. A label file
records `clip_id`, `session_id`, `partition`, `annotation_version`, `source_permission`,
and frames with `time_ms`, `width`, `height`, and `instances` containing only
`category`, `box`, and `track_id`. Record language and scene conditions per clip.
Two annotators must independently label a subset; reconcile disagreements and
record the adjudicated annotation version before final evaluation. All crops
and repeated takes inherit their original session partition.
