# Integration, evaluation, testing and final release

**Design checkpoint, 13 December 2026.** The [P3 handoff](docs/P3_HANDOFF.md) maps implemented routes to tests. See [observed results](docs/CHECKS.md) and [commit evidence](docs/CONTRIBUTIONS.md). The staged upload and review checks cover part of the matrix. Full release acceptance remains open.

This plan binds every Mandatory Requirement to an owner, implementation, interface, test and measurable acceptance result. Fixtures and mocks unblock independent work; only tests with real engines, actual exported video and real dashboard data satisfy the one PrivacyShield Final Release gate. Checkpoints below order engineering work and never define reduced product versions.

## Common foundation and dependency-aware sequence

| Checkpoint | Deliverables and parallel work | Technical checkpoint |
| --- | --- | --- |
| C0 — shared foundation | P3 creates skeleton, Windows scripts, v3 Pydantic/OpenAPI, development fixtures and session handling. P1 validates the Python adapter; P2 validates the TS/API consumer. | Schemas/fixtures round-trip; clean install starts the development server. No production claim yet. |
| C1 — independent slices | P1 builds dual OCR/rules, then feature extraction/model. P2 builds upload/camera/editor against fixtures. P3 builds ingest, worker, fixed scan and states against fake AI. | Unit/contract tests pass; interfaces align. Early completion does not complete any member's assignment. |
| C2 — first real integration | P3 injects P1 `scan_frame`; P2 switches to real API. P3 adds tracking/render; P2 review/edits; P1 runs baseline. | One staged upload → actual detection → mask edit → actual rendered file; desktop/phone camera scan states; real baseline artifact. More work remains. |
| C3 — full capability integration | P1 completes RapidOCR, preprocessing, data, ML, hybrid and evaluation. P3 completes adaptive scan, memory, verification/report/artifact API. P2 completes PWA, recording, advanced studio and dashboard. | All R01–R27 interfaces operate together; no mock or simulated inference in final paths. |
| C4 — stabilization | Freeze selected configuration, run final held-out clips, human leakage inspection, device/browser matrix, cleanup/security/performance/regression tests and clean Windows setup. | The single final gate below passes or unmet requirements are recorded honestly. |

Start C0 on **2 Dec 2026**. Course dates are **21 Dec 2026** for design and **21 Jan 2027** for the prototype/demo; the human team manages submissions. Aim to integrate core paths early and finish all capabilities before stabilization. This is a risk-bearing schedule on CPU-only laptops: benchmark OCR first, keep clips bounded and surface blockers promptly. No date lowers the final completion standard.

## Ownership and technical conflict resolution

P3 owns shared contract generation and backend integration; P1 owns AI/evaluation logic/results; P2 owns camera/studio/dashboard UI. Coordinate changed wire/Python interfaces with affected owners, update schema and tests, and keep independent work moving with the last compatible fixture. Each owner may choose ordinary internal algorithms and refactor within its module. The human team manages Git, Jira and academic administration; coding agents do not automatically commit, push, merge or change remote branches.

## Requirement traceability matrix

The test ID names a required automated test family plus a real integration check. Keep actual command/output, model/data version and measurement with technical results; there is no per-feature screenshot or administrative package requirement. Implementation locations are the ownership boundary; contract details are in `CONTRACTS.md`.

