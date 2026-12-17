# P3 work list — backend and video intelligence

> Historical Design checkpoint. See the [15 December video pipeline](P3_VIDEO_PIPELINE.md) for current features, test results and open release checks.

**Wong Zi Qi · Product Owner · SCSE3103 · 13 December 2026**

Design is due **21 December 2026**. The working prototype, report and demonstration are due **21 January 2027**. December engineering dates below are working targets. Start with the contract and a single valid clip while the report is being reviewed.

## Current branch

The [P3 handoff](P3_HANDOFF.md) tracks what passed and what remains. Unchecked rows include partly implemented work where final evidence is still missing.

## Starting point on main

At [8987a9d](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/tree/8987a9dbd863268aa1ad94af532a8945d9078b57), P1 supplies the Python engine and evaluation tooling. P2 supplies the React client and fixture tests. The shared provider, video worker, SQLite store, generated schemas and setup scripts are still open. The [clip experiment](CHECKS.md) uses the address grouping correction in 97e9c30. It proves a narrow OCR comparison. It does not complete a P3 application requirement.

Use [P3 specifications](../P3.md), [requirements](../REQUIREMENTS.md), [v3 contracts](../CONTRACTS.md) and the [test matrix](../INTEGRATION_EVALUATION_TESTING.md) as the shared references. P3 owns R12–R16, R19–R22, R26–R27, N01–N03 and N07, shares N04 and N08, and supplies backend support for P2. Keep a box open until its test evidence or review decision is linked.

## 1. Design and team review · 12–21 December

- [x] Draft the nine-section design report, acceptance matrix, data relationships, evaluation plan and disclosure in the linked Google Doc. Six captions reserve the diagrams for later work.
- [x] Run the standalone OCR example and full local comparison. Verify the appendix link in the exported draft. Keep the editable assessment document and submission receipt outside Git. See [demo guide](PROOF_OF_CONCEPT.md) for the code.

- [x] **P3, 13 Dec.** Compare proposal pp. 5–8 with the revised scope in [the decision record](DECISIONS.md). Lecturer feedback and approval remain unconfirmed.
- [ ] **P3.** Check the Design report against the four rubric criteria. Confirm team spelling, identifier and member details using the actual charter. Keep the course instruction file unchanged.
- [ ] **P1, by 16 Dec.** Request review of OCR/model versions, threshold rationale, synthetic versus recorded partitions, labels, licences, uncertainty handling and the revised address case. Ask for a second-machine run and sanitized output.
- [ ] **P2, by 16 Dec.** Review [UI requirements](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/blob/fdb46f1626ab1a6ec8964ca2fff0ee43bb446394/docs/PrivacyShield_P2_Frontend_Design_Requirements_v2.md) against the actual CSS/SVG frontend. Obtain current desktop and phone screen evidence, including a failed scan, unsaved review, blocked export and denied camera. Mark fixtures explicitly.
- [ ] **Team, 17 Dec review.** Confirm ownership, acceptance thresholds, test IDs, one shared API version and demo hardware. Resolve discrepancies with P1 and P2. Record decisions and reviewers, then update related issues and contracts together.
- [ ] **P3.** Arrange team review of local demo, grouping fix and tests. Verify the exact proof-of-concept revision or attachment from a second account with lecturer-equivalent access. Link only reproducible files, never a local drive path. Do not expose recordings, credentials or model caches.
- [ ] **P3, by 20 Dec.** Insert the figures listed below. Recheck cross-references, page breaks, legibility at normal zoom, references, contributor credits and AI disclosure. Get each member to verify the claims for their work and confirm permitted AI use.
- [ ] **P3, 21 Dec.** Export one design PDF using the confirmed group identifier in `SCSE3103_GroupXX_PrivacyShield_Design.pdf`. Aim for 6–10 body pages, excluding references and appendices. Check the PDF link, submit once and retain receipt, date and revision.

### Figure briefs for later production

| Figure | Owner | Required content |
|---|---|---|
| 1. Context and deployment | P3 | Creator and bystanders, browser and phone, HTTPS/WSS trust boundary, CPU laptop, private storage and no remote inference |
| 2. Component and data flow | P3 | M1–M6, media versus metadata, P1 adapter, worker, review feedback and artifact path |
| 3. UI interaction | P2 | Upload, camera, studio, inspection and dashboard states with text alternatives and failure recovery |
| 4. Cognitive method | P1 | OCR boxes, features, rules, classifier, uncertainty, tracking gaps and human decision |
| 5. Sequence and recovery | P3 | Session, upload, poll, review revision conflict, render, failed verification, correction, recheck, confirmation and export |
| 6. Database ERD | P3 | Primary and foreign keys, cardinalities, job ownership, mask keyframes, revisions, verification attempts and cascading cleanup |

