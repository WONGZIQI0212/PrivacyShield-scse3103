# P1 Windows paired development
The active Windows checkout remains v10 (base 9b9fcf0); this candidate is detached. Matched real CPU inference on already-open synthetic cards only. Same-class one-to-one IoU >= 0.50. Review proposals or manual edits do not earn automatic credit. Separate field and language gates require strictly >90% precision and recall. No independent recorded gate was run or passed.

| OPEN set | Field | Language | Scenes | v10: TP/FP/FN (P,R,F1) | r7 candidate | Gate on OPEN only |
|---|---|---|---|---|---|---|
| phone | PHONE | English | 7 | 0/8/5 (0.0% P, 0.0% R, 0.0% F1) | 5/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| phone | PHONE | Malay | 7 | 1/1/4 (50.0% P, 20.0% R, 28.6% F1) | 5/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| phone | PHONE | Chinese | 7 | 0/0/5 (N/A P, 0.0% R, 0.0% F1) | 5/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| phone | PHONE | Chinese-English mixed | 7 | 1/2/4 (33.3% P, 20.0% R, 25.0% F1) | 5/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| address | ADDRESS | English | 9 | 0/0/9 (N/A P, 0.0% R, 0.0% F1) | 9/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| address | ADDRESS | Malay | 9 | 8/13/1 (38.1% P, 88.9% R, 53.3% F1) | 9/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| address | ADDRESS | Chinese | 9 | 0/0/9 (N/A P, 0.0% R, 0.0% F1) | 9/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| address | ADDRESS | Chinese-English mixed | 9 | 0/0/9 (N/A P, 0.0% R, 0.0% F1) | 8/0/1 (100.0% P, 88.9% R, 94.1% F1) | FAIL |
| regression | ADDRESS | English | 5 | 0/0/3 (N/A P, 0.0% R, 0.0% F1) | 3/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| regression | ADDRESS | Malay | 5 | 3/2/0 (60.0% P, 100.0% R, 75.0% F1) | 3/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| regression | ADDRESS | Chinese | 5 | 0/0/3 (N/A P, 0.0% R, 0.0% F1) | 3/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| regression | ADDRESS | Chinese-English mixed | 5 | 0/0/3 (N/A P, 0.0% R, 0.0% F1) | 3/0/0 (100.0% P, 100.0% R, 100.0% F1) | PASS |
| fully_annotated_cross_open | PHONE | English | 7 | 1/3/4 (25.0% P, 20.0% R, 22.2% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | PHONE | Malay | 7 | 1/3/4 (25.0% P, 20.0% R, 22.2% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | PHONE | Chinese | 7 | 2/2/3 (50.0% P, 40.0% R, 44.4% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | PHONE | Chinese-English mixed | 7 | 1/3/4 (25.0% P, 20.0% R, 22.2% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | ADDRESS | English | 7 | 1/0/4 (100.0% P, 20.0% R, 33.3% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | ADDRESS | Malay | 7 | 2/1/3 (66.7% P, 40.0% R, 50.0% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | ADDRESS | Chinese | 7 | 0/0/5 (N/A P, 0.0% R, 0.0% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |
| fully_annotated_cross_open | ADDRESS | Chinese-English mixed | 7 | 1/1/4 (50.0% P, 20.0% R, 28.6% F1) | 4/0/1 (100.0% P, 80.0% R, 88.9% F1) | FAIL |

The no-postcode regression (20 scenes) is separate. The 28-card cross pack annotates both categories. The single-field packs do not establish accuracy for the other class.
The r7 administrative lane no longer demotes independently confirmed private phone fields solely because the surrounding measured pane has a nearby administrative label. A directly bound and independently read opposing caption can still request review.

## Why the remaining OPEN misses were preserved
The original full-form fixture printed four Johor fixed-line patterns with eight subscriber digits. Both OCR readers agreed on the digits. The original TP/FP/FN rows are unchanged, not filtered or relabeled; the regional numbering rule was not relaxed. A separate r6 counterfactual has 4/4 valid-format hits; 4/4 excess-digit fields went to review with 0 hard false positives. The four same-format administrative controls produced 0 hard positives. Numbering reference: ITU Operational Bulletin No. 710, Fixed Services (Johor), https://www.itu.int/dms_pub/itu-t/opb/sp/T-SP-OB.710-2000-PDF-E.pdf#page=13.
On the four rotated full-form address misses, the single axis-aligned proposal overlapped 88.7% to 99.9% of the annotated caption area. Separate axis-aligned line boxes did not remove it. Oriented source-line quadrilaterals covered the full annotated line areas and touched no caption area in 4/4 offline geometry probes. A viable next step is an agreed shape DTO and verified renderer. This branch keeps review and does not claim polygon exports. The detached r6 candidate unit suite passed 20 tests; the existing backend suite passed 333. In a separate source-only experimental inference path (no annotation input), 3/4 recovered clean complete polygons; the unresolved mixed-language specimen remained reviewable. These proofs are not represented in the production mask DTO.
The original 21 synthetic card generators were replayed without changed text, font, placement or order. 20/21 kept the v10 category sequence, including the two-number case, original negative controls and the seven named first-priority cases. The legacy multiline Malay address changed from ADDRESS to UNCERTAIN, with the original protective bounds preserved. This category-only regression is one more reason not to promote the candidate; it does not replace box or recorded evaluation.

## Protective geometry
The runner verifies that existing box IDs, original source bounds, times and review state are preserved. Narrowing requires actual original-ink evidence; conflicts remain reviewable. Own-caption intrusion is tracked separately from neighboring fields.
- phone/PHONE: at least 95% area of each reference line, or the whole-value envelope when supplied that way for 18/20 v10 and 20/20 candidate including review; 18/20 candidate typed. These are proposal areas only.
- address/ADDRESS: at least 95% area of each reference line, or the whole-value envelope when supplied that way for 24/36 v10 and 36/36 candidate including review; 35/36 candidate typed. These are proposal areas only.
- regression/ADDRESS: at least 95% area of each reference line, or the whole-value envelope when supplied that way for 9/12 v10 and 12/12 candidate including review; 11/12 candidate typed. These are proposal areas only.
- fully_annotated_cross_open/PHONE: at least 95% area of each reference line, or the whole-value envelope when supplied that way for 15/20 v10 and 20/20 candidate including review; 16/20 candidate typed. These are proposal areas only.
- fully_annotated_cross_open/ADDRESS: at least 95% area of each reference line, or the whole-value envelope when supplied that way for 5/20 v10 and 18/20 candidate including review; 12/20 candidate typed. These are proposal areas only.

## CPU and regressions
Windows 11 laptop, Intel i5-1240P class CPU (12 cores / 16 logical threads), about 16 GB RAM; Python 3.11; local RapidOCR and complementary PP-OCRv6; ONNX intra 2/inter 1. Background jobs overlapped; these are not exclusive throughput, cold start, or real-time measurements.
Core v10 wall: p50 3.56s; p95 7.60s (84 scenes).
Core additional wall: p50 2.19s; p95 4.60s (84 scenes).
Cross v10 wall: p50 2.80s; p95 6.50s (28 scenes).
Cross additional wall: p50 3.46s; p95 6.74s (28 scenes).
Existing backend regression: 333 passed, 0 failed/skipped and one dependency deprecation warning. This is not the detached candidate's acceptance count. One concurrent Windows process snapshot observed high-water working sets of 1,326 MiB for core OCR, 1,014 MiB for cross-field OCR and 798 MiB for the Studio retry. These are partial-run peaks, not isolated peak profiles. Real-validation benchmarking was not measured.

## Reproduce
Load the pinned Windows local dependencies and open development assets using the preserved handoff environment. Prepend the new isolated candidate directory to PYTHONPATH. Run score_native_r7.py core and score_native_r7.py cross with the same Python 3.11 environment. Use new output names for reruns. Compare against the exact same rasters and annotations.
Run: .venv311/Scripts/python.exe -B -m pytest backend/tests -q -rs -p no:cacheprovider.