| R-ID / status | Module / owner | Technology / location | Interface | Required test | Measurable acceptance and technical result |
| --- | --- | --- | --- | --- | --- |
| R01 Mandatory | M1 / P2 | getUserMedia, Canvas; `frontend/src/features/camera` | live WS | T01 permission/switch/sequence/phone | Actual desktop and phone warning box, category and latency; denial fallback; browser/device recording. |
| R02 Mandatory | M1 / P2 | manifest/service worker; `frontend/public` | health/session | T02 install/cache/offline | Installed phone shell connects to laptop; no sensitive API/media cache; cache inspection. |
| R03 Mandatory | M1 / P2 | MediaRecorder; camera feature | `POST /jobs` events | T03 record/stop/upload/no-alert/error | Real desktop/phone recording analyzed in full; event offsets within one sample interval; resulting job IDs/video evidence. |
| R04 Mandatory | M2 / P1 | EasyOCR CPU; `backend/app/ai/ocr/easy.py` | `OCREngine.read` | T04 box/empty/model failure/real smoke | Source-coordinate tokens and actual OCR on staged phone/address frame; weights/version/latency log. |
| R05 Mandatory | M2 / P1 | RapidOCR ONNX CPU; `ocr/rapid.py` | same adapter | T05 engine parity/benchmark | Both engines run; measured accuracy, p50/p95 latency, memory; justified default artifact. |
| R06 Mandatory | M2 / P1 | OpenCV; `ai/preprocess.py` | `prepare_frame` | T06 transform/ROI/ablation | Box round-trip ≤2 px; selected config backed by held-out ablation, no unsupported accuracy claim. |
| R07 Mandatory | M2 / P1 | JSON rules; `ai/rules` | `classify(rules)` | T07 MY positive/negative/conflict | Phone/address candidates plus correct hard negatives/uncertain with evidence; rule provenance. |
| R08 Mandatory | M2 / P1 | geometry/context; `ai/spatial.py` | `group_tokens` | T08 label/value/multiline/columns | Correct value boxes and address grouping; spatial ablation artifact. |
| R09 Mandatory | M2/M6 / P1 | generator/split; `evaluation/data` | dataset manifest, `CandidateObservation` | T09 deterministic/family/session leakage | Thousands of fictitious examples, same-seed hash, five disjoint partitions, feature parity and data sheet. |
| R10 Mandatory | M2 / P1 | sklearn TF-IDF/LR; `ai/ml` | model loader, shared feature extractor | T10 training/inference parity/reload/corrupt | Real three-class model, grouped CV, calibration and hyperparameter selection; identical training/inference columns and correct missing-value handling. |
| R11 Mandatory | M2 / P1 | fusion; `ai/fusion.py` | `scan_frame(hybrid)`/`ScanResult` | T11 decision/status/uncertainty branches | Every decision and completed-empty/low-quality/skipped/failed/fallback branch tested; real hybrid video output and versioned ablation. |
| R12 Mandatory | M3 / P3 | FFprobe/FFmpeg; `video/ingest.py` | `POST /jobs` | T12 valid/corrupt/limits/rotation | Valid MP4/WebM queued; invalid media rejected before work; no orphan file. |
| R13 Mandatory | M3 / P3 | bounded worker; `video/analyze.py` | job poll/cancel | T13 full scan/progress/cancel | Whole clip scanned at fixed cadence, real progress and cancellation, CPU timing record. |
| R14 Mandatory | M3 / P3 | frame difference/histogram; `video/sampling.py` | sampling policy | T14 cut/motion/slow/brief | Fixed vs adaptive call count, recall/leakage, runtime; max-gap violations explicitly flagged. |
| R15 Mandatory | M3 / P3 | IoU/LK flow; `video/tracking.py` | `Track`/`Mask` | T15 motion/uncertain/intermediate frame | Stable track ID and actual mask path on sampled/unsampled frames, including null-category uncertain candidates. |
| R16 Mandatory | M3 / P3 | flow/text association; tracking module | `ReviewInterval`, private hints | T16 occlusion/loss/reappear/privacy | Gap surfaced, conservative bound, re-detection/reassociation; raw association text absent from persistence/logs. |
| R17 Mandatory | M4 / P2 | React/Konva; studio feature | review API | T17 accept/edit/add/dismiss/uncertain/reload | Human edits persist; uncertain mask can keep null category; all mandatory intervals resolved before render; Playwright + real API. |
| R18 Mandatory | M4 / P2 | Konva timeline; studio feature | mask/keyframes | T18 coordinate/style/keyframe | Pixel round-trip ≤2 px, all three styles and time/keyframe edits visible in actual render. |
| R19 Mandatory | M5 / P3 | OpenCV/FFmpeg; `video/render.py` | render/export | T19 actual output/duration/audio | Decodable irreversible masks on all relevant output frames; duration/audio policy proven. |
| R20 Mandatory | M5 / P3 | OCR+coverage; `video/verify.py` | verify/resolve/confirm | T20 residual/uncertain/gap/recheck/failure | Deliberate leak and uncertainty flagged; correction reverified; no failed/unreviewed final export. |
| R21 Mandatory | M5 / P3 | report builder; `video/report.py` | `GET /report` | T21 count/schema/PII scan | Real report matches job counts, versions, times and limitations; no raw PII. |
| R22 Mandatory | M5 / P3 | SQLite/session/files; `storage` | all media/job routes | T22 wrong session/traversal/cleanup | Wrong-session denied; cancel/expiry/restart cleanup; sanitized log audit. |
| R23 Mandatory | M6 / P1 | sklearn metrics; `evaluation/experiments` | baseline artifact | T23 identical OCR/frozen test | Actual format-only vs context results on final held-out clips, skipped/uncertain FN policy, denominators and target comparison. |
| R24 Mandatory | M6 / P1 | experiment runner; evaluation tree | artifact JSON | T24 full matrix/reproducibility/no leakage | Real required experiments, hyperparameter/CV/calibration/OCR/track/sampling/verification/CPU results; no final-test tuning. |
| R25 Mandatory | M6 UI / P2 | React dashboard; `features/lab` | evaluation GET | T25 real/pending/null metrics | Dashboard shows actual P1 versions/scores and honest pending/N/A states; no hardcoded charts. |
| R26 Mandatory | M1 API / P3 | FastAPI WS; `api/live.py` | live WS + `ScanMetadata` | T26 bad frame/status/busy/disconnect | Bounded in-memory frames, real P1 detections and distinct empty/low-quality/skipped/failed/fallback states. |
| R27 Mandatory | M6 API / P3 | Pydantic/hash; `api/evaluation.py` | evaluation GET | T27 real/corrupt/missing artifact | Validated immutable P1 artifact reaches P2 unchanged; bad/missing rejected. |