## 2. C0 backend foundation · Design branch

- [x] Create `backend/app/main.py`, `api/`, `video/`, `storage/`, tests, `shared/contracts/` and `shared/fixtures/`. Keep the existing AI engine independent of FastAPI.
- [x] Pin [Design dependencies](../backend/requirements-design.txt), implement setup, cache, server, client, test and cleanup scripts and run the [clean Windows checks](CHECKS.md) using Python 3.12.
- [x] Generate OpenAPI and live JSON schemas for the implemented v3 routes. Exercise the shared nullable review fixture through P2's validators.
- [x] Implement health, session, private storage, startup reconciliation and a bounded CPU worker. Check job ownership, queue saturation, cancellation and stale writes. See [P3 handoff](P3_HANDOFF.md).
- [ ] Check Python 3.11, standalone FFmpeg and FFprobe, encoder support, dependency licences, offline startup and trusted phone HTTPS on the target equipment.
- [ ] Complete failure and conflict fixtures, generated client types and verification contracts with P2. Check missing dependencies, request IDs, renewal and failure cleanup across render and verification.

### Database design to implement and review

See [database design](DATABASE_DESIGN.md) for the current three SQLite tables and nested snapshots. The following entities describe the planned full schema. Keep the public payloads aligned with [CONTRACTS.md](../CONTRACTS.md).

| Entity | Keys and relationship | Invariant |
|---|---|---|
| sessions, jobs | Session ID → many job IDs | Hash the session secret. Check ownership and expiry on every operation. Store status, revision, time limits and sanitized metadata. |
| media | Job ID → source, temporary render and verified output records | Generated private file keys only. Link output to the reviewed revision. No public static paths. |
| tracks, detections | Job → many tracks and detections. Detection → optional track | Allow unknown proposed category. Store box, time, score, method and evidence codes. No recognized values or association text. |
| reviews, masks, keyframes | Job and revision → decisions and masks. Mask → ordered keyframes | Keep review snapshots atomic. Unique time within mask. Manual masks may lack a detection. |
| intervals, capture events | Job → many time ranges and recording hints | Unresolved mandatory ranges block render. Hints only add scan opportunities. |
| verification runs, issues | Job revision → attempts → issues | Store disposition, review note, timestamps and method versions. Invalidate stale outputs on edit. |
| artifacts | Experiment → versioned artifact ID, partition and digest | Published sanitized evidence remains independent of private jobs. |

- [ ] Index ownership, expiry, job/time and revision lookups. Test transactions, duplicate IDs, cross-job references, stale updates, orphan cleanup and rollback. Remove media as well as database rows.

## 3. Delivery sequence and acceptance

Each row needs source, failure tests, contract tests, an integrated run and an evidence link. Update the existing test matrix after each review.

| Done | Scope | Build | Evidence before closure |
|---|---|---|---|
| ☐ | R22 / T22 | Session authorization, Origin checks, private media, Range and no-store, cancellation and initial 24-hour expiry | Reject cross-session reads, traversal and illegal transitions. Prove restart recovery, expiry, cancellation and sanitized logs. |
| ☐ | R12 / T12 | Stream MP4/WebM to random staging. Inspect codecs, timestamps, rotation, dimensions, duration, decode workload and up to 120 time-bounded capture hints. | Valid, rotated and variable-rate clips. Reject spoofed, corrupt, empty and excessive inputs with 413/415/422 and no orphans. Initial caps 200 MiB, 60 s and 1920×1080. |
| ☐ | R13 / T13 | Decode the whole timeline, start at 1 scan/s and test 2/s. Inject P1 `scan_frame`. Record actual progress and sanitized summary. | Check first and final intervals, empty, uncertain, low quality, skipped, failed and rules fallback. Prove cancellation, queue limits and CPU timing. |
| ☐ | R15 / T15 | Associate detections with tracks. Use optical flow between samples, clipped padding and source-pixel keyframes. | Moving targets, adjacent similar labels and nullable uncertain cases. Inspect unsampled frames and identity switches. |
| ☐ | R16 / T16 | Add short-term continuity, loss, occlusion recovery, forced rescan and mandatory gap review. | Show disappearance, re-entry, new scene and lost track. Prove private association hints never reach disk or logs. |
| ☐ | R14 / T14 | Compare fixed and adaptive scheduling using motion, cuts, low confidence and hints. Keep full-frame gaps within 1,000 ms or flag them. | Compare calls, misses, latent gaps, runtime and readable leakage on identical validation clips. |
| ☐ | R17–R18 / T17–T18 with P2 | Persist full review snapshots, masks, explicit decisions and mandatory interval resolutions. Validate ordered times, coordinates, IDs and revisions. | Reload exact edits, reject stale revision with 409 and invalid bounds. Check all three styles and ≤2 px round trip. |
| ☐ | R19 / T19 | Interpolate reviewed masks on every decoded frame. Encode, preserve compatible audio, probe and atomically publish private preview. | Inspect real output, timing, rotation, boundaries and audio. Simulate encoder failure. No partial download. |
| ☐ | R20 / T20 | Rescan rendered frames and compare intended mask coverage. Handle issues, dispositions, correction, recheck and explicit confirmation. | Deliberate leak, known coverage gap with empty OCR, uncertain output, failed verifier, false positive and re-edit. No bypass. |
| ☐ | R21 / T21 | Produce a sanitized safety report from authoritative state. | Reconcile counts, timestamps, versions, duration, audio, limitations, dispositions and confirmation. Check for raw values. |
| ☐ | R26 / T26 | Authenticate live WebSocket. Validate version, sequence, JPEG ≤1 MiB, ≤1280×720 and one pending frame per client. Bound global work. | Busy, stale, bad frame, disconnect, permission denial and real desktop/phone alerts. No retained live images. |
| ☐ | R27 / T27 | Validate published P1 artifacts, digests, metrics, partitions and denominators. Map internal experiments to API artifacts. | Round-trip real data to P2. Reject corrupt files, return 404 for missing IDs, preserve nulls and display pending without scores. |

