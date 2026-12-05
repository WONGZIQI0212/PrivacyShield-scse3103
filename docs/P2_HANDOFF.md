# P2 implementation handoff — 5 December 2026

Owner: **Tang Yu Shan**. The shared frontend is in `frontend/` on `main`.
Client workflows are implemented against contract-v3 fixtures while preserving
the existing UI. Real provider and physical-device acceptance remain outstanding.

## Routes and implementation

| Route / files | Behavior |
| --- | --- |
| `/` — `frontend/src/App.tsx` | Pick/drop/preflight, actual transfer progress, server analysis polling, cancellation and recovery. Shared navigation, readiness, offline/install/update notices and unsaved-work guards. |
| `/jobs/:id/review`, `/jobs/:id/verification` — `Studio.tsx`, `reviewModel.ts`, `coords.ts` | Dark tools/player/inspector/timeline layout. Explicit decisions, nullable uncertainty, mandatory intervals, source-pixel editing, time/keyframe controls, undo/redo, draft snapshots and conflicts. Verification route shares the studio with its output section. |
| Studio output section — `OutputFlow.tsx` | Server-confirmed review → render → verification → issue disposition/recheck → decoded rendered preview and acknowledgement → confirm → ready/export. No fixture export or technical-failure bypass. |
| `/jobs/:id/report` — `App.tsx` | Canonical report counts, versions, resolution/duration, processing times, timeline, verification and limitations. |
| `/camera` — `Live.tsx`, `liveChannel.ts`, `recording.ts` | Sampled advisory boxes, independent camera/connection/scan states, capture latency, camera switching, recording/preview/discard/upload and timestamped risk hints. |
| `/lab` — `Lab.tsx` | Validated published manifest/artifacts, partitions/provenance, metrics/denominators, confusion matrices, configuration/comparisons, ablations, robustness/CPU results and honest missing/error states. |
| `contracts.ts`, `http.ts`, `api.ts` | Temporary runtime-validated contract-v3 DTOs, same-origin/no-store HTTP, timeout/abort, canonical errors, response identity and revision checks. |
| `public/manifest.webmanifest`, icons, `scripts/service-worker.js`, `pwa.ts` | Installable shell assets, cache exclusions, offline notice and idle-window update protocol. Vite emits the versioned service worker at build time. |

Plain CSS/SVG retains the existing design in accordance with the user's request. Responsive controls and internal panel scrolling retain the
original visual structure. Numeric controls provide alternatives to pointer edits.
No new classifier, renderer or metric producer was implemented.

## State and data decisions

- Local draft/history are memory-only and distinct from the last server revision.
  Polls cannot overwrite edits. A save acknowledges its submitted snapshot; edits
  made during saving remain unsaved. Conflicts require explicit discard/reload.
- Render/confirm are disabled during dirty/conflicted/failed saves. Only server
  `review_complete` authorizes render. `ready` is rejected without passed
  verification, no unresolved issues and explicit confirmation.
- Selected masks may keep a null category; proposed category is a hint. All
  required detection decisions and intervals are submitted explicitly.
- Time is integer milliseconds and mask boxes are oriented source-frame pixels.
  Half-open intervals, bounds, unique ordered keyframe times and revisions are
  validated. Solid coverage preview is labelled as an approximation.
- Live JPEG sampling initially targets 1/s, ≤1280×720 and ≤1 MiB, with one pending
  frame. Socket-open and result timeouts are 10 seconds; retry waits are 1/2/4/8
  seconds, then manual retry. These are initial settings, **not measured CPU
  performance**. Tune the configurable channel timeout after the real demo run.
- Connection/camera generations invalidate stale callbacks. Responses must match
  the pending sequence and sampled dimensions. Capture-to-response latency differs
  from engine processing time. Boxes expire after 2 seconds. Same-category risk
  deduplication uses IoU ≥0.5 within 3 seconds; new positions remain visible.
- Mirrored front-camera preview mirrors its overlays; transmitted frames remain
  unmirrored. Scores are displayed as model/fusion outputs, not probabilities;
  no unagreed confidence bands alter review behavior.
- Recording codecs are selected at runtime. Auto-stop at 59 seconds leaves a
  margin below the 60-second input limit. Stop near 190 MiB; reject over 200 MiB.
  The original unmasked clip remains in page memory until discard/upload/unmount.
- Risk-event offsets use matching frame capture time relative to recording start.
  Responses outside that recording window are excluded. Late matching responses
  can arrive after stop but before submission; submission freezes an immutable
  event snapshot for retries. P3 must still scan the **whole** video with no hints.
- API/media/artifacts never enter the service-worker cache. Static assets only
  are precached. No source video, draft, OCR text or report is stored in
  localStorage/IndexedDB. Update activation asks all app windows whether busy.
- Development mock imports are excluded from production. Fixtures never fabricate
  a successful render/verification/export or measured evaluation result.

## Local verification evidence

Windows, Node 25.9.0, isolated installed Google Chrome; 5 December 2026:

