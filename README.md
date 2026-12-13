# PrivacyShield — SCSE3103 Project Design

**404SleepNotFound / Semester 1, 2026/27 / Design milestone, 21 December 2026**

A student can upload a staged MP4 or WebM, wait for local OCR, inspect suggested phone and address masks, make a correction and reload the saved review. This branch connects the existing P1 engine to the P2 studio using the P3 FastAPI service. The original clip remains unprotected. The Design build blocks rendering and export.

**Start with the [runnable proof of concept](docs/PROOF_OF_CONCEPT.md).** It generates its own fictitious clips. The [P3 handoff](docs/P3_HANDOFF.md) describes the API, tests and remaining integration work. See [documentation index](docs/INDEX.md) for the design record and [checklist](docs/P3_CHECKLIST.md) for deadlines.

## Start here

1. Read [requirements](REQUIREMENTS.md), [contracts](CONTRACTS.md) and the [integration and testing plan](INTEGRATION_EVALUATION_TESTING.md). These describe the full intended system. [AGENTS.md](AGENTS.md) records coding conventions.
2. Review [P1](P1.md), [P2](P2.md) and [P3](P3.md) for responsibilities. Coordinate changes across the Python models, OpenAPI, fixtures, browser validators and tests.
3. Integrate at the checkpoints in `INTEGRATION_EVALUATION_TESTING.md`. These are work-order milestones, not separate product versions. Never invent a competing contract or classifier.
4. **Mandatory Requirements** are R01–R27 and N01–N08. All must be implemented, integrated and tested for the **one PrivacyShield Final Release**. R90 and R91 are the only optional extensions. **P1, P2 and P3 identify team members exclusively**, not requirement priorities.

## Target scope and six modules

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

## Code map

| Directory | Responsibility |
| --- | --- |
| [backend/app/ai](backend/app/ai) | P1 OCR, rules, spatial grouping, training and hybrid inference |
| [backend/app/main.py](backend/app/main.py), [api](backend/app/api) | P3 session, health, jobs, media, saved review, sampled camera and pending results |
| [backend/app/video](backend/app/video), [storage](backend/app/storage) | P3 FFmpeg libraries via PyAV, bounded job worker and SQLite snapshots |
| [frontend/src](frontend/src) | P2 React, TypeScript, Vite, CSS and SVG studio, camera and dashboard |
| [shared](shared) | OpenAPI, WebSocket input schemas and sanitized provider fixture |
| [evaluation](evaluation) | Synthetic data generation, labels and experiment tooling |
| [scripts](scripts) | Local setup, tests and demonstrations |

## Windows quick start

Use 64-bit Python 3.11 or 3.12 and Node 22.12 or newer. The scripts use one project-local virtual environment and one CPU worker. From the repository root run

```powershell
.\scripts\setup.ps1
.\scripts\test.ps1 -Smoke
```

For Python 3.12 pass the executable path to setup with `-Python`. Open separate PowerShell terminals for `.\scripts\run-backend.ps1` and `.\scripts\run-frontend.ps1`, then visit http://127.0.0.1:5173. Keep the server on loopback. Use `.\scripts\test.ps1 -Browser` with port 5173 free for the automated Edge walkthrough. Read [the demo guide](docs/PROOF_OF_CONCEPT.md) for setup options and limitations.

## Fixed exclusions and only two optional extensions

The release excludes face recognition/redaction, audio analysis/redaction, PII categories beyond phone/address, third-party camera apps, production livestreaming, native Android/iOS apps, standalone phone AI, LLMs, RAG, vector databases, runtime multi-agent systems, paid AI APIs, cloud GPUs and custom YOLO training. Preserve the source audio track on export where the codec permits it; this is media preservation only. The **only optional extensions** are ESP32 vibration and automatic live camera masking. Neither blocks completion of the required application.

## Baseline and milestones

Source documents inspected: `SCSE3103_Group404SleeNotFound_PrivacyShield_Proposal.pdf` (pp. 3–8, charter p. 10) and `SCSE3103_Cognitive_Computing_Project_Instruction_ver1.0.docx` (especially §§4–10). The proposal commits to local processing, two privacy categories, OCR/contextual rules/tracking, reviewed masking/export, live alerts, format-only baseline and **targets** of ≥80% precision and ≥85% recall. The human team handles lecturer discussion of architecture changes; coding agents implement the complete approved specification.

Course calendar: **21 December 2026** design submission; **21 January 2027** final prototype and demonstration. These dates inform sequencing but do not lower the completion standard. Coding agents must provide runnable setup, actual technical test/evaluation results and licence/model documentation. The human team manages academic submissions and administrative records. If a required capability is blocked or fails, report it as incomplete.

## Current P2 frontend

The shared React/Vite client in `frontend/` implements upload/review,
verification/export presentation, sampled camera, recording, PWA and the
evaluation dashboard while retaining the supplied UI. See
[frontend/README.md](frontend/README.md) for run/test commands and
[docs/P2_HANDOFF.md](docs/P2_HANDOFF.md) for evidence and outstanding P3/provider,
measured-artifact and physical-device acceptance. The Design service now supports real upload and saved review. See the [current handoff](docs/P3_HANDOFF.md) for tested boundaries.
