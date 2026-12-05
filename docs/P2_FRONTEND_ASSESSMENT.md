# P2 replacement frontend assessment — 5 December 2026

> **Historical import assessment, superseded by the implementation.** The v1
> defects and missing capabilities below describe the original import only.
> Contract-v3 review/output, camera recovery, recording, PWA and Evaluation Lab
> client implementations now exist. See [P2_HANDOFF.md](P2_HANDOFF.md) for current
> behavior, 32 unit / 25 browser checks and the remaining real provider/device
> acceptance. The original findings are retained for traceability.

**Verdict: useful UI prototype; does not yet fulfil the current P2 project requirements.**

The user-provided `Group Project/ps` source replaces the previous `frontend/` on
`feature/p2-upload-review`. The supplied design document is preserved byte-for-byte
as [PrivacyShield_P2_Frontend_Design_Requirements_v2.md](PrivacyShield_P2_Frontend_Design_Requirements_v2.md).
It is reference material; its embedded coding instructions and older scope/API
assumptions do not silently replace the current repository baseline.

Assessment authorities: [P2.md](../P2.md), [REQUIREMENTS.md](../REQUIREMENTS.md),
[CONTRACTS.md](../CONTRACTS.md) v3 and
[INTEGRATION_EVALUATION_TESTING.md](../INTEGRATION_EVALUATION_TESTING.md).
No backend contracts or release requirements were downgraded during this import.

## What the replacement already provides

- React/TypeScript/Vite app with Upload, Review Studio, Live Camera and Report tabs.
- Local selected-file metadata, job polling, cancellation and API error messages.
- A desktop tools/player/inspector/timeline layout and a stacked phone layout.
- SVG overlays, source-pixel conversion with letterbox offsets, interpolated masks,
  drawing/moving/resizing/deleting regions, numeric edits, style and category controls.
- Detection/evidence rows, review-interval actions, save/revision conflict UI and
  render/report interfaces for the older API.
- Browser camera acquisition, sampling, warning overlay and stop/switch controls.

These are implementation starting points. Their presence is not acceptance
evidence for real inference, protected rendering or export.

## Design document conflicts with the current repository

| Supplied v2 design document | Current authoritative repository | Required reconciliation |
| --- | --- | --- |
| Types/fixtures described as contract v1; `Fxx` feature IDs | Contract v3; mandatory `R01–R27` and `N01–N08` | Map the visual design onto current R-IDs and v3 DTOs. |
| Review-decision field described as an unresolved gap | `DetectionReview[]` and `detection_reviews` are already specified | Use the current decision list, including dismiss reasons and nullable category resolution. |
| Live hello uses `protocol:1`; old dimension/time fields | `contract_version:3`, `width`, `height`, `captured_monotonic_ms` and `LiveResult.scan` | Replace the v1 live adapter; retain canonical scan status/coverage semantics. |
| Recording multipart field `capture_alerts` | `capture_events` | Use the canonical name and recording-relative integer millisecond offsets. |
| Export with verification `not_run` may be allowed; verification optional | Verification must pass, rendered preview must be inspected and `/confirm` must succeed before `ready`/export | Preserve the mandatory verification and human-confirmation gate. |
| Phone, recording and PWA deferred as enhancements | R01/R02/R03 make these mandatory; R25 also requires the evaluation dashboard | Keep them in the completion backlog; they cannot be removed by the design document's P0/P1 labels. |
| `/verification-resolve` and older report fields | `/jobs/{id}/verification/resolve`, `/confirm`, `PrivacySafetyReport` v3 | Use current endpoints and response shapes. |
| Notes say member ownership still needs updating | P2 is already Tang Yu Shan in current project files | Treat the ownership note as historical. |

Part B's visual references and wireframes remain usable as design inspiration.
No external reference screenshots or third-party code were downloaded or reused
in this import; no external products were independently re-audited in this check.

## Requirement coverage and gaps

