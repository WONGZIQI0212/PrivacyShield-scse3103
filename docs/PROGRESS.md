# PrivacyShield progress · 13 December 2026

**Design is due Monday 21 December.** The report draft has nine content pages and a separately runnable OCR appendix. Figures, team review and the submitted PDF remain open. The [P3 handoff](P3_HANDOFF.md) supersedes the 12 December code inventory below.

**Branch update.** Real staged MP4 and WebM uploads now connect P1 inference, P3 storage and the P2 editor. Browser controls can persist a correction and reload it. No tracking, rendered output or export acceptance is claimed. The [test log](CHECKS.md) separates controlled checks from held-out evaluation.

## Course milestones

| Assessed deliverable | Weight | Official deadline | Status and evidence |
|---|---:|---|---|
| 1. Proposal | 5% | 16 Nov 2026 | **Complete** per team. Submitted PDF and charter located. Grade and approval of changes unverified. |
| 2. Design | 10% | 21 Dec 2026 | **Draft ready for review.** The shared report includes a linked runnable OCR appendix. [P3 checklist](P3_CHECKLIST.md) tracks figures, review, access and final submission. |
| 3. Prototype and final report | 10% | 21 Jan 2027 | **Implementation underway.** No integrated export, release tag, recorded results or final report evidenced on main. |
| 4. Presentation and demonstration | 5% | 21 Jan 2027 | **Open.** Prepare a normal workflow, an edge case and Q&A. No slide deck or rehearsal evidence found. |

Dates and assessment criteria come from SCSE3103 Project Instruction v1.0, §§5–10. The submitted proposal, pp. 5–8 and 10, supplies the product promises, targets and team roles. December engineering dates below are suggested team checkpoints. **31 December is an internal target.** P1, P2 and P3 refer to people throughout the repository.

## Design checklist by marks

| Criterion | Marks | Evidence to reuse | What closes the gap |
|---|---:|---|---|
| Requirements and architecture | 3.0 | [Requirements](../REQUIREMENTS.md), [contracts](../CONTRACTS.md), [module owners](../README.md) | P3 maps user goals to measurable tests. P2 adds screen flows and captures. Show context, deployment, data flow and review states. Explain the stack change. |
| Cognitive method and rationale | 2.5 | [P1 design](../P1.md), [rules](../backend/app/ai/rules/my_v1.json), [fusion](../backend/app/ai/fusion.py) | P1 traces one phone, one address and a misleading reference number from OCR to decision. Explain uncertainty, fallback and why compare against format-only matching. |
| Data, evaluation and proof of concept | 2.5 | [Data sheet](../evaluation/data/DATA_SHEET.md), [labels](../evaluation/labels/README.md), [test plan](../INTEGRATION_EVALUATION_TESTING.md), [clip demo](../scripts/design_clip.py) | P1 and P3 reproduce the clip comparison, document provenance, separate synthetic and recorded splits and link to a team-accessible revision. Verify access from a second account. |
| Security, ethics, trust and traceability | 2.0 | [Provenance](P1_PROVENANCE.md), [client handoff](P2_HANDOFF.md), N01–N08 | All members connect each risk to a control, owner, test, failure response and remaining limitation. Include contribution evidence, citations and the required AI-use statement if applicable. |

Use the [design working notes](DESIGN_NOTES.md) for the proposed page sequence and diagrams.

### Submission checks

- [ ] Reconcile the proposal's Streamlit / streamlit-webrtc plan with React/Vite and proposed FastAPI/WebSocket architecture. Record the rationale, added scope and any lecturer guidance. Confirm the official group identifier before naming the PDF. The proposal filename uses 404SleeNotFound and the README uses 404SleepNotFound.
- [ ] Export one design PDF. The recommended length is 6–10 pages excluding references and appendices. Check diagram labels at normal zoom and open the proof-of-concept link outside the author's session. A local file path cannot serve as that link.
- [ ] If course policy permits AI assistance, identify the tool, purpose, generated or changed material, verification and responsible member. Record who checked this analysis and reran any included code.
- [ ] Keep the submission receipt and revision in the team log. The charter lists three members while the presentation brief says four. Confirm speaker expectations before the January rehearsal.

## Historical main snapshot · 12 December

Reviewed [main at 8987a9d](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/tree/8987a9dbd863268aa1ad94af532a8945d9078b57) with 21 commits and 111 tracked files. The [frontend branch](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/tree/fdb46f1626ab1a6ec8964ca2fff0ee43bb446394) has the same application files plus a historical assessment, a [design and wireframe document](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/blob/fdb46f1626ab1a6ec8964ca2fff0ee43bb446394/docs/PrivacyShield_P2_Frontend_Design_Requirements_v2.md) and an empty placeholder. Its wireframes are proposals. Use current screenshots for implemented screens.

