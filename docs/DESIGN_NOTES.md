# Phase 2 design working notes

Use these notes to assemble the 21 December design PDF. The diagrams describe the intended system. [Progress](PROGRESS.md) distinguishes the main branch, the tested Design branch and planned services. Verify the final diagrams against the agreed scope before submission.

## Suggested eight-page structure

| Page | Design question | Material and lead reviewer |
|---|---|---|
| 1 | What must a student achieve before publishing? | P3 defines users, filmed bystanders, accountable reviewer, supported Malaysian phone/address categories and exclusions. Trace the proposal to measurable acceptance cases below. |
| 2 | Where does the data go? | P3 draws the system context and deployment boundary. Show the phone as a connected browser and the laptop as the only inference host. Explain the change from Streamlit. |
| 3 | How do review and recovery work? | P2 illustrates an upload, one uncertain region, a human correction and a blocked export. Add current screenshots and label fixture states. Explain camera consent, disconnection and fallback. |
| 4 | How is an image turned into a proposed mask? | P1 shows preprocessing, OCR boxes, English/Malay cues, nearby labels and the format-only comparator. Reuse the [controlled comparison](CHECKS.md) and its failure case. |
| 5 | How does the expanded method handle uncertainty? | P1 explains synthetic training, TF-IDF and logistic regression, confidence and disagreement. P3 shows track identity, interpolation, occlusion and forced review. |
| 6 | What information is retained? | P1 describes data sources, consent, licence, labels and session splits. P3 specifies access, deletion, error handling and sensitive fields that stay in memory. |
| 7 | How will the team test it? | P1 specifies baselines, denominators, slice analysis and measured hardware costs. P2 and P3 define task, device and leakage tests. Include a reproducible proof-of-concept link. |
| 8 | Which failures remain possible? | All members map risks to tests, human intervention and unresolved limitations. Include traceability, responsible owners and any required AI-use disclosure. |

## Architecture and scope decisions

The submitted proposal described a Streamlit client with streamlit-webrtc. The current React/Vite client supports browser recording, responsive timelines and source-pixel mask editing. A separate FastAPI service can share one CPU inference engine between asynchronous video jobs and sampled camera frames. This introduces session management, contract versioning and HTTPS deployment work. The team should document its decision and verify any required lecturer approval.

The proposed additions include a second OCR engine, supervised text classification, adaptive sampling, temporal recovery, a phone PWA, a verification loop and an evaluation dashboard. Identify these as additions in the design. The proposal's core comparison remains format-only versus contextual rules using identical OCR output. Live preview displays warnings and remains unmasked. Speech, faces and unrelated personal data are outside scope.

### Intended components and deployment

```mermaid
flowchart TB
  user[Student or creator] --> client
  client["Laptop or phone browser<br/>M1 camera · M4 review · M6 dashboard"]
  subgraph Laptop["Local laptop · CPU only"]
    api["FastAPI v3 contract<br/>session and origin checks"]
    worker["M3 bounded video worker<br/>decode, sample, track"]
    ai["M2 OCR, context rules and classifier"]
    storage["Private media and SQLite<br/>sanitized job state"]
    verify["M5 render, verify and report"]
    lab["M6 approved evaluation artifacts"]
    api -->|video| worker
    api -->|live frame in memory| ai
    worker -->|sample| ai
    ai -->|candidates and scan status| worker
    worker --> storage
    api -->|reviewed masks| verify
    storage --> verify
    verify -->|rescan rendered frames| ai
    verify -->|issues or confirmation request| api
    lab -->|validated metrics| api
  end
  client <-->|HTTPS and WSS| api
```

Use `/api/v1` with **contract version 3**. Desktop development can use the Vite loopback proxy. Phone acceptance requires a trusted HTTPS origin on the laptop. The phone must connect to that laptop. Allow only static assets in the offline cache. Avoid caching video, authenticated responses, OCR text or reports.

### Review, verification and export

```mermaid
flowchart TD
  A[Upload or browser recording] --> B{Media valid?}
  B -->|No| C[Explain rejection and clear staging]
  B -->|Yes| D[Scan entire clip and track regions]
  D --> E[Review detections, uncertainty and gaps]
  E --> F{All required decisions saved?}
  F -->|No| E
  F -->|Yes| G[Render masks on every output frame]
  G --> H{Rescan and check coverage}
  H -->|Risk or gap| I[Inspect issue and correct or justify]
  I --> E
  H -->|Technical failure| J[Block export until a valid recheck]
  J -->|Retry after recovery| H
  H -->|Passed| K[Inspect rendered preview]
  K -->|Edit| E
  K -->|Explicit confirmation| L[Allow authenticated download]
```

Store boxes in oriented source pixels and time as integer milliseconds. A candidate can remain uncertain without a category. Failed and skipped scans cannot establish that a region is clear. An edit invalidates prior verification. A pass means this check found no unresolved candidate. A person still needs to inspect the output, including supported audio that passes through without analysis.

## Acceptance cases to carry into the report

| Goal | Planned acceptance test | Trace |
|---|---|---|
| Detect meaningful risks | Compare format-only and context rules on the same OCR tokens. Report overall and per-category precision, recall and F1. Proposal targets are ≥80% precision and ≥85% recall on held-out clips. | R04–R11, R23–R24 |
| Reject invalid files safely | Accept supported MP4/WebM, reject corrupt inputs, excessive duration or size and clear staging. Initial caps are 60 seconds, 200 MiB and 1920×1080. | R12, R22, N02–N04 |
| Preserve review decisions | Reopen an edited mask and check source coordinates within two pixels. Inspect a moving label between OCR samples. Surface tracking loss and permit manual correction. | R13–R18 |
| Block unsafe exports | Introduce a deliberate visible leak and a scan failure. Both must block download. Correct, re-render, recheck and confirm. Decode the export and inspect labelled intervals and audio handling. | R19–R22 |
| Handle camera limits | Test permission denial, reconnection, a real phone warning and a recording with no hints. Report capture-to-alert p50/p95 and dropped frames. Retain upload as fallback. | R01–R03, R26, N01–N02, N06 |
| Report honest evidence | Show pending entries without scores. Validate a published artifact and preserve null metrics when denominators are zero. Reject a corrupt artifact. Repeat on clean Windows. | R25, R27, N05, N07–N08 |

The [evaluation plan](../INTEGRATION_EVALUATION_TESTING.md) proposes 60–90 staged clips. Record permission and session IDs privately. Use only fictitious details. Split synthetic text by template family and recorded clips by original session. Keep repeated takes and derivatives together. Have two annotators independently label a subset, resolve disagreements and freeze labels. Select settings on validation data, then freeze the configuration before using the final recorded test.

Match one prediction to one labelled instance of the same category at intersection-over-union ≥0.5. Count missed, unscanned and uncertain positives as misses for automatic recall. Report review coverage separately. Compare English and Malay cues, glare, size, motion and occlusion with counts. Inspect output manually for readable leaks. Record false alarms, missed risks, processing times, peak memory and known limitations.

## Evidence still needed

1. Verify access to the [tested demonstration](PROOF_OF_CONCEPT.md) from a second account and record another member's run. Keep private media and model weights outside Git.
2. A recorded validation example with consent, an actual mobile camera test and an end-to-end export for the prototype. Preserve failures and measurements as they occur.
3. Review the [stack and scope decisions](DECISIONS.md), [contribution record](CONTRIBUTIONS.md) and [AI disclosure](AI_USAGE.md). Record actual reviewers and approval before submission.