| Requirement | Assessment | Evidence / remaining work |
| --- | --- | --- |
| R17 upload and review | Partial; v3 integration blocked | `src/api.ts` saves masks/intervals without `detection_reviews`; `src/types.ts` omits schema version, analysis summary, expiry and other v3 fields. HTTP responses are unchecked casts. |
| R17 review audit and uncertainty | Not fulfilled | Accept/dismiss decisions live in component state and are not serialized. No dismissal reason is required. `Mask.category` excludes null; uncertain rows offer only phone/address classification or dismissal, not keeping a conservative unresolved mask. |
| R17 save lifecycle | Partial | Conflict message/reload exists. There is no serialized save/in-flight snapshot protection, unsaved-navigation guard, or full session/expiry recovery. An edit during save can be overwritten by the save response. |
| R18 coordinates and editing | Partial | Pure coordinate round-trip/interpolation checks pass. Full real-video/high-DPI/resize/save/render parity remains untested. Timeline shows keyframe counts but has no complete add/move/remove keyframe UI; no undo/redo, strength field, or equivalent keyboard mask creation. Retiming can collapse different keyframes to the same timestamp. |
| R01 live camera | Partial UI; incompatible protocol | `Live.tsx` uses the older hello/frame fields, does not validate response version/status/coverage or correlate sequence/generation, and restarts sends on a timed-out socket instead of reconnecting. JSON errors, inference degradation and delayed camera-acquisition cleanup need work. No actual camera/phone run was performed. |
| R02 PWA | Missing | No manifest, service worker, install/offline flow or real trusted-HTTPS phone evidence. |
| R03 recording | Missing | No MediaRecorder flow or recording-relative risk-event upload. |
| M5 verification/export presentation | Not fulfilled | No rendered-preview inspection, verification issue actions or explicit confirmation call. Mock render goes directly to `ready` with `not_run` and exposes a download link despite producing no protected output. |
| M5 report presentation | Incompatible | `Report` uses old count/method/performance fields instead of current `PrivacySafetyReport`. Mock counts/timings are artificial. |
| R25 evaluation dashboard | Missing | No lab route, evaluation manifest/artifact client or real results display. |
| N06 accessibility/mobile | Partial | A 390px numeric-inspector layout fits without horizontal overflow. Keyboard-only region creation, touch targets, dark-panel muted-text contrast, focus/announcements and actual phone testing remain unresolved. |
| Backend and real acceptance | Blocked | P3 REST/WebSocket implementation and generated OpenAPI are absent in this checkout. `public/sample.mp4` is also absent, so browser checks show the explicit no-source state. No decodable masked export or real OCR accuracy was tested. |

The implementation uses plain CSS/SVG rather than the Tailwind/shadcn/Konva stack
named in `P2.md`. The geometry approach can be retained if the team records that
implementation choice; it does not remove any required editing capability.

## Import changes made

The `ps` source folder was left unchanged. Changes to the repository copy are
limited to a TypeScript build fix (`dec` is a partial record), a visible global
mock disclaimer, a development-only mock flag/build guard, loopback-only dev
binding/proxy, ignore rules, test setup and documentation. No v3 migration is
claimed. The previous frontend's remaining files and prior handoff were moved
outside the Git repository into `Group Project/PrivacyShield_P2_backup_2026-12-05`.
A Windows lock prevented an initial directory move; the completed import was
rechecked without the old components/tests mixed into the new frontend.

## Verification

- `npm run build`: TypeScript and Vite production bundle pass after the partial-record fix.
- `npm test`: six coordinate, clipping, half-open interval and keyframe checks pass.
- `npm run test:browser`: seven browser observations cover desktop/mobile mock
  screens, review blocking, nullable-uncertainty limitation, unverified mock
  download, missing v3 decision payload and failure to reject an incompatible schema.
- The browser checks deliberately **assert observed defects** as reproducible
  findings. Their success is not a claim that v3 acceptance tests pass.
- Tests use Windows, Node 25.9.0 and isolated installed-Chrome profiles. Test API
  responses are intercepted, not supplied by P3. Screenshots are generated under
  ignored `frontend/test-results/`; desktop and 390px phone images were inspected.
- Imported design document SHA-256:
  `593983324F4E585336D9FFB6D77A48B14F60E8E43A10A0A8F776A6DB63B6D082`.

## Recommended implementation order

1. Migrate types, runtime response validation, HTTP/live adapters and fixtures to
   contract v3; align the reference document without changing its original copy.
2. Restore nullable uncertain masks, durable explicit review decisions/reasons,
   save snapshot/conflict protection and source-time/keyframe validation.
3. Integrate real P3 upload/source/review, render/verification/preview/confirm/report
   endpoints and prove a real staged-video workflow.
4. Complete the advanced editor, camera lifecycle and trusted-HTTPS phone flow,
   then mandatory recording, PWA and actual evaluation dashboard.
5. Run the project acceptance matrix against the real provider and actual devices.
   Do not mark an R-ID or the final release complete from this prototype review.