| Owner | Requirements | Status on main | Next evidence needed |
|---|---|---|---|
| Bong Zi Shan · P1 | R04–R11 | **Partial.** EasyOCR and RapidOCR adapters, preprocessing, spatial grouping, rules, training and fusion code exist. [Handoff](P1_HANDOFF.md) reports synthetic training and single-image checks. | Compare both engines on recorded validation clips. Document latency, memory, calibration, fallback and errors by condition. |
| Bong Zi Shan · P1 | R23–R24 | **Pending measurements.** Generator, splitting, labels and metric code exist. All nine [manifest entries](../evaluation/artifacts/manifest.json) are pending. | Freeze recording sessions, adjudicate labels, validate configuration and publish measured artifacts. Keep final clips untouched until freeze. |
| Tang Yu Shan · P2 | R01–R03, R17–R18, R25 | **Client implemented against fixtures.** Camera, PWA, recording, review, timeline, verification UI and dashboard exist. | Exercise real API, desktop and phone over HTTPS, saved edits, mask alignment, rendered preview and measured results. |
| Wong Zi Qi · P3 | R12–R16 | **Missing on main.** No video ingestion, job worker, adaptive sampling, tracking or temporal recovery service. | Validate MP4/WebM, decode by timestamps, call P1, return real progress, flag gaps and persist mask proposals. |
| Wong Zi Qi · P3 | R19–R22 | **Missing on main.** No session storage, renderer, verification backend, report or secured export. | Demonstrate isolation, deletion and a decodable edited output. Block export on deliberate leakage or failed checks. Require recheck and confirmation. |
| Wong Zi Qi · P3 | R26–R27 | **Missing on main.** No live WebSocket or evaluation service. | Validate same-origin live requests, apply backpressure and map internal `experiments` to API `artifacts` after schema and hash checks. |
| P3 with P1 | N01–N05, N07 | **Open.** Some AI pins, cache helpers and provenance exist. | Run offline CPU and resource checks, bound queues, test session/cleanup controls, document licences and EN/BM error counts, reproduce setup on clean Windows. |
| P2 and team | N06, N08 | **Partial.** Client controls and limitation notices exist. | Check keyboard and touch on real devices. Reconcile every displayed claim with actual reports, uncertainty states and measured evidence. |

The 27 functional requirements divide into 10 AI/evaluation, 6 client and 11 provider responsibilities. Keep all 35 mandatory requirements open for final acceptance until the applicable [tests and release checks](../INTEGRATION_EVALUATION_TESTING.md) pass. R90 and R91 are optional. See the [test evidence](CHECKS.md) for the subsequent Design branch.

## Suggested work plan

| Dates | Design and evidence | Code in parallel |
|---|---|---|
| 12–14 Dec | P3 reconciles scope and draws boundaries. P1 checks the OCR comparison. P2 selects screens. | P3 starts C0 with FastAPI health/session, schema v3, sanitized fixtures, Windows start commands and P2 compatibility tests. |
| 15–17 Dec | Assemble the method, data and evaluation sections. Review the draft together on Thursday 17 Dec. | Connect one validated short MP4 to a bounded worker, P1 scan and P2 polling. Exercise a bad file and a failed scan. |
| 18–20 Dec | Reproduce the demo, check links and accessibility, finish references and export the PDF. | Keep the demo revision stable. Continue private storage, cancellation and authenticated media access independently. |
| **21 Dec** | **Submit Design and keep the receipt.** | Keep the design reference reproducible as work continues. |
| 22–26 Dec | Log test runs and failures against R12–R19. | Connect tracking → editable masks → saved review → actual render. Inspect frames between samples and check audio. |
| 27–31 Dec | Record one end-to-end rehearsal and the remaining blockers. | Aim for a verified export on one staged clip, a blocked leak and correction, plus a live alert and pending dashboard from the real service. |
| 1–10 Jan | Finish remaining mandatory features and device checks. Freeze configuration after recorded validation. | Complete adaptive scanning, gap recovery, PWA and recording, artifact delivery, failure paths and clean setup. |
| 11–17 Jan | Run held-out evaluation once, inspect readable leaks, collect timings and failure cases. Draft the recommended 12–18 page final report. | Resolve release blockers and document changes that invalidate earlier measurements. Keep final test data out of tuning. |
| 18–21 Jan | Tag the verified revision. Package setup, sample inputs, test evidence, report PDF and slides. Rehearse 10 minutes plus 5 minutes Q&A. | Verify a clean checkout and live normal and edge cases. Keep a backup recording. Both submissions are due 21 Jan. |

## Repeat the review

From the repository root, run `git fetch origin --tags` then `python scripts/progress.py --ref origin/p3/design-dec21 --since e523813` to review P3 changes against the integrated P2 revision. The default command `python scripts/progress.py` reads the fetched main revision. Use `--since <last-reviewed-commit>` for later reviews or `--ref HEAD` for a local commit. Uncommitted work, private datasets, Jira and submission receipts need separate evidence. File counts never close a requirement automatically.

| Review date | Revision | Evidence and decision | Next owner |
|---|---|---|---|
| 12 Dec | 8987a9d | Proposal complete. Design active. AI and UI exist independently. Backend integration and recorded evaluation remain open. | P3 starts C0. P1 and P2 supply demo and screen evidence. |
| 13 Dec | 367683c | Integrated real OCR, job API and browser save. The recorded evaluation is pending. | P1/P2 to review handoff and reproduce. |
| 13 Dec | 2bb16fa | Integrated the latest P2 frontend from main at e523813 into the P3 Design branch. | P2 to confirm layout on target devices. |
| 17 Dec target | — | Record draft link, test command, actual result and any blockers here. | All three |
