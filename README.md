# PrivacyShield — implementation-ready agent pack

**Project:** PrivacyShield — Intelligent Video Privacy Protection and Verification System. **Team:** 404SleepNotFound, SCSE3103 Cognitive Computing, Semester 1 2026/27. This pack specifies a system to be built; it does not contain the application or claim tested results.

## Start here

1. Put these eight files at the root of the shared repository. Every coding agent reads `README.md`, `REQUIREMENTS.md`, `AGENTS.md`, `CONTRACTS.md`, and `INTEGRATION_EVALUATION_TESTING.md`, then its own `P1.md`, `P2.md`, or `P3.md`.
2. Member P3 creates the common skeleton, contract schemas, development fixtures, local-session mechanism, and Windows setup scripts first. Member P1 begins against the Python contracts and staged frames; member P2 begins against contract fixtures. Coordinate contract v3 changes across affected modules before real integration.
3. Integrate at the checkpoints in `INTEGRATION_EVALUATION_TESTING.md`. These are work-order milestones, not separate product versions. Never invent a competing contract or classifier.
4. **Mandatory Requirements** are R01–R27 and N01–N08. All must be implemented, integrated and tested for the **one PrivacyShield Final Release**. R90 and R91 are the only optional extensions. **P1, P2 and P3 identify team members exclusively**, not requirement priorities.

## Scope and six modules

The app protects **Malaysian phone numbers and personal addresses** in uploaded or browser-recorded video, using English and Bahasa Melayu context. It detects these in sampled desktop and phone camera frames and displays live warnings. A local laptop CPU runs all AI and video processing. A phone PWA is a client and needs a connection to that laptop. Its camera preview remains unmasked.

| Module | Logical responsibility | Module owner | Cross-module boundary |
| --- | --- | --- | --- |
| M1 — Live Privacy Camera | Desktop/mobile camera, alerts, PWA, recording, risk timestamps | Member P2, Tang Yu Shan | P3 owns WebSocket endpoint; P1 owns inference. |
| M2 — Hybrid Neuro-Symbolic Privacy Intelligence Engine | Dual CPU OCR, preprocessing, Malaysian rules, spatial context, ML, fusion | Member P1, Bong Zi Shan | P3 invokes one Python adapter; P2 displays evidence. |
| M3 — Intelligent Video Analyzer | Upload/decode, fixed/adaptive sampling, temporal tracking, mask proposals | Member P3, Wong Zi Qi | P1 receives oriented frames; P2 edits proposals. |
| M4 — Privacy Redaction Studio | Timeline, mask/keyframe edits, human review | Member P2, Tang Yu Shan | P3 persists validated edits and renders masks. |
| M5 — Verification & Secure Export | Render, verification loop, report, download, retention | Member P3, Wong Zi Qi | P2 presents status/report; P1 supplies engine and versions. |
| M6 — Computational Intelligence & AI Validation Laboratory | Data, baselines, benchmarks, model/system evaluation artifacts | Member P1, Bong Zi Shan | P3 serves immutable artifacts; P2 presents real results. |

```mermaid
flowchart LR
  Camera[M1 browser camera] -->|sampled frames| Engine[M2 OCR + rules + ML]
  Camera -->|MediaRecorder video + risk hints| Analyzer[M3 video analyzer]
  Upload[Uploaded video] --> Analyzer
  Analyzer --> Engine
  Engine --> Analyzer
  Analyzer --> Studio[M4 redaction studio]
  Studio -->|reviewed masks| Export[M5 render + verify + export]
  Export -->|residual risk| Studio
  Engine --> Lab[M6 evaluation artifacts]
  Analyzer --> Lab
  Export --> Lab
```

## Agreed stack and repository layout

Use React, TypeScript, Vite, Tailwind CSS, shadcn/ui, HTML5 Video, Canvas, Konva.js, PWA APIs, `getUserMedia`, `MediaRecorder`, WebSocket; Python, FastAPI, SQLite, OpenCV, FFmpeg, one bounded CPU worker; EasyOCR CPU, RapidOCR with ONNX Runtime CPU, scikit-learn TF-IDF/Logistic Regression and JSON rules; pytest and Playwright. Pin compatible versions after a clean Windows install, record licences/model provenance, and cache both OCR engines before the offline demo. Target machines have no dedicated GPU; member P1 has Intel Iris Xe integrated graphics, which is not an inference requirement.