For each T-ID, add unit fixtures, error/fallback cases, provider/consumer contract tests, integration coverage and an end-to-end case where applicable. Keep actual test commands/results. The owner cannot mark a row done based on fake OCR or a mocked network alone. R90/R91 remain optional and do not block the final gate.

## Data, labels and metric protocol

Use team-recorded, consented clips with fictitious Malaysian phone/address text. Planning target: roughly 60–90 short clips, adjusted only with an explicit coverage/limitations note. Cover parcel labels, documents, campus scenes, English/Malay labels, order IDs, prices, dates, public street/venue names, small text, low light, motion, brief appearance, occlusion, rotation, empty scenes and different cameras. Record source permission/licence, clip ID, session ID, language cue, conditions, dimensions, duration and annotation version. Two annotators label a subset and reconcile differences. Raw clips stay private and out of Git; permitted staged fixtures may be shared.

Freeze splits **before** model selection. Synthetic examples have disjoint training, validation and synthetic test partitions grouped by template family. Recorded clips have disjoint validation and **final held-out recorded test** partitions grouped by original recording session; all crops, enhancements and repeated takes stay with their session. Synthetic training fits the model; synthetic/recorded validation selects OCR engine, preprocessing, features, hyperparameters, calibration, confidence thresholds and hybrid rules. Synthetic test reports text-domain generalization once. Freeze the complete configuration and hash before running the final recorded test; do not tune again from final results. P1 labels phone/address boxes, time intervals, explicit negatives and track identity.

At each annotated frame, match predicted and ground-truth sensitive instances one-to-one by same **confirmed** category and IoU ≥0.5; extra duplicates are FP. Report separate track-level results. A sensitive ground-truth instance with empty OCR, skipped/incomplete/failed scan, or only an `UNCERTAIN` prediction is an FN for automatic category recall. Report uncertain candidates and human-review coverage separately, never as automatic TP. Keep all annotated sensitive instances/frames in recall denominators even if no scan ran. Define `precision=TP/(TP+FP)`, `recall=TP/(TP+FN)`, `F1=2PR/(P+R)`; zero denominator is N/A, not fabricated zero. Record the number of scan failures and unscanned intervals with the scores.

Experiments compare format-only vs context rules on identical cached OCR; ML-only vs hybrid; EasyOCR vs RapidOCR; preprocessing/spatial ablation; with/without tracking; fixed/adaptive sampling; verification cases; robustness by English/Malay, OCR noise, size/light/motion/occlusion; CPU p50/p95 latency and peak RSS; confidence calibration and hyperparameter/CV selection. Each `EvaluationArtifact` identifies its evaluated partition and frozen configuration. For rendered privacy, humans inspect every labelled sensitive interval in final held-out clips for readable leaks, including frames OCR misses. Report sensitive-frame leakage numerator/denominator and mask coverage separately. A post-render OCR pass alone cannot prove protection.

