# PrivacyShield requirements baseline

## Purpose, authority and completion policy

PrivacyShield assists students, campus organisations and content creators whose recordings may reveal **Malaysian phone numbers or personal addresses** on parcels, documents or background objects. People whose details are filmed are affected stakeholders. The user remains accountable for reviewing before publication. The submitted proposal (pp. 3–8) defines upload, contextual OCR, tracking, editable masking/export, live alerts, a format-only baseline, local data and the ≥80% precision/≥85% recall **evaluation targets**. The SCSE3103 instruction requires a working cognitive prototype, data/knowledge provenance, architecture, baselines, evaluation, privacy, fairness, explainability, human oversight and reproducibility. The human team handles academic approvals and submissions separately.

**Mandatory Requirements:** every R01–R27 and N01–N08 row. There is one complete PrivacyShield application and one final release gate. R90 and R91 are the only optional extensions. **P1/P2/P3 identify team members only**, never requirement priorities. Runtime fallback is a safety feature, not permission to omit required implementation.

## Requirement registry

The rows below assign every required feature. Each ID has implementation detail in the named member file, wire/Python contract in `CONTRACTS.md`, and a test row in `INTEGRATION_EVALUATION_TESTING.md`. For each ID, the owner must deliver validated inputs, documented algorithm/config defaults, actual output, error/fallback handling, CPU/privacy behavior, relevant automated and end-to-end tests, and measured technical results. The shared Definition of Done applies to **every subfeature**.

| ID | Module | Status | Owner | Feature and purpose | Design relationship | Primary location and interface |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | M1 | Mandatory | Member P2 | Desktop/mobile sampled camera warnings and boxes to catch exposure during capture | Proposal live-alert mode | `frontend/src/features/camera/`; `WS /api/v1/live` |
| R02 | M1 | Mandatory | Member P2 | Installable phone PWA shell and secure local connectivity | Expanded design | `frontend/public/manifest.webmanifest`, service worker; `GET /api/v1/health` |
| R03 | M1 | Mandatory | Member P2 | MediaRecorder capture-to-publish with risk timestamps | Connects proposal's two modes | camera feature; `POST /api/v1/jobs` |
| R04 | M2 | Mandatory | Member P1 | EasyOCR CPU perception with original-frame boxes | Proposal OCR | `backend/app/ai/ocr/`; `OCREngine.read` |
| R05 | M2 | Mandatory | Member P1 | RapidOCR/ONNX CPU implementation and measured engine selection | Expanded design | AI OCR adapters; `benchmark_ocr` |
| R06 | M2 | Mandatory | Member P1 | Adaptive OpenCV preprocessing and ROI retry | Expanded design | `backend/app/ai/preprocess.py`; `prepare_frame` |
| R07 | M2 | Mandatory | Member P1 | Versioned Malaysian phone/address rules and negative context | Proposal knowledge/reasoning | `backend/app/ai/rules/`; `classify` |
| R08 | M2 | Mandatory | Member P1 | Spatial-semantic label/value and multiline address reasoning | Expanded design | `backend/app/ai/spatial.py`; `group_tokens` |
| R09 | M2/M6 | Mandatory | Member P1 | Fictitious, versioned synthetic text training data | Expanded design | `evaluation/data/`; generator manifest |
| R10 | M2 | Mandatory | Member P1 | CPU multiclass TF-IDF/Logistic Regression classifier | Expanded design | `backend/app/ai/ml/`; model loader |
| R11 | M2 | Mandatory | Member P1 | Rules + ML + spatial + OCR confidence decision fusion | Expanded design | `backend/app/ai/fusion.py`; `classify` |
| R12 | M3 | Mandatory | Member P3 | Validated uploaded/recorded video ingestion | Proposal upload | `backend/app/video/ingest.py`; `POST /api/v1/jobs` |
| R13 | M3 | Mandatory | Member P3 | Full-video fixed-sample OCR analysis and job progress | Proposal video analysis | `backend/app/video/analyze.py`; job API |
| R14 | M3 | Mandatory | Member P3 | Adaptive scene/motion/track-aware scan, with fixed baseline | Expanded design | `backend/app/video/sampling.py`; config |
| R15 | M3 | Mandatory | Member P3 | Basic cross-frame region tracking and mask proposals | Proposal tracking | `backend/app/video/tracking.py`; `Track` |
| R16 | M3 | Mandatory | Member P3 | Temporal privacy memory, occlusion recovery and gap review | Expanded design | tracking module; `ReviewInterval` |
| R17 | M4 | Mandatory | Member P2 | Upload/review UI, automatic mask acceptance and manual correction | Proposal oversight | `frontend/src/features/studio/`; review API |
| R18 | M4 | Mandatory | Member P2 | Professional timeline/keyframe editor and three mask styles | Expanded design | studio feature; `Mask` and keyframes |
| R19 | M5 | Mandatory | Member P3 | Render actual irreversible video masks, preserve supported source audio, export | Proposal export | `backend/app/video/render.py`; render/export API |
| R20 | M5 | Mandatory | Member P3 | Post-render verification, correction and re-verification gate | Expanded design | `backend/app/video/verify.py`; verification API |
| R21 | M5 | Mandatory | Member P3 | Privacy Safety Report without raw sensitive text | Expanded design | `backend/app/video/report.py`; report API |
| R22 | M5 | Mandatory | Member P3 | Local session isolation, secure media/retention, cancellation cleanup | Proposal ethics/privacy | `backend/app/storage/`; all job routes |
| R23 | M6 | Mandatory | Member P1 | Format-only vs contextual-rule held-out evaluation | Proposal baseline and targets | `evaluation/experiments/`; artifact schema |
| R24 | M6 | Mandatory | Member P1 | Full OCR/ML/hybrid/preprocess/spatial/robustness/CPU evaluation | Expanded design | evaluation experiments; `EvaluationArtifact` |
| R25 | M6 | Mandatory | Member P2 | Dashboard presenting P1's real measured artifacts | Expanded design | `frontend/src/features/lab/`; evaluation API |
| R26 | M1 | Mandatory | Member P3 | Bounded live WebSocket inference adapter and privacy-safe frame handling | Proposal camera backend | `backend/app/api/live.py`; live protocol |
| R27 | M6 | Mandatory | Member P3 | Validate, version and serve P1's immutable evaluation artifacts | Expanded design | `backend/app/api/evaluation.py`; evaluation API |