- `npm test`: **32 passed**, covering geometry, contract/state validation,
  identity, review snapshots/conflicts, uncertainty, live sequences/timeouts,
  reconnects, recording offsets/freeze and export gating.
- `npm run test:browser`: **25 passed** across mock, API compatibility and
  production-PWA projects on the curated main integration.
- Browser coverage includes incompatible schema, explicit review payloads, save
  races/conflicts, guarded navigation, invalid file, keyboard mask/keyframe edits,
  verification failure/resolution/preview/confirmation, canonical report, camera
  denial/late permission/cleanup/readiness retry, decodable synthetic recording
  with multipart hints, lab provenance/null metrics/errors and PWA cache/offline.
- Desktop and 390px studio screenshots were inspected. The existing palette and
  panel structure remain; narrow layout has no horizontal page overflow and a
  bounded video stage. This is not a complete accessibility or touch-device audit.
- `npm run build`: TypeScript and production bundling passed. Rollup removes
  upstream Zod comment annotations; these warnings do not fail the build.
- `npm audit`: zero known vulnerabilities at the time checked. Dependencies are
  locked; React remains 18.3.1 and Vite is 7.3.8. No private media is committed.

Camera cases launch fresh Chrome processes to isolate the Windows synthetic
device, and wait for actual encoded chunks before stopping. The rendered-preview
test uses a checked-in synthetic VP8/WebM fixture, generated and decoded with
`frontend/scripts/generate-preview-fixture.mjs`; it has no camera startup dependency.
Earlier runs exposed disappearing devices and empty/undecodable generated clips;
confirmation/export stayed blocked. The complete suite was rerun after correcting
the test fixtures.
Camera/browser tests use synthetic streams and intercepted REST/WebSocket
responses. They exercise the actual client and browser MediaRecorder, not P1
inference, P3 rendering or a physical phone. Expected refused health connections
in production-PWA tests demonstrate the absent provider, not a working server.
Unit recording chunks are artificial; only the browser test establishes that its
synthetic clip decodes. No real OCR accuracy, CPU latency or protected export
measurements are claimed.

## Remaining dependencies and release acceptance

| Owner / requirement | Required next evidence |
| --- | --- |
| P3 — generated API | Publish contract-v3 OpenAPI/JSON schemas and sanitized provider fixtures. Replace temporary inferred types and round-trip consumer/provider fixtures. Current frontend validation does not prove provider parity. |
| P3 — job/media/verification | Implement REST and WebSocket service, same-origin session/expiry, Range/no-store media, normalized orientation, revision/render invalidation, actual protected preview, recheck, confirmation/export and canonical report. Prove full upload/record → review/edit → render/verify → inspect/confirm → decode/export using staged targets. |
| P1/P3 — R25 | Publish measured artifacts and explicitly map the internal `experiments` manifest to canonical API `artifacts`. Show recorded validation versus held-out test, denominators and method/dataset provenance. Pending entries cannot establish metrics acceptance. |
| P2/P3 — R01/R02/R03 | Trusted laptop HTTPS with same-origin API/WebSocket; real desktop and Android front/rear camera, asymmetric mirror target, orientation/letterbox, reconnect, supported recording/no-alert upload and timestamp marker alignment. Install/relaunch/update PWA, backend loss and actual cache inspection; document unsupported browsers. |
| P2/P3 — R17/R18/N06 | Actual high-DPI/resize/fullscreen/pointer/touch and complete keyboard review, persisted reload, session expiry/network recovery, server errors and rendered-mask parity within the acceptance tolerance. A narrow synthetic screenshot alone is insufficient. |

**R01/R02/R03/R17/R18/R25 remain awaiting integrated/device acceptance.**
No mandatory R-ID or final release gate is marked complete from fixture-only
evidence. The current checkout has no P3 API implementation or generated OpenAPI.
P2 has implemented the client side; remaining evidence depends on the provider,
real measured artifacts and physical devices. Commands are in
[frontend/README.md](../frontend/README.md).

## Integration sequence with P3

1. Publish health/session, contract-v3 schemas and sanitized provider fixtures.
   Compare them against `frontend/src/contracts.ts`, then generate shared types.
2. Connect upload → analysis/poll → authenticated source → persisted review.
   Check null-category masks, explicit decisions, revision conflicts and expiry.
3. Connect render → verification/issues → rendered-preview → confirm/export and
   report. Re-edits must invalidate prior output; failed checks cannot export.
4. Connect live WebSocket to P1's adapter, then test recorded `capture_events`
   and zero-hint full-video analysis. Serve evaluation artifacts through P3.
5. Use one trusted local HTTPS origin for laptop/phone and run the real staged
   end-to-end/device matrix together. Keep incomplete requirements open.

Development setup: see `frontend/README.md`. API mode is `npm run dev`, proxying
`/api/v1` to `http://127.0.0.1:8000` by default; `npm run dev:mock` only exercises
fixtures. P3 should provide the backend start command, port, FFmpeg/model setup
and trusted HTTPS instructions.
