# PrivacyShield P1: plane-order and rectangle-draft continuation (R13)
Status: isolated Windows development, not release. The repository still uses v10; the P3 video module and wire schema are unchanged. No sealed reserve or new independent recorded test was opened.
## Why the handwritten layout failed
In a skewed bilingual example, the right-hand address cue appeared 6 source pixels higher than the left-hand owner title. After ordering the four measured corners and rectifying the physical pane, it was clearly below the title. The same source readers already agreed on the civic and geographic rows. R13 applies this relation to all frames and preserves contrary role controls. No ground-truth source is an input to inference.
## Strict automatic comparison
Same input, native CPU adapter on both sides, same-class one-to-one IoU >=0.50. Per-field precision and recall must both be strictly greater than 90% in every language on eligible independent data. Review-only drafts are never counted as detections.
| OPEN domain | Field | Language | v10 TP/FP/FN | R13 TP/FP/FN |
|---|---|---|---|---|
| phone | PHONE | EN | 0/8/5 (0.0% P, 0.0% R) | 5/0/0 (100.0% P, 100.0% R) |
| phone | PHONE | MS | 1/1/4 (50.0% P, 20.0% R) | 5/0/0 (100.0% P, 100.0% R) |
| phone | PHONE | ZH | 0/0/5 (N/A P, 0.0% R) | 5/0/0 (100.0% P, 100.0% R) |
| phone | PHONE | MIXED | 1/2/4 (33.3% P, 20.0% R) | 5/0/0 (100.0% P, 100.0% R) |
| address | ADDRESS | EN | 0/0/9 (N/A P, 0.0% R) | 9/0/0 (100.0% P, 100.0% R) |
| address | ADDRESS | MS | 8/13/1 (38.1% P, 88.9% R) | 9/0/0 (100.0% P, 100.0% R) |
| address | ADDRESS | ZH | 0/0/9 (N/A P, 0.0% R) | 9/0/0 (100.0% P, 100.0% R) |
| address | ADDRESS | MIXED | 0/0/9 (N/A P, 0.0% R) | 8/0/1 (100.0% P, 88.9% R) |
| regression | ADDRESS | EN | 0/0/3 (N/A P, 0.0% R) | 3/0/0 (100.0% P, 100.0% R) |
| regression | ADDRESS | MS | 3/2/0 (60.0% P, 100.0% R) | 3/0/0 (100.0% P, 100.0% R) |
| regression | ADDRESS | ZH | 0/0/3 (N/A P, 0.0% R) | 3/0/0 (100.0% P, 100.0% R) |
| regression | ADDRESS | MIXED | 0/0/3 (N/A P, 0.0% R) | 3/0/0 (100.0% P, 100.0% R) |
| cross | PHONE | EN | 1/3/4 (25.0% P, 20.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | PHONE | MS | 1/3/4 (25.0% P, 20.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | PHONE | ZH | 2/2/3 (50.0% P, 40.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | PHONE | MIXED | 1/3/4 (25.0% P, 20.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | ADDRESS | EN | 1/0/4 (100.0% P, 20.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | ADDRESS | MS | 2/1/3 (66.7% P, 40.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | ADDRESS | ZH | 0/0/5 (N/A P, 0.0% R) | 4/0/1 (100.0% P, 80.0% R) |
| cross | ADDRESS | MIXED | 1/1/4 (50.0% P, 20.0% R) | 4/0/1 (100.0% P, 80.0% R) |
The two 28-card full-form fields represent the same cross-domain pack, not 56 images. Four original PHONE labels are deliberately retained verbatim in this historical scoring despite excess Johor landline digits. A separate correctly authored format control passed 4/4 in the earlier R6 experiment, without relaxing parsing.
## Protective shape and existing-schema review
Independent source inference recovered usable tilted address outlines in 4/4 exposed cross cases. Compact drafts use current rectangular mask DTOs and cover all required shape pixels, without intersecting the tested source-neighbour evidence. These five existing OPEN misses are diagnostics, not a new test set.
| OPEN domain | Language | Original rectangles | Compact rectangles | Annotated min coverage | Maximum control area |
|---|---|---|---|---|---|
| cross | EN | 5 | 3 | 100.00% | 0.00% |
| cross | MS | 11 | 10 | 100.00% | 0.00% |
| cross | ZH | 3 | 2 | 100.00% | 0.00% |
| cross | MIXED | 14 | 10 | 100.00% | 0.00% |
| core | MIXED | 7 | 4 | 87.72% | 0.00% |
For the primary mixed miss, the source generator was instrumented without modifying its source file. It reproduced the exact published PNG hash. Pixel truth independently accounts for 5,854 nonzero-alpha printed address pixels, including faint edges. The compact draft covers 5,854/5,854; it covers 0 core caption pixels and 0 printed pixels of other fields. The broad axis-aligned annotation includes empty diagonal corners, so its area statistic is not glyph coverage.
Even the mathematically smallest one-box envelope preserving those address pixels would necessarily cover 382 printed caption pixels. R13 keeps the box as review instead of awarding an automatic whole-address match.
## Tests and integration boundary
All old proposal poses and IDs remained available during the native comparisons. Existing backend regression snapshot: 333 passed. The separate draft/ordered-pane checks test source geometry and format, not export or footage acceptance. The input and actual field association chosen by P1 are distinct from truth used only for measurement.
A separate generated mixed clip exercised the live local API. It reached review_required; 16 compact rectangles were saved and reloaded at revision 1 (HTTP 200/200). Existing suggestions were retained and the test job deleted. Render and export still returned HTTP 409. Only the explicitly labelled decoded frame was sampled for the compact draft. This is not continuous tracking, black-pixel export verification, or a browser usability test.
## Reproduce locally
From the same preserved Windows v10 checkout and model caches, put the isolated candidate directory and the paths from the earlier handoff on PYTHONPATH. Run score_native_r13.py core and cross for the automatic comparison; score_source_quads_r13.py and score_rectangle_drafts_compact_r13.py for source geometry; score_core_mixed_exact_ink_compact_r13.py for exact source-ink QA; test_rectangle_draft_studio_compact_r13.py for the local review transaction. Each run uses a fresh receipt filename. Do not rerun completed video batches to regenerate reports.