### Endpoint checklist

Relative to `/api/v1`. Expand `J` to `/jobs/{id}`. Each group needs authorized success and failure tests.

- [x] `GET /health`, `GET /session` and `WS /live`.
- [x] `POST /jobs`, `GET J`, `GET J/source`, `DELETE J`.
- [x] `PUT J/review` with atomic revision checks.
- [ ] `POST J/render`, `GET J/rendered-preview`.
- [ ] `GET J/verification`, `POST J/verification/resolve`, `POST J/confirm`.
- [ ] `GET J/export`, `GET J/report`. Exercise Range 206 and 416 on media.
- [x] `GET /evaluation/manifest` for pending entries and 404 for missing artifacts.
- [ ] Serve verified measurements through `GET /evaluation/artifacts/{artifact_id}`.

## 4. Integration, evidence and January release

- [x] **C1, 13 Dec.** Prove one staged upload, worker lifecycle, P1 adapter and P2 polling. Use injected fakes only for isolated tests. Keep a real clip test separate.
- [ ] **C2, 22–26 Dec.** Connect authenticated media, actual detection, saved correction, tracking and a real masked file. Check camera states and measured baseline with P1/P2.
- [ ] **By 31 Dec target.** Demonstrate a deliberate leak, blocked export, correction, successful recheck and a confirmed download. Log performance constraints and deferred work.
- [ ] **C3, 1–10 Jan.** Finish adaptive scanning, recovery, artifact delivery, phone PWA, capture-to-review and real-device tests with and without recording hints. Compare EN/BM and challenging conditions with P1. Freeze the validated configuration before final testing.
- [ ] **C4, 11–17 Jan.** Measure N01 CPU/RAM/wall time and N02 queue limits. Prove N03 isolation, N04 consent/minimisation and deletion, N07 clean setup and N08 honest claims. Cross-check P1 N05 and P2 N06. Review all labelled sensitive intervals for readable leaks and report failures with denominators.
- [x] **Design documentation.** Publish [setup, integration notes, progress, contribution and AI-use records](INDEX.md).
- [ ] **Release documentation.** Extend the handoff with verified device results, measured benchmarks, remaining failures and team review. Keep R90/R91 outside the critical path.
- [ ] **18–21 Jan.** Verify the exact tag on a clean machine. Assemble repository URL, immutable release, dependency pins, permitted sample inputs, evidence package, 12–18 page final report and slides. Rehearse normal and edge-case demos, backup recording and Q&A. Confirm speaking expectations for the three-member charter. Preserve both submission receipts.

## Evidence log

Use one row per change. Link the existing Jira issue, reviewed commit, command, test output and reviewer. Do not invent a pass, submission or approval.

| Date | Requirement and test | Decision or change | Issue and revision | Evidence and limitation | Reviewer |
|---|---|---|---|---|---|
| 12 Dec | R08 / T08 supporting evidence | Grouping correction for split address | 97e9c30 | [Synthetic clip and unit checks](CHECKS.md). Recorded validation open. | P1 review pending |
| 13 Dec | T12, T13, T17, T18, T22, T26 | Integrate upload, analysis, review and live alert | [Changes through 367683c](CONTRIBUTIONS.md) | [Clean setup and real browser check](CHECKS.md). Device and output checks open. | Team review pending |