The proposal's ≥80% precision and ≥85% recall remain **targets**. Publish observed values, denominators, confidence intervals if feasible, false positives/negatives and at least five sanitized failure analyses even when targets are missed. Record CPU/RAM/OS, OCR/model/rule versions, codec, resolution, scan settings, seeds, split manifest/hash, experiment date and offline status. P1 generates immutable artifacts; P3 verifies schema/hash; P2 displays them.

## Required scenario inventory

Automated tests and staged real-system results must collectively cover: Malaysian mobile/+60/landline; multiline personal address; English/Malay cue; order/invoice/reference, RM price/date, public street/venue negatives; small/moving/low-light/OCR-noisy/brief text; temporary occlusion, tracking loss and scene cut; `UNCERTAIN` with/without proposed category through mask/tracking/verification; successful empty vs low-quality/skipped/failed/fallback scan; training/inference feature parity and missing values; manual mask correction, keyframes and all styles; invalid/truncated media; corrupt ML artifact; camera permission denial; actual desktop and phone camera; network disconnect/reconnect; MediaRecorder recording/upload with and without risk events; actual protected video and audio preservation policy; residual detection and re-verification; cross-session isolation, path traversal and temporary-file cleanup; real evaluation artifact API/dashboard. Unit fixtures isolate logic, while final acceptance uses actual recorded media and actual browser/device runs.

## Non-functional requirement checks

| ID | Owner | Technical test and acceptance |
| --- | --- | --- |
| N01 | Member P3 | Run both OCR engines and full workflow on the actual CPU laptop after model caching with network unavailable; record CPU/RAM/wall time and external-call audit. |
| N02 | Member P3 | Load/busy/cancel tests prove bounded worker, upload/decode/frame/live queues and honest throttling rather than unbounded memory or false empty results. |
| N03 | Member P3 | Session/Origin, cross-session media access, path traversal and invalid-state tests reject unauthorized or unsafe requests. |
| N04 | Members P1/P3 | Scan serialized jobs/logs/reports for staged raw values; verify consented fictitious data and cancel/expiry deletion. |
| N05 | Member P1 | Dataset/rule/model manifest and licence check; metrics broken down by English/Malay and relevant conditions with denominators. |
| N06 | Member P2 | Keyboard, touch, text-status, desktop/phone layout and limitation-notice browser tests. |
| N07 | Member P3 | Clean Windows setup from pinned manifests, both model caches, FFmpeg check and all automated test commands. |
| N08 | Members P1/P2/P3 | Compare UI/report claims with measured artifacts, failed/uncertain scan states and verification outcome; no fabricated safety or accuracy claim. |

## PrivacyShield Final Release — single acceptance gate

The application is complete only when **all R01–R27 and N01–N08** are implemented and their applicable tests pass, or any unmet non-functional criterion is explicitly reported as unmet rather than passed. All six modules and all three members' deliverables must be integrated. Both OCR engines run on CPU and are benchmarked; the trained three-class model and hybrid engine load and infer on real frames; the actual evaluation artifacts include frozen final recorded-test results. The PWA, desktop/phone cameras, MediaRecorder capture-to-publish, studio/keyframes/styles, adaptive scanning, temporal memory, real video rendering, post-render verification, correction/recheck, Privacy Safety Report and evaluation dashboard work against actual backend behavior.

Execute relevant unit, model, API, contract, integration, security, performance, regression and browser end-to-end tests; retain actual commands and results. Demonstrate upload/record → scan → conservative uncertainty handling → track → edit/review → render → verify → correct/reverify → confirm → export on a clean CPU setup. Inspect final media and preservation of supported source audio. No mandatory feature may be replaced by a placeholder, mock production data, simulated inference, unimplemented interface or fabricated metric. A failed or blocked requirement remains incomplete; document the actual blocker and measured limitation.

R90 ESP32 alerts and R91 automatic live camera masking are optional investigations only. They do not affect this gate. The human team separately manages academic submissions and administration.
