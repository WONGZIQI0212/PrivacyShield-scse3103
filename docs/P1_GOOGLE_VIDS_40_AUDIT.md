# P1 audit of 40 Google Vids-generated clips

## Scope and evidence boundary

- The local fixture folder contained 40 fictional MP4s with IDs `02–12` and `15–43`. IDs `13` and `14` were absent.
- Phone labels were the literal placeholder `XXX`. They are not numeric phone positives, so PHONE precision and recall are not measurable on this set.
- Runtime tags were `my_v7 / features_v1 / fusion_v10 / lr_my_v1`; recorded source Git SHA was `f1f49098fa438f45437fd012a06973025593a5ba`.
- Existing `run-004` records for IDs `02–12,15` retain the legacy timeline-based scoring. Corrected `run-010` records for IDs `16–43` use direct per-sampled-frame detections. Do not pool the two strata as a single comparable accuracy result.
- Scoring unit is an OCR-observed address candidate region per sampled source frame. Matching is one-to-one, same class, IoU ≥0.50. This is conditional on OCR observation, not exhaustive frame annotation. The label files do not provide frame-accurate appearance intervals.
- Per-video figures are below. All 40 have rendered previews. Each preview decoded 302/302 frames. Across the corrected 28-video rerun, there were no frame-count mismatches and maximum observed PTS drift was about 0.333 ms.
- All 40 P3 verification records ended at `needs_review`; no export was downloaded. Scripted review decisions, where recorded, are integration fixtures and do not count as human review.
- Non-target overlap is a geometric warning count of OCR-observed negative boxes intersected by masks. It is not a pixel-level false-redaction rate. Full-frame hand-annotated sensitive-frame leakage was unavailable.

## Legacy V8 subset from run-004

| Clip | Sampled frames | OCR address regions | TP | FP | FN | Precision | Recall | Non-target overlaps / observed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 02 | 31 | 18 | 6 | 0 | 12 | 100% | 33.3% | 32/42 |
| 03 | 31 | 41 | 14 | 0 | 27 | 100% | 34.1% | 56/72 |
| 04 | 31 | 31 | 0 | 0 | 31 | N/A | 0% | 30/36 |
| 05 | 31 | 28 | 4 | 0 | 24 | 100% | 14.3% | 24/29 |
| 06 | 31 | 14 | 3 | 0 | 11 | 100% | 21.4% | 17/19 |
| 07 | 31 | 1 | 0 | 0 | 1 | N/A | 0% | 21/22 |
| 08 | 31 | 26 | 3 | 1 | 23 | 75.0% | 11.5% | 34/35 |
| 09 | 31 | 36 | 0 | 0 | 36 | N/A | 0% | 25/26 |
| 10 | 31 | 10 | 0 | 0 | 10 | N/A | 0% | 9/9 |
| 11 | 31 | 41 | 9 | 1 | 32 | 90.0% | 22.0% | 36/42 |
| 12 | 31 | 9 | 1 | 0 | 8 | 100% | 11.1% | 12/12 |
| 15 | 31 | 41 | 17 | 0 | 24 | 100% | 41.5% | 51/67 |
| **Total** | **372** | **296** | **57** | **2** | **239** | **96.6%** | **19.3%** | **347/411** |

F1 is 32.1% for this stratum. Its saved scorer used timeline detections, so its values are kept separate from the corrected direct-scan stratum below.

## Corrected direct-scan subset from run-010

| Clip | Sampled frames | OCR address regions | TP | FP | FN | Precision | Recall | Non-target overlaps / observed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 | 31 | 26 | 12 | 1 | 14 | 92.3% | 46.2% | 9/14 |
| 17 | 31 | 6 | 0 | 0 | 6 | N/A | 0% | 1/3 |
| 18 | 31 | 10 | 0 | 0 | 10 | N/A | 0% | 4/4 |
| 19 | 31 | 0 | 0 | 0 | 0 | N/A | N/A | 0/0 |
| 20 | 31 | 26 | 4 | 0 | 22 | 100% | 15.4% | 5/10 |
| 21 | 31 | 22 | 4 | 0 | 18 | 100% | 18.2% | 1/3 |
| 22 | 31 | 29 | 8 | 0 | 21 | 100% | 27.6% | 4/10 |
| 23 | 31 | 18 | 1 | 1 | 17 | 50.0% | 5.6% | 3/14 |
| 24 | 31 | 27 | 5 | 0 | 22 | 100% | 18.5% | 4/18 |
| 25 | 31 | 21 | 0 | 0 | 21 | N/A | 0% | 5/6 |
| 26 | 31 | 23 | 2 | 0 | 21 | 100% | 8.7% | 7/14 |
| 27 | 31 | 21 | 5 | 0 | 16 | 100% | 23.8% | 5/10 |
| 28 | 31 | 23 | 4 | 0 | 19 | 100% | 17.4% | 8/10 |
| 29 | 31 | 18 | 5 | 0 | 13 | 100% | 27.8% | 5/16 |
| 30 | 31 | 34 | 8 | 1 | 26 | 88.9% | 23.5% | 4/12 |
| 31 | 31 | 30 | 10 | 2 | 20 | 83.3% | 33.3% | 2/13 |
| 32 | 31 | 20 | 0 | 0 | 20 | N/A | 0% | 4/5 |
| 33 | 31 | 9 | 0 | 1 | 9 | 0% | 0% | 2/2 |
| 34 | 31 | 6 | 1 | 0 | 5 | 100% | 16.7% | 4/4 |
| 35 | 31 | 8 | 1 | 0 | 7 | 100% | 12.5% | 7/12 |
| 36 | 31 | 35 | 15 | 0 | 20 | 100% | 42.9% | 7/23 |
| 37 | 31 | 18 | 2 | 0 | 16 | 100% | 11.1% | 5/5 |
| 38 | 31 | 14 | 0 | 1 | 14 | 0% | 0% | 10/13 |
| 39 | 31 | 25 | 7 | 0 | 18 | 100% | 28.0% | 2/10 |
| 40 | 31 | 12 | 4 | 0 | 8 | 100% | 33.3% | 3/4 |
| 41 | 31 | 17 | 5 | 1 | 12 | 83.3% | 29.4% | 5/12 |
| 42 | 31 | 54 | 22 | 0 | 32 | 100% | 40.7% | 0/17 |
| 43 | 31 | 44 | 10 | 0 | 34 | 100% | 22.7% | 7/16 |
| **Total** | **868** | **596** | **135** | **8** | **461** | **94.4%** | **22.7%** | **123/280** |

F1 is 36.5% for this stratum. Saved evidence was re-scored offline for all 28 clips and reproduced every saved TP/FP/FN match.

## Processing and unresolved acceptance

- Corrected 28-video processing time: median 339.95 s, P95 445.7 s, maximum 465.2 s, total 9,341.5 s. These are offline CPU video-job durations, not real-time throughput.
- Existing four-frame CPU profile: approximately 965 MB peak working set and 1.71 GB private bytes. Run-010 did not measure per-video memory.
- The low OCR-conditioned recall and incomplete frame-time ground truth mean this audit does not establish full temporal privacy coverage. `needs_review` is preserved and no export is claimed.
- Formal blind acceptance and physical recorded-video acceptance remain pending. The local raw OCR, media, evidence sidecars and rendered previews are intentionally excluded from Git under `evaluation/private/`.
- Local evidence receipts are under `evaluation/private/p1-40-audit-merged-4bc/run-004/` and `run-010/`. The private run-010 offline scorer is `evaluation/private/p1-40-audit-merged-4bc/rescore_saved.py`.