```text
PrivacyShield/
  README.md REQUIREMENTS.md AGENTS.md P1.md P2.md P3.md
  CONTRACTS.md INTEGRATION_EVALUATION_TESTING.md
  backend/
    app/api/             # P3: REST, WebSocket, schemas, access control
    app/ai/              # P1: OCR, preprocessing, rules, spatial, ML, fusion
    app/video/           # P3: ingest, sampling, tracks, render, verification
    app/storage/         # P3: SQLite and local job files
    tests/               # P1 owns AI tests; P3 owns API/video tests
  frontend/
    src/features/camera/ # P2: M1
    src/features/studio/ # P2: M4
    src/features/lab/    # P2: M6 presentation
    src/lib/api/         # P2: validated client
    tests/               # P2: UI/browser tests
  shared/contracts/      # P3 maintains OpenAPI/JSON schema
  shared/fixtures/       # sanitized contract fixtures
  evaluation/            # P1: generator, labels, splits, experiments, artifacts
  docs/                  # technical decisions, licences, model/data cards
  scripts/               # P3: Windows setup/run/test/cleanup
```

## Windows-first start

P3 delivers `scripts/setup.ps1`, `scripts/run-backend.ps1`, `scripts/run-frontend.ps1`, `scripts/test.ps1`, and `scripts/cache-models.ps1`. They use pinned manifests and report missing Python/Node/FFmpeg. Target Python 3.11 and a supported Node LTS; verify compatibility. Setup creates an environment, installs packages, migrates SQLite, checks FFmpeg, downloads both licensed OCR weights once, and records checksums/versions. Backend and Vite development servers run on localhost with a proxy. The packaged demo serves frontend and API from one trusted local HTTPS origin. Test the actual phone trust/camera flow; plain HTTP LAN is insufficient for browser camera permissions.

Once code exists: run setup/cache, start backend/frontend, upload a staged 10–30 s clip, inspect/edit masks, render/verify/export, then test desktop and phone cameras. P3's scripts must print exact commands and ports. No paid service or third-party inference is required after initial setup.

The scripts must support this PowerShell sequence from the repository root on a clean Windows machine:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\cache-models.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run-backend.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run-frontend.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1
```

Run backend and frontend in separate terminals. P3 must document the production HTTPS start command and trust setup for the actual phone; do not assume a self-signed certificate is trusted.

## Fixed exclusions and only two optional extensions

The release excludes face recognition/redaction, audio analysis/redaction, PII categories beyond phone/address, third-party camera apps, production livestreaming, native Android/iOS apps, standalone phone AI, LLMs, RAG, vector databases, runtime multi-agent systems, paid AI APIs, cloud GPUs and custom YOLO training. Preserve the source audio track on export where the codec permits it; this is media preservation only. The **only optional extensions** are ESP32 vibration and automatic live camera masking. Neither blocks completion of the required application.

## Baseline and milestones

Source documents inspected: `SCSE3103_Group404SleeNotFound_PrivacyShield_Proposal.pdf` (pp. 3–8, charter p. 10) and `SCSE3103_Cognitive_Computing_Project_Instruction_ver1.0.docx` (especially §§4–10). The proposal commits to local processing, two privacy categories, OCR/contextual rules/tracking, reviewed masking/export, live alerts, format-only baseline and **targets** of ≥80% precision and ≥85% recall. The human team handles lecturer discussion of architecture changes; coding agents implement the complete approved specification.

Course calendar: **21 December 2026** design submission; **21 January 2027** final prototype and demonstration. These dates inform sequencing but do not lower the completion standard. Coding agents must provide runnable setup, actual technical test/evaluation results and licence/model documentation. The human team manages academic submissions and administrative records. If a required capability is blocked or fails, report it as incomplete.

## Current P2 frontend

The React/Vite client on `feature/p2-upload-review` implements upload/review,
verification/export presentation, sampled camera, recording, PWA and the
evaluation dashboard while retaining the supplied UI. See
[frontend/README.md](frontend/README.md) for run/test commands and
[docs/P2_HANDOFF.md](docs/P2_HANDOFF.md) for evidence and outstanding P3/provider,
measured-artifact and physical-device acceptance. Frontend fixture tests do not
complete the single final release gate.