**Only optional extensions:** R90 ESP32 vibration alert (member P3 event interface, member P2 setting/display; external hardware remains separate) and R91 automatic real-time live camera masking (member P2 preview investigation, member P3 output-continuity research). Neither blocks completion. They are described in `P2.md` and `P3.md`. No other future feature is planned in this pack.

## Shared operational limits and decision defaults

Initial configuration, to be tuned by measured tests: input MP4/WebM with inspected codec, ≤60 s, ≤200 MiB, ≤1920×1080, one video job at a time; initial fixed OCR scan 1 frame/s (test 2/s); live outgoing JPEG ≤1280×720 and ≤1 MiB, target 1 sample/s with one in flight; maximum unobserved video interval 1000 ms after adaptive scan is enabled. These are initial engineering settings, **not measured performance claims**. P3 rejects corrupt/unsupported media before queueing; P1 returns structured uncertainty for weak OCR; P2 exposes errors and review gaps. All stored boxes use oriented original-frame pixels; times use integer milliseconds. `CONTRACTS.md` defines exact shapes.

The default mask style is solid. Blur and pixelate must render to the exported media and be labelled as less robust visual options. All masks need user review. An `UNCERTAIN` detection may have a proposed PHONE/ADDRESS category or none; it can receive a conservative mask without false classification and must remain in the review flow. Low-quality, skipped, incomplete or failed scans are distinct from successful empty scans; create review/coverage intervals where trustworthy tracking or another scan does not cover the gap. Verification can report no residual candidate, but cannot guarantee safety. Final export requires a completed verification pass and user confirmation; unresolved risks block it.

## Non-functional and ethical requirements

| ID | Owner | Requirement and acceptance |
| --- | --- | --- |
| N01 | P3 | CPU-only local operation after cached model setup; measure CPU/RAM/wall time on the demo laptop; no remote inference. |
| N02 | P3 | Bound worker concurrency, uploads, decode dimensions, frame memory and live queue; UI stays responsive or shows throttling. |
| N03 | P3 | Secure same-origin local session, authorization for each job/media route, Origin checks, path-safe files, no broad CORS; test cross-session rejection. |
| N04 | P1/P3 | No real private test details; staged/consented clips; raw OCR text and live frames absent from logs/reports; temporary files deleted on cancel/expiry. |
| N05 | P1 | Document data/rule/model provenance, permissions and licences; report English/Malay and condition-specific errors with denominators. |
| N06 | P2 | Keyboard-reachable controls, status in words plus visual cues, readable desktop/phone layouts and explicit limitation notices. |
| N07 | Member P3 | Reproducible Windows setup, pinned versions, cached OCR weights and clean-checkout tests. |
| N08 | Members P1/P2/P3 | Honest measured results, failure analysis, uncertainty/coverage disclosure and no fabricated confidence or safety claims. |

## Exclusions

No face detection/recognition/redaction; no audio or speech analysis/PII detection/redaction; no names, emails, identity cards, bank accounts, vehicle registration or other PII output classes; no third-party camera app integration, production livestreaming, native Android/iOS apps, standalone mobile AI, LLM/RAG/vector store/runtime multi-agent system, paid AI APIs, cloud GPU or custom YOLO training. Audio **preservation** during video export is required where technically supported and does not constitute analysis. Live preview is unmasked in the mandatory release.

## Definition of Done for each R-ID

The owner supplies source at its assigned location; config and validated inputs; deterministic unit/error/fallback tests; contract tests for output; a real integration path; applicable end-to-end staged scenarios; measured CPU/privacy results; and documentation of versions, limitations and fallback. Every mandatory row must work in the integrated system. A mocked screen, fake detection, hardcoded metric, notebook-only model or simulated production progress never satisfies a mandatory row.
